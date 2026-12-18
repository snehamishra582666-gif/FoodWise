-- ============================================================================
-- FoodWise - Oracle Views & PL/SQL Inventory Replenishment Procedure
-- ============================================================================

CREATE OR REPLACE VIEW VW_EXECUTIVE_WEEKLY_KPI AS
SELECT
    CAL.WEEK,
    CAL.WEEK_START_DATE,
    CAL.YEAR_NUM,
    CAL.YEAR_QUARTER,
    COUNT(DISTINCT F.CENTER_ID)                                  AS ACTIVE_KITCHENS,
    SUM(F.NUM_ORDERS)                                            AS TOTAL_ORDERS,
    ROUND(SUM(F.GROSS_REVENUE), 2)                               AS GROSS_REVENUE_INR,
    ROUND(SUM(F.EST_GROSS_MARGIN_AMOUNT), 2)                       AS EST_GROSS_MARGIN_INR,
    SUM(F.SIM_LEGACY_PREP_UNITS)                                 AS SIM_PREP_UNITS,
    SUM(F.SIM_WASTED_UNITS)                                      AS SIM_WASTED_UNITS,
    ROUND(SUM(F.SIM_WASTE_COST), 2)                              AS SIM_WASTE_COST_INR,
    ROUND(SUM(F.SIM_WASTED_UNITS) * 100.0 / NULLIF(SUM(F.SIM_LEGACY_PREP_UNITS), 0), 2) AS SIM_WASTE_RATE_PCT,
    SUM(F.SIM_STOCKOUT_RISK_UNITS)                               AS SIM_STOCKOUT_UNITS
FROM FACT_DEMAND_WASTE F
JOIN DIM_CALENDAR CAL ON F.WEEK = CAL.WEEK
GROUP BY CAL.WEEK, CAL.WEEK_START_DATE, CAL.YEAR_NUM, CAL.YEAR_QUARTER;


CREATE OR REPLACE VIEW VW_HIGH_WASTE_ALERTS AS
SELECT
    F.CENTER_ID,
    C.CENTER_LABEL,
    C.REGION_CODE,
    F.MEAL_ID,
    M.CATEGORY,
    M.CUISINE,
    M.PERISHABILITY_TIER,
    COUNT(*)                                                     AS ACTIVE_WEEKS,
    SUM(F.NUM_ORDERS)                                            AS TOTAL_ORDERS,
    SUM(F.SIM_WASTED_UNITS)                                      AS SIM_WASTED_UNITS,
    ROUND(SUM(F.SIM_WASTE_COST), 2)                              AS SIM_WASTE_COST_INR,
    ROUND(AVG(F.SIM_OVERPRODUCTION_RISK_SCORE), 1)               AS AVG_RISK_SCORE
FROM FACT_DEMAND_WASTE F
JOIN DIM_CENTER C ON F.CENTER_ID = C.CENTER_ID
JOIN DIM_MEAL   M ON F.MEAL_ID   = M.MEAL_ID
GROUP BY F.CENTER_ID, C.CENTER_LABEL, C.REGION_CODE, F.MEAL_ID, M.CATEGORY, M.CUISINE, M.PERISHABILITY_TIER
HAVING AVG(F.SIM_OVERPRODUCTION_RISK_SCORE) >= 40;


