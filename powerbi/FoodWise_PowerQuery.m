// ============================================================================
// FoodWise - Power Query (M) Ingestion Templates
// Replace ProjectDataFolder with your local path to FoodWise\data\processed\
// ============================================================================

// Parameter: ProjectDataFolder = "C:\Users\sneha\OneDrive\Desktop\FoodWise\data\processed\"

// 1. dim_calendar
let
    Source = Csv.Document(File.Contents(ProjectDataFolder & "dim_calendar.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    ChangedTypes = Table.TransformColumnTypes(PromotedHeaders, {
        {"week", Int64.Type},
        {"week_start_date", type date},
        {"year_num", Int64.Type},
        {"quarter_num", Int64.Type},
        {"year_quarter", type text},
        {"month_num", Int64.Type},
        {"month_name", type text},
        {"week_of_year", Int64.Type},
        {"is_holiday_season", Int64.Type}
    })
in
    ChangedTypes

// 2. dim_center
let
    Source = Csv.Document(File.Contents(ProjectDataFolder & "dim_center.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    ChangedTypes = Table.TransformColumnTypes(PromotedHeaders, {
        {"center_id", Int64.Type},
        {"city_code", Int64.Type},
        {"region_code", Int64.Type},
        {"center_type", type text},
        {"op_area", type number},
        {"center_label", type text},
        {"kitchen_size_tier", type text}
    })
in
    ChangedTypes

// 3. dim_meal
let
    Source = Csv.Document(File.Contents(ProjectDataFolder & "dim_meal.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    ChangedTypes = Table.TransformColumnTypes(PromotedHeaders, {
        {"meal_id", Int64.Type},
        {"category", type text},
        {"cuisine", type text},
        {"meal_label", type text},
        {"est_shelf_life_days", Int64.Type},
        {"est_spoilage_rate", type number},
        {"est_cogs_pct", type number},
        {"perishability_tier", type text}
    })
in
    ChangedTypes

// 4. fact_demand_waste
let
    Source = Csv.Document(File.Contents(ProjectDataFolder & "fact_demand_waste.csv"), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.None]),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    ChangedTypes = Table.TransformColumnTypes(PromotedHeaders, {
        {"id", Int64.Type},
        {"week", Int64.Type},
        {"center_id", Int64.Type},
        {"meal_id", Int64.Type},
        {"checkout_price", type number},
        {"base_price", type number},
        {"discount_pct", type number},
        {"promo_channel", type text},
        {"num_orders", Int64.Type},
        {"gross_revenue", type number},
        {"est_unit_cost", type number},
        {"est_gross_margin_amount", type number},
        {"sim_legacy_prep_units", Int64.Type},
        {"sim_overproduction_units", Int64.Type},
        {"sim_wasted_units", Int64.Type},
        {"sim_stockout_risk_units", Int64.Type},
        {"sim_waste_cost", type number},
        {"sim_waste_rate_pct", type number},
        {"sim_overproduction_risk_score", type number}
    })
in
    ChangedTypes
