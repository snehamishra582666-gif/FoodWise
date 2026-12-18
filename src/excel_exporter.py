"""Step 6a: Generate formatted, formula-driven Excel Operational Workbook."""

from typing import Any, Dict
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
import pandas as pd


HEADER_FILL = PatternFill(start_color="0F4C5C", end_color="0F4C5C", fill_type="solid")
SUBHEADER_FILL = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="0F4C5C")
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="1E293B")
THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def _style_table_sheet(
    ws: openpyxl.worksheet.worksheet.Worksheet,
    title: str,
    subtitle: str,
    df: pd.DataFrame,
    currency_cols: set[str] | None = None,
    pct_cols: set[str] | None = None,
    int_cols: set[str] | None = None,
) -> None:
    currency_cols = currency_cols or set()
    pct_cols = pct_cols or set()
    int_cols = int_cols or set()

    ws["A1"] = title
    ws["A1"].font = TITLE_FONT
    ws["A2"] = subtitle
    ws["A2"].font = Font(name="Calibri", size=10, italic=True, color="475569")

    start_row = 4
    for c_idx, col_name in enumerate(df.columns, start=1):
        cell = ws.cell(row=start_row, column=c_idx, value=str(col_name).replace("_", " ").title())
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER

    for r_idx, row in enumerate(df.itertuples(index=False), start=start_row + 1):
        for c_idx, (col_name, val) in enumerate(zip(df.columns, row), start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.border = THIN_BORDER
            if col_name in currency_cols:
                cell.number_format = "₹#,##0.00"
            elif col_name in pct_cols:
                cell.number_format = "0.00"
            elif col_name in int_cols:
                cell.number_format = "#,##0"

    ws.freeze_panes = f"A{start_row + 1}"
    ws.auto_filter.ref = f"A{start_row}:{get_column_letter(len(df.columns))}{start_row + len(df)}"

    for c_idx, col_name in enumerate(df.columns, start=1):
        col_vals = [str(v) for v in df[col_name].head(50).tolist()] + [str(col_name).replace("_", " ")]
        max_len = min(max(len(s) for s in col_vals) + 4, 38)
        ws.column_dimensions[get_column_letter(c_idx)].width = max(max_len, 12)


def build_excel_workbook(cfg: Dict[str, Any], ml_summary: Dict[str, Any]) -> str:
    """Create multi-tab FoodWise Analytics Workbook in data/exports/."""
    proc_dir = cfg["resolved_paths"]["processed_dir"]
    sql_dir = cfg["resolved_paths"]["sql_outputs_dir"]
    exp_dir = cfg["resolved_paths"]["exports_dir"]

    q1 = pd.read_csv(sql_dir / "q1_executive_kpis.csv")
    q2 = pd.read_csv(sql_dir / "q2_category_waste_scorecard.csv")
    q5 = pd.read_csv(sql_dir / "q5_promo_channel_impact.csv")
    q7 = pd.read_csv(sql_dir / "q7_top15_high_waste_pairs.csv")
    ml_comp = pd.read_csv(proc_dir / "ml_model_comparison.csv")
    inv_plan = pd.read_csv(proc_dir / "fact_inventory_plan.csv")
    forecasts = pd.read_csv(proc_dir / "fact_ml_forecasts.csv")
    dim_meal = pd.read_csv(proc_dir / "dim_meal.csv")
    dim_center = pd.read_csv(proc_dir / "dim_center.csv")

    wb = openpyxl.Workbook()

    # Sheet 1: Executive KPI Summary
    ws1 = wb.active
    ws1.title = "Executive_KPI_Summary"
    ws1["A1"] = "FoodWise – Smart Food Waste & Demand Intelligence System"
    ws1["A1"].font = TITLE_FONT
    ws1["A2"] = "Note: Orders & Revenue are observed from real-world dataset (Weeks 1–145). Waste & Prep metrics are clearly tagged [SIMULATED]."

    kpi_rows = [
        ("Active Kitchens (Centers)", int(q1["active_kitchens"].iloc[0]), "Real Observed"),
        ("Active Menu Items", int(q1["active_menu_items"].iloc[0]), "Real Observed"),
        ("Total Kitchen-Meal-Weeks", int(q1["total_kitchen_meal_weeks"].iloc[0]), "Real Observed"),
        ("Total Fulfilled Orders", int(q1["total_orders"].iloc[0]), "Real Observed"),
        ("Total Gross Revenue (INR)", float(q1["total_gross_revenue_inr"].iloc[0]), "Real Observed"),
        ("Est. Gross Margin (INR)", float(q1["est_gross_margin_inr"].iloc[0]), "Estimated (COGS Model)"),
        ("Legacy Planned Prep Units", int(q1["sim_total_prep_units"].iloc[0]), "Simulated Baseline"),
        ("Legacy Wasted Units", int(q1["sim_total_wasted_units"].iloc[0]), "Simulated Baseline"),
        ("Legacy Waste Rate (%)", float(q1["sim_waste_rate_pct"].iloc[0]), "Simulated Baseline"),
        ("Legacy Waste Cost (INR)", float(q1["sim_total_waste_cost_inr"].iloc[0]), "Simulated Baseline"),
        ("Holdout Best ML Model", ml_summary["best_model"], "Validation Weeks 126-145"),
        ("Holdout Waste Reduction (%)", ml_summary["val_waste_reduction_pct"], "Simulated ML vs Legacy"),
        ("Holdout Waste Cost Savings (INR)", ml_summary["val_waste_cost_savings_inr"], "Simulated ML vs Legacy"),
        ("Future 10-Wk Forecast Orders (Wks 146-155)", ml_summary["future_10wk_forecast_orders"], "ML Forecast"),
        ("Future 10-Wk Recommended Prep Units", ml_summary["future_10wk_recommended_prep"], "ML + Safety Stock"),
    ]
    kpi_df = pd.DataFrame(kpi_rows, columns=["KPI_Metric", "Value", "Data_Source_Tag"])
    _style_table_sheet(
        ws1,
        "FoodWise Executive KPI Scorecard",
        "Real observed demand paired with transparently simulated waste & ML optimization impact.",
        kpi_df,
    )
    for r in range(5, 5 + len(kpi_df)):
        metric_name = ws1.cell(row=r, column=1).value or ""
        val_cell = ws1.cell(row=r, column=2)
        if "INR" in metric_name:
            val_cell.number_format = "₹#,##0.00"
        elif "(%)" in metric_name:
            val_cell.number_format = "0.00"
        elif isinstance(val_cell.value, int):
            val_cell.number_format = "#,##0"

    # Sheet 2: Category Waste Scorecard with live Excel SUM formulas
    ws2 = wb.create_sheet("Category_Waste_Scorecard")
    _style_table_sheet(
        ws2,
        "Category & Perishability Waste Scorecard",
        "Observed orders/revenue vs. simulated category spoilage & waste exposure.",
        q2,
        currency_cols={"gross_revenue_inr", "sim_waste_cost_inr"},
        pct_cols={"sim_waste_rate_pct", "share_of_total_waste_pct"},
        int_cols={"est_shelf_life_days", "total_orders", "sim_wasted_units", "waste_cost_rank"},
    )
    tot_row = 5 + len(q2)
    ws2.cell(row=tot_row, column=1, value="TOTAL").font = BOLD_FONT
    for col_i in [4, 5, 6, 7]:
        col_let = get_column_letter(col_i)
        c = ws2.cell(row=tot_row, column=col_i, value=f"=SUM({col_let}5:{col_let}{tot_row-1})")
        c.font = BOLD_FONT
        c.fill = SUBHEADER_FILL
        c.border = THIN_BORDER
        c.number_format = "₹#,##0.00" if col_i in [5, 7] else "#,##0"

    # Sheet 3: Promo Channel Impact
    ws3 = wb.create_sheet("Promo_Channel_Impact")
    _style_table_sheet(
        ws3,
        "Promotional Channel Lift vs. Overproduction & Stockout Risk",
        "Demonstrates why static promo uplifts fail during Emailer + Homepage campaigns.",
        q5,
        currency_cols={"avg_revenue_per_week"},
        pct_cols={"avg_discount_pct", "sim_waste_rate_pct", "stockout_rate_pct"},
        int_cols={"record_count"},
    )

    # Sheet 4: Top 15 High-Waste Pairs
    ws4 = wb.create_sheet("High_Waste_Interventions")
    _style_table_sheet(
        ws4,
        "Top 15 High-Waste Kitchen-Meal Pairs",
        "Highest simulated waste cost combinations prioritized for split-shift micro-batching.",
        q7,
        currency_cols={"total_waste_cost_inr"},
        pct_cols={"waste_rate_pct"},
        int_cols={"total_orders", "total_wasted_units", "intervention_priority"},
    )

    # Sheet 5: ABC-XYZ Inventory Plan (Top 500 by avg weekly demand)
    inv_enriched = (
        inv_plan.merge(dim_center[["center_id", "region_code", "center_type"]], on="center_id", how="left")
        .merge(dim_meal[["meal_id", "category", "cuisine", "perishability_tier"]], on="meal_id", how="left")
        .sort_values("avg_weekly_demand", ascending=False)
        .head(500)
    )
    ws5 = wb.create_sheet("ABC_XYZ_Inventory_Plan")
    _style_table_sheet(
        ws5,
        "ABC-XYZ Inventory & Safety Stock Master Plan (Top 500 Active Pairs)",
        "Dynamic safety stock & reorder points weighted by perishability tier.",
        inv_enriched,
        pct_cols={"avg_waste_rate_pct"},
        int_cols={"recommended_safety_stock", "reorder_point_units", "max_batch_prep_cap"},
    )

    # Sheet 6: ML Model Benchmark & Future 10-Week Summary
    ws6 = wb.create_sheet("ML_Benchmark_and_Forecast")
    _style_table_sheet(
        ws6,
        "ML Demand Forecasting Model Benchmark (Holdout Weeks 126–145)",
        "Chronological out-of-time evaluation comparing Baseline vs Ridge, RF, HistGB, and XGBoost.",
        ml_comp,
    )
    fut_agg = (
        forecasts[forecasts["split_type"] == "FUTURE_FORECAST"]
        .groupby("week", as_index=False)
        .agg(
            predicted_orders=("ml_pred_orders", "sum"),
            recommended_prep_units=("ml_recommended_prep_units", "sum"),
            total_safety_stock=("safety_stock_units", "sum"),
        )
    )
    fut_start = 6 + len(ml_comp) + 2
    ws6.cell(row=fut_start - 1, column=1, value="10-Week Recursive Future Forecast Summary (Weeks 146–155)").font = TITLE_FONT
    for c_idx, col_name in enumerate(fut_agg.columns, start=1):
        cell = ws6.cell(row=fut_start, column=c_idx, value=col_name.replace("_", " ").title())
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.border = THIN_BORDER
    for r_idx, row in enumerate(fut_agg.itertuples(index=False), start=fut_start + 1):
        for c_idx, val in enumerate(row, start=1):
            c = ws6.cell(row=r_idx, column=c_idx, value=val)
            c.border = THIN_BORDER
            if c_idx > 1:
                c.number_format = "#,##0"

    out_path = exp_dir / "FoodWise_Analytics_Workbook.xlsx"
    wb.save(out_path)
    return str(out_path)
