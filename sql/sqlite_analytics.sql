-- ============================================================================
-- FoodWise - Verified Executable SQLite Analytical Queries
-- Mirrors sql/oracle_analytics.sql for local end-to-end execution
-- ============================================================================

-- [QUERY: q1_executive_kpis]
SELECT
    COUNT(*)                                                     AS total_kitchen_meal_weeks,
    COUNT(DISTINCT center_id)                                    AS active_kitchens,
    COUNT(DISTINCT meal_id)                                      AS active_menu_items,
    SUM(num_orders)                                              AS total_orders,
    ROUND(SUM(gross_revenue), 2)                                 AS total_gross_revenue_inr,
    ROUND(SUM(est_gross_margin_amount), 2)                       AS est_gross_margin_inr,
    SUM(sim_legacy_prep_units)                                   AS sim_total_prep_units,
    SUM(sim_wasted_units)                                        AS sim_total_wasted_units,
    ROUND(SUM(sim_wasted_units) * 100.0 / NULLIF(SUM(sim_legacy_prep_units), 0), 2) AS sim_waste_rate_pct,
    ROUND(SUM(sim_waste_cost), 2)                                AS sim_total_waste_cost_inr,
    SUM(sim_stockout_risk_units)                                 AS sim_total_stockout_units,
    ROUND(SUM(sim_stockout_lost_margin), 2)                      AS sim_stockout_lost_margin_inr
FROM fact_demand_waste;

-- [QUERY: q2_category_waste_scorecard]
SELECT
    m.category,
    m.perishability_tier,
    m.est_shelf_life_days,
    SUM(f.num_orders)                                            AS total_orders,
    ROUND(SUM(f.gross_revenue), 2)                               AS gross_revenue_inr,
    SUM(f.sim_wasted_units)                                      AS sim_wasted_units,
    ROUND(SUM(f.sim_waste_cost), 2)                              AS sim_waste_cost_inr,
    ROUND(SUM(f.sim_wasted_units) * 100.0 / NULLIF(SUM(f.sim_legacy_prep_units), 0), 2) AS sim_waste_rate_pct,
    ROUND(SUM(f.sim_waste_cost) * 100.0 / SUM(SUM(f.sim_waste_cost)) OVER (), 2) AS share_of_total_waste_pct,
    RANK() OVER (ORDER BY SUM(f.sim_waste_cost) DESC)            AS waste_cost_rank
FROM fact_demand_waste f
JOIN dim_meal m ON f.meal_id = m.meal_id
GROUP BY m.category, m.perishability_tier, m.est_shelf_life_days
ORDER BY sim_waste_cost_inr DESC;

-- [QUERY: q3_abc_xyz_meal_matrix]
WITH meal_stats AS (
    SELECT
        m.meal_id,
        m.category,
        m.cuisine,
        m.perishability_tier,
        SUM(f.num_orders)                                        AS total_orders,
        SUM(f.gross_revenue)                                     AS total_revenue,
        SUM(f.sim_waste_cost)                                    AS total_waste_cost,
        AVG(f.num_orders)                                        AS avg_weekly_orders,
        AVG(f.num_orders * f.num_orders)                         AS avg_sq_orders
    FROM fact_demand_waste f
    JOIN dim_meal m ON f.meal_id = m.meal_id
    GROUP BY m.meal_id, m.category, m.cuisine, m.perishability_tier
),
pareto AS (
    SELECT
        meal_id,
        category,
        cuisine,
        perishability_tier,
        total_orders,
        ROUND(total_revenue, 2)                                  AS total_revenue_inr,
        ROUND(total_waste_cost, 2)                               AS total_waste_cost_inr,
        ROUND(
            SQRT(MAX(avg_sq_orders - avg_weekly_orders * avg_weekly_orders, 0.0))
            / NULLIF(avg_weekly_orders, 0),
            3
        )                                                        AS demand_cv,
        SUM(total_revenue) OVER (ORDER BY total_revenue DESC ROWS UNBOUNDED PRECEDING)
            / SUM(total_revenue) OVER ()                         AS cum_revenue_share
    FROM meal_stats
)
SELECT
    meal_id,
    category,
    cuisine,
    perishability_tier,
    total_orders,
    total_revenue_inr,
    total_waste_cost_inr,
    demand_cv,
    ROUND(cum_revenue_share * 100, 2)                            AS cum_revenue_pct,
    CASE
        WHEN cum_revenue_share <= 0.70 THEN 'A'
        WHEN cum_revenue_share <= 0.90 THEN 'B'
        ELSE 'C'
    END                                                          AS abc_class,
    CASE
        WHEN demand_cv <= 0.75 THEN 'X'
        WHEN demand_cv <= 1.25 THEN 'Y'
        ELSE 'Z'
    END                                                          AS xyz_class
FROM pareto
ORDER BY total_revenue_inr DESC;