CREATE OR REPLACE PROCEDURE SP_REFRESH_INVENTORY_PLAN (
    P_SERVICE_Z IN NUMBER DEFAULT 1.28
) AS
BEGIN
    MERGE INTO FACT_INVENTORY_PLAN TGT
    USING (
        WITH PAIR_METRICS AS (
            SELECT
                F.CENTER_ID,
                F.MEAL_ID,
                M.PERISHABILITY_TIER,
                AVG(F.NUM_ORDERS)                                AS AVG_DEMAND,
                NVL(STDDEV(F.NUM_ORDERS), 0)                     AS STD_DEMAND,
                SUM(F.GROSS_REVENUE)                             AS TOTAL_REV,
                ROUND(SUM(F.SIM_WASTED_UNITS) * 100.0 / NULLIF(SUM(F.SIM_LEGACY_PREP_UNITS), 0), 2) AS WASTE_PCT
            FROM FACT_DEMAND_WASTE F
            JOIN DIM_MEAL M ON F.MEAL_ID = M.MEAL_ID
            GROUP BY F.CENTER_ID, F.MEAL_ID, M.PERISHABILITY_TIER
        ),
        RANKED AS (
            SELECT
                PM.*,
                NVL(STD_DEMAND / NULLIF(AVG_DEMAND, 0), 0)       AS CV,
                SUM(TOTAL_REV) OVER (ORDER BY TOTAL_REV DESC ROWS UNBOUNDED PRECEDING)
                    / SUM(TOTAL_REV) OVER ()                     AS CUM_REV_SHARE
            FROM PAIR_METRICS PM
        )
        SELECT
            CENTER_ID,
            MEAL_ID,
            CASE WHEN CUM_REV_SHARE <= 0.70 THEN 'A'
                 WHEN CUM_REV_SHARE <= 0.90 THEN 'B' ELSE 'C' END AS ABC_CLASS,
            CASE WHEN CV <= 0.50 THEN 'X'
                 WHEN CV <= 1.00 THEN 'Y' ELSE 'Z' END            AS XYZ_CLASS,
            ROUND(AVG_DEMAND, 2)                                  AS AVG_WEEKLY_DEMAND,
            ROUND(STD_DEMAND, 2)                                  AS DEMAND_STD_DEV,
            ROUND(CV, 3)                                          AS DEMAND_CV,
            CEIL(P_SERVICE_Z * STD_DEMAND *
                CASE PERISHABILITY_TIER
                    WHEN 'Critical' THEN 0.45
                    WHEN 'High'     THEN 0.65
                    WHEN 'Medium'   THEN 0.85
                    ELSE 1.00
                END)                                              AS RECOMMENDED_SAFETY_STOCK,
            CEIL(AVG_DEMAND + P_SERVICE_Z * STD_DEMAND * 0.65)    AS REORDER_POINT_UNITS,
            CEIL(AVG_DEMAND * 1.35)                               AS MAX_BATCH_PREP_CAP,
            NVL(WASTE_PCT, 0)                                     AS AVG_WASTE_RATE_PCT,
            CASE
                WHEN PERISHABILITY_TIER IN ('Critical','High') AND CV > 0.75 THEN 'HIGH_RISK'
                WHEN PERISHABILITY_TIER IN ('Critical','High') OR CV > 0.75  THEN 'MEDIUM_RISK'
                ELSE 'LOW_RISK'
            END                                                   AS OVERPRODUCTION_RISK_TIER
        FROM RANKED
    ) SRC
    ON (TGT.CENTER_ID = SRC.CENTER_ID AND TGT.MEAL_ID = SRC.MEAL_ID)
    WHEN MATCHED THEN UPDATE SET
        TGT.ABC_CLASS                = SRC.ABC_CLASS,
        TGT.XYZ_CLASS                = SRC.XYZ_CLASS,
        TGT.ABC_XYZ_SEGMENT          = SRC.ABC_CLASS || SRC.XYZ_CLASS,
        TGT.AVG_WEEKLY_DEMAND        = SRC.AVG_WEEKLY_DEMAND,
        TGT.DEMAND_STD_DEV           = SRC.DEMAND_STD_DEV,
        TGT.DEMAND_CV                = SRC.DEMAND_CV,
        TGT.RECOMMENDED_SAFETY_STOCK = SRC.RECOMMENDED_SAFETY_STOCK,
        TGT.REORDER_POINT_UNITS      = SRC.REORDER_POINT_UNITS,
        TGT.MAX_BATCH_PREP_CAP       = SRC.MAX_BATCH_PREP_CAP,
        TGT.AVG_WASTE_RATE_PCT       = SRC.AVG_WASTE_RATE_PCT,
        TGT.OVERPRODUCTION_RISK_TIER = SRC.OVERPRODUCTION_RISK_TIER,
        TGT.ACTION_RECOMMENDATION    = CASE
            WHEN SRC.OVERPRODUCTION_RISK_TIER = 'HIGH_RISK'
                THEN 'Switch to split-shift micro-batches + ML forecast cap'
            WHEN SRC.OVERPRODUCTION_RISK_TIER = 'MEDIUM_RISK'
                THEN 'Apply dynamic ML safety stock + promo cap'
            ELSE 'Maintain automated weekly replenishment'
        END
    WHEN NOT MATCHED THEN INSERT (
        CENTER_ID, MEAL_ID, ABC_CLASS, XYZ_CLASS, ABC_XYZ_SEGMENT,
        AVG_WEEKLY_DEMAND, DEMAND_STD_DEV, DEMAND_CV,
        RECOMMENDED_SAFETY_STOCK, REORDER_POINT_UNITS, MAX_BATCH_PREP_CAP,
        AVG_WASTE_RATE_PCT, OVERPRODUCTION_RISK_TIER, ACTION_RECOMMENDATION
    ) VALUES (
        SRC.CENTER_ID, SRC.MEAL_ID, SRC.ABC_CLASS, SRC.XYZ_CLASS, SRC.ABC_CLASS || SRC.XYZ_CLASS,
        SRC.AVG_WEEKLY_DEMAND, SRC.DEMAND_STD_DEV, SRC.DEMAND_CV,
        SRC.RECOMMENDED_SAFETY_STOCK, SRC.REORDER_POINT_UNITS, SRC.MAX_BATCH_PREP_CAP,
        SRC.AVG_WASTE_RATE_PCT, SRC.OVERPRODUCTION_RISK_TIER,
        CASE
            WHEN SRC.OVERPRODUCTION_RISK_TIER = 'HIGH_RISK'
                THEN 'Switch to split-shift micro-batches + ML forecast cap'
            WHEN SRC.OVERPRODUCTION_RISK_TIER = 'MEDIUM_RISK'
                THEN 'Apply dynamic ML safety stock + promo cap'
            ELSE 'Maintain automated weekly replenishment'
        END
    );
    COMMIT;
END SP_REFRESH_INVENTORY_PLAN;
/