-- [QUERY: q4_regional_center_efficiency]
SELECT
    c.region_code,
    c.center_type,
    COUNT(DISTINCT c.center_id)                                  AS kitchen_count,
    SUM(f.num_orders)                                            AS total_orders,
    ROUND(SUM(f.gross_revenue), 2)                               AS gross_revenue_inr,
    ROUND(SUM(f.sim_waste_cost), 2)                              AS sim_waste_cost_inr,
    ROUND(SUM(f.sim_wasted_units) * 100.0 / NULLIF(SUM(f.sim_legacy_prep_units), 0), 2) AS sim_waste_rate_pct,
    ROUND(AVG(f.sim_overproduction_risk_score), 1)               AS avg_risk_score
FROM fact_demand_waste f
JOIN dim_center c ON f.center_id = c.center_id
GROUP BY c.region_code, c.center_type
ORDER BY sim_waste_cost_inr DESC;

-- [QUERY: q5_promo_channel_impact]
SELECT
    f.promo_channel,
    COUNT(*)                                                     AS record_count,
    ROUND(AVG(f.discount_pct) * 100, 2)                          AS avg_discount_pct,
    ROUND(AVG(f.num_orders), 1)                                  AS avg_orders_per_week,
    ROUND(AVG(f.gross_revenue), 2)                               AS avg_revenue_per_week,
    ROUND(SUM(f.sim_wasted_units) * 100.0 / NULLIF(SUM(f.sim_legacy_prep_units), 0), 2) AS sim_waste_rate_pct,
    ROUND(SUM(f.sim_stockout_risk_units) * 100.0 / NULLIF(SUM(f.num_orders), 0), 2) AS stockout_rate_pct,
    ROUND(AVG(f.sim_overproduction_risk_score), 1)               AS avg_risk_score
FROM fact_demand_waste f
GROUP BY f.promo_channel
ORDER BY avg_orders_per_week DESC;

-- [QUERY: q6_weekly_momentum_trend]
WITH weekly_totals AS (
    SELECT
        f.week,
        cal.week_start_date,
        cal.year_quarter,
        SUM(f.num_orders)                                        AS weekly_orders,
        ROUND(SUM(f.gross_revenue), 2)                           AS weekly_revenue_inr,
        SUM(f.sim_wasted_units)                                  AS weekly_wasted_units,
        ROUND(SUM(f.sim_waste_cost), 2)                          AS weekly_waste_cost_inr
    FROM fact_demand_waste f
    JOIN dim_calendar cal ON f.week = cal.week
    GROUP BY f.week, cal.week_start_date, cal.year_quarter
)
SELECT
    week,
    week_start_date,
    year_quarter,
    weekly_orders,
    LAG(weekly_orders, 1) OVER (ORDER BY week)                   AS prev_week_orders,
    ROUND((weekly_orders - LAG(weekly_orders, 1) OVER (ORDER BY week)) * 100.0
          / NULLIF(LAG(weekly_orders, 1) OVER (ORDER BY week), 0), 2) AS wow_growth_pct,
    ROUND(AVG(weekly_orders) OVER (ORDER BY week ROWS BETWEEN 3 PRECEDING AND CURRENT ROW), 0) AS rolling_4wk_avg_orders,
    weekly_revenue_inr,
    weekly_wasted_units,
    weekly_waste_cost_inr
FROM weekly_totals
ORDER BY week;

-- [QUERY: q7_top15_high_waste_pairs]
WITH pair_summary AS (
    SELECT
        f.center_id,
        c.center_type,
        c.region_code,
        f.meal_id,
        m.category,
        m.cuisine,
        m.perishability_tier,
        SUM(f.num_orders)                                        AS total_orders,
        SUM(f.sim_wasted_units)                                  AS total_wasted_units,
        ROUND(SUM(f.sim_waste_cost), 2)                          AS total_waste_cost_inr,
        ROUND(SUM(f.sim_wasted_units) * 100.0 / NULLIF(SUM(f.sim_legacy_prep_units), 0), 2) AS waste_rate_pct,
        ROUND(AVG(f.sim_overproduction_risk_score), 1)           AS avg_risk_score
    FROM fact_demand_waste f
    JOIN dim_center c ON f.center_id = c.center_id
    JOIN dim_meal m   ON f.meal_id   = m.meal_id
    GROUP BY f.center_id, c.center_type, c.region_code, f.meal_id, m.category, m.cuisine, m.perishability_tier
    HAVING SUM(f.num_orders) >= 5000
),
ranked AS (
    SELECT
        pair_summary.*,
        DENSE_RANK() OVER (ORDER BY total_waste_cost_inr DESC)   AS intervention_priority
    FROM pair_summary
)
SELECT *
FROM ranked
WHERE intervention_priority <= 15
ORDER BY intervention_priority;
