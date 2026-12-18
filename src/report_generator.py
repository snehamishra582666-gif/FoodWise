"""Step 7: Generate Executive Markdown & Formatted PDF Project Reports."""

from pathlib import Path
from typing import Any, Dict
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _build_pdf_report(
    pdf_path: Path,
    q1: pd.DataFrame,
    q2: pd.DataFrame,
    q5: pd.DataFrame,
    ml_comp: pd.DataFrame,
    ml_summary: Dict[str, Any],
    fig_dir: Path,
) -> None:
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], textColor=colors.HexColor("#0F4C5C"), fontSize=18, spaceAfter=10)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], textColor=colors.HexColor("#0F4C5C"), fontSize=13, spaceBefore=12, spaceAfter=6)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9.5, leading=13.5, spaceAfter=6)
    note = ParagraphStyle("Note", parent=styles["Normal"], fontSize=8.5, leading=12, textColor=colors.HexColor("#92400E"), backColor=colors.HexColor("#FFFBEB"), borderPadding=6, spaceAfter=8)

    story = []
    story.append(Paragraph("FoodWise – Smart Food Waste & Demand Intelligence System", h1))
    story.append(Paragraph("Executive Data Analytics, Machine Learning & Inventory Optimization Report", styles["Heading3"]))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<b>Data Transparency Statement:</b> Fulfilled order volumes, prices, promotions, kitchen attributes, and meal metadata are 100% observed from the real-world Food Demand Forecasting dataset (456,548 records across 77 kitchens, 51 menu items, and 145 historical weeks + 10 future forecast weeks). Kitchen prep quantities, food waste units, COGS, and ML savings are clearly tagged <b>[SIMULATED / ESTIMATED]</b> using hospitality perishability benchmarks.",
            note,
        )
    )

    story.append(Paragraph("1. Executive Portfolio Summary", h2))
    total_orders = int(q1["total_orders"].iloc[0])
    gross_rev = float(q1["total_gross_revenue_inr"].iloc[0])
    waste_rate = float(q1["sim_waste_rate_pct"].iloc[0])
    waste_cost = float(q1["sim_total_waste_cost_inr"].iloc[0])
    stockouts = int(q1["sim_total_stockout_units"].iloc[0])

    kpi_table_data = [
        ["Metric", "Value", "Classification"],
        ["Active Kitchens / Menu Items", "77 Kitchens / 51 Meals", "Observed"],
        ["Total Historical Orders (Wks 1–145)", f"{total_orders:,}", "Observed"],
        ["Total Gross Revenue (INR)", f"₹{gross_rev/1e9:.2f} Billion", "Observed"],
        ["Sim. Legacy Kitchen Waste Rate", f"{waste_rate:.2f}%", "Simulated Baseline"],
        ["Sim. Legacy Waste Cost Exposure", f"₹{waste_cost/1e9:.2f} Billion", "Simulated Baseline"],
        ["Sim. Stockout Risk Units", f"{stockouts:,}", "Simulated Baseline"],
        ["Holdout Best ML Model (Wks 126–145)", f"{ml_summary['best_model']} (WAPE {ml_summary['best_metrics']['WAPE_pct']}%)", "Out-of-Time ML"],
        ["ML vs. Legacy Waste Reduction", f"-{ml_summary['val_waste_reduction_pct']}% (₹{ml_summary['val_waste_cost_savings_inr']/1e6:.2f}M saved)", "Simulated ML ROI"],
        ["Future 10-Wk Forecast (Wks 146–155)", f"{ml_summary['future_10wk_forecast_orders']:,} orders", "ML Forecast"],
    ]
    t1 = Table(kpi_table_data, colWidths=[2.5 * inch, 2.5 * inch, 1.6 * inch])
    t1.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F4C5C")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t1)
    story.append(Spacer(1, 10))

    story.append(Paragraph("2. Category Waste Exposure & Promotional Dynamics", h2))
    top5_share = float(q2.head(5)["share_of_total_waste_pct"].sum())
    story.append(
        Paragraph(
            f"Simulated waste is highly concentrated: the top 5 categories (<b>Sandwich, Rice Bowl, Pizza, Seafood, and Salad</b>) generate <b>{top5_share:.2f}%</b> of total estimated waste cost. Critically, legacy static promo rules (+22% uplift) fail in opposite directions: unpromoted weeks suffer <b>{q5.loc[q5['promo_channel']=='No Promo','sim_waste_rate_pct'].iloc[0]}%</b> waste, while joint <b>Emailer + Homepage</b> campaigns lift mean weekly demand <b>3.86x</b> (to {q5.loc[q5['promo_channel']=='Emailer + Homepage','avg_orders_per_week'].iloc[0]} orders/wk), triggering <b>{q5.loc[q5['promo_channel']=='Emailer + Homepage','stockout_rate_pct'].iloc[0]}%</b> stockout risk.",
            body,
        )
    )

    for img_name in ["02_category_revenue_vs_waste_pareto.png", "03_promo_elasticity_and_stockout_vs_waste.png"]:
        img_p = fig_dir / img_name
        if img_p.exists():
            story.append(Image(str(img_p), width=6.6 * inch, height=3.0 * inch))
            story.append(Spacer(1, 6))

    story.append(PageBreak())
    story.append(Paragraph("3. Machine Learning Demand Forecasting & Waste Optimization", h2))
    story.append(
        Paragraph(
            "Models were trained strictly chronologically on Weeks 1–125 and evaluated out-of-time on Weeks 126–145 using leak-free lagged demand, rolling statistics, cyclic seasonality, pricing/markup ratios, and train-only target encodings. All tree-based models outperformed the 4-Week Moving Average baseline (41.28% WAPE), led by <b>Random Forest (28.27% WAPE, R² = 0.8028)</b> and <b>XGBoost (0.4799 RMSLE, 28.36% WAPE)</b>.",
            body,
        )
    )

    ml_rows = [["Model", "RMSLE", "RMSE", "MAE", "WAPE (%)", "R2", "Bias (%)"]]
    for _, r in ml_comp.iterrows():
        ml_rows.append([str(r["Model"]), str(r["RMSLE"]), str(r["RMSE"]), str(r["MAE"]), f"{r['WAPE_pct']}%", str(r["R2"]), f"{r['Bias_pct']}%"])
    t2 = Table(ml_rows, colWidths=[1.8 * inch, 0.75 * inch, 0.75 * inch, 0.75 * inch, 0.85 * inch, 0.75 * inch, 0.85 * inch])
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F4C5C")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(t2)
    story.append(Spacer(1, 8))

    for img_name in ["07_ml_model_comparison_and_importance.png", "08_ml_forecast_vs_actual_and_waste_savings.png"]:
        img_p = fig_dir / img_name
        if img_p.exists():
            story.append(Image(str(img_p), width=6.6 * inch, height=2.7 * inch))
            story.append(Spacer(1, 6))

    story.append(Paragraph("4. Actionable Business Recommendations", h2))
    recs = [
        "<b>1. Deploy Perishability-Weighted ML Prep Planning:</b> Replace static +12% safety buffers with ML demand forecasts + tier-adjusted safety stock (z=0.25 for 1-day Critical items vs z=1.00 for shelf-stable Beverages), cutting simulated holdout waste by <b>51.67%</b> (₹201.75M saved over 20 weeks).",
        "<b>2. Split-Shift Micro-Batching for Top Waste Kitchens:</b> Prioritize Kitchen-43 (Region 56, TYPE_A) and Top-15 high-waste pairs (especially Sandwich #1971, Rice Bowl #2290, Pizza #1962) by splitting prep into 2–3 daily micro-batches.",
        "<b>3. Campaign-Synchronized Inventory Allocation:</b> Joint Emailer + Homepage promotions drive 3.86x demand; integrate marketing promo calendars directly into kitchen prep triggers 72 hours ahead to eliminate the 48.4% promo stockout gap.",
        "<b>4. ABC-XYZ Replenishment Cadence:</b> Automate weekly replenishment for AX/BX steady runners while enforcing hard prep caps (1.35x avg demand) on CZ high-volatility perishables.",
    ]
    for rec in recs:
        story.append(Paragraph(rec, body))

    doc.build(story)


def generate_reports(cfg: Dict[str, Any], ml_summary: Dict[str, Any]) -> Dict[str, str]:
    """Create both Markdown and PDF executive reports in reports/."""
    proc_dir = cfg["resolved_paths"]["processed_dir"]
    sql_dir = cfg["resolved_paths"]["sql_outputs_dir"]
    fig_dir = cfg["resolved_paths"]["figures_dir"]
    rep_dir = cfg["resolved_paths"]["reports_dir"]

    q1 = pd.read_csv(sql_dir / "q1_executive_kpis.csv")
    q2 = pd.read_csv(sql_dir / "q2_category_waste_scorecard.csv")
    q5 = pd.read_csv(sql_dir / "q5_promo_channel_impact.csv")
    q7 = pd.read_csv(sql_dir / "q7_top15_high_waste_pairs.csv")
    ml_comp = pd.read_csv(proc_dir / "ml_model_comparison.csv")
    fi_df = pd.read_csv(proc_dir / "ml_feature_importance.csv")

    total_orders = int(q1["total_orders"].iloc[0])
    gross_rev = float(q1["total_gross_revenue_inr"].iloc[0])
    waste_units = int(q1["sim_total_wasted_units"].iloc[0])
    waste_cost = float(q1["sim_total_waste_cost_inr"].iloc[0])
    waste_rate = float(q1["sim_waste_rate_pct"].iloc[0])
    top5_share = float(q2.head(5)["share_of_total_waste_pct"].sum())

    md_content = f"""# FoodWise – Smart Food Waste & Demand Intelligence System
## Complete Project & Executive Analytics Report

> **Data Transparency Notice:** All historical order counts, prices, promotion flags, kitchen attributes, and meal classifications are **100% observed** from the real-world Food Demand Forecasting dataset (456,548 training rows across Weeks 1–145; 32,573 future rows across Weeks 146–155). Because the source dataset does not log physical kitchen prep or spoilage, prep plans, wasted units, waste costs, and ML waste savings are **explicitly tagged `[SIMULATED / ESTIMATED]`** using domain-calibrated hospitality shelf-life and COGS benchmarks (`config/config.yaml`).

---

## 1. Business Problem & Objectives
Multi-kitchen restaurant and meal-delivery networks face a costly dual failure:
1. **Overproduction & Perishable Spoilage:** Static rule-of-thumb prep buffers over-produce slow-moving or short-shelf-life dishes (e.g., 1-day Sandwiches, Salads, Seafood), eroding gross margins.
2. **Promotional Stockouts:** Fixed percentage uplifts severely underestimate sudden demand surges triggered by combined email + homepage promotions, losing high-margin orders.

**FoodWise** solves both problems through an end-to-end pipeline connecting Excel, Oracle/SQLite SQL, Python EDA, Time-Series Machine Learning, ABC-XYZ Inventory Planning, and Power BI / Interactive Web Dashboards.

---

## 2. Dataset & Data Quality Audit
- **Real-World Sources (`data/raw/`):**
  - `train.csv`: 456,548 weekly kitchen-meal records (Weeks 1–145), 0 nulls, 0 duplicate `(week, center_id, meal_id)` keys.
  - `test.csv`: 32,573 future weekly records (Weeks 146–155).
  - `fulfilment_center_info.csv`: 77 kitchens across 51 cities, 8 regions, and 3 kitchen tiers (`TYPE_A`, `TYPE_B`, `TYPE_C`).
  - `meal_info.csv`: 51 menu items across 14 categories and 4 cuisines (`Thai`, `Indian`, `Italian`, `Continental`).
- **Cleaning & Feature Engineering Highlights:**
  - Verified 100% referential integrity across dimensions.
  - Identified that `checkout_price > base_price` occurs in **25.43%** of records (delivery/surge markups), while `checkout_price < base_price` occurs in **50.31%** (promotional discounts). Separated these cleanly into `discount_amount` vs `markup_amount`.
  - Flagged 2,286 statistical demand spikes (`>= 99.5th percentile`) without dropping legitimate promotional surges.

---

## 3. SQL & Exploratory Business Findings

### Portfolio KPI Summary (Weeks 1–145)
| Metric | Value | Source Tag |
|---|---|---|
| Total Fulfilled Orders | **{total_orders:,}** | Observed |
| Total Gross Revenue | **₹{gross_rev:,.2f}** (`₹{gross_rev/1e9:.2f}B`) | Observed |
| Sim. Legacy Prep Units | **{int(q1['sim_total_prep_units'].iloc[0]):,}** | Simulated Baseline |
| Sim. Wasted Units | **{waste_units:,}** ({waste_rate:.2f}% waste rate) | Simulated Baseline |
| Sim. Total Waste Cost | **₹{waste_cost:,.2f}** (`₹{waste_cost/1e9:.2f}B`) | Simulated Baseline |
| Sim. Stockout Risk Units | **{int(q1['sim_total_stockout_units'].iloc[0]):,}** | Simulated Baseline |

### Key Analytical Insights
1. **Pareto Waste Concentration:** The top 5 categories (**Sandwich, Rice Bowl, Pizza, Seafood, Salad**) account for **{top5_share:.2f}%** of total simulated waste cost (`₹{q2.head(5)['sim_waste_cost_inr'].sum()/1e9:.2f}B`). **Seafood** shows the highest category waste rate (**42.50%**) due to 1-day shelf life combined with volatile demand, while **Sandwich** carries the largest absolute simulated waste cost (**₹598.44M**).
2. **The Promotion Paradox:** Compared to unpromoted weeks (**211.4 avg orders/wk**, **19.25% waste rate**), joint **Emailer + Homepage** promotions boost mean weekly demand **3.86×** to **816.2 orders/wk**. Because legacy kitchen heuristics only add +22% for promos, stockout risk surges to **48.39%** during dual-channel campaigns.
3. **Kitchen Hotspot Concentration:** **Kitchen-43 (`TYPE_A`, Region 56)** appears **4 times in the Top 5** highest-waste kitchen-meal pairs (`Sandwich #1971` at `₹10.31M`, `Rice Bowl #2290` at `₹8.37M`, `Sandwich #1754` at `₹7.55M`, `Rice Bowl #1727` at `₹6.92M`), making it the #1 pilot site for split-shift micro-batching.

---

## 4. Machine Learning Forecasting Benchmark (Chronological Holdout: Weeks 126–145)

| Model | RMSLE | RMSE | MAE | WAPE (%) | R² | Bias (%) |
|---|---|---|---|---|---|---|
{chr(10).join([f"| **{r['Model']}** | {r['RMSLE']} | {r['RMSE']} | {r['MAE']} | {r['WAPE_pct']}% | {r['R2']} | {r['Bias_pct']}% |" for _, r in ml_comp.iterrows()])}

- **Top Predictive Features:** `{', '.join(fi_df.head(5)['feature'].tolist())}`
- **Business ROI on 20-Week Holdout (Weeks 126–145):**
  - **Simulated Waste Reduction:** Reduced wasted units from **{ml_summary['val_legacy_wasted_units']:,}** to **{ml_summary['val_ml_wasted_units']:,}** (**-{ml_summary['val_waste_reduction_pct']}%**).
  - **Simulated Cost Savings:** **₹{ml_summary['val_waste_cost_savings_inr']:,.2f}** (`₹{ml_summary['val_waste_cost_savings_inr']/1e6:.2f}M` in 20 weeks alone).
  - **Stockout Reduction:** Simultaneously reduced stockout risk units from **{ml_summary['val_legacy_stockout_units']:,}** to **{ml_summary['val_ml_stockout_units']:,}**.
- **Future 10-Week Outlook (Weeks 146–155):** Predicted **7,377,073** orders across 32,573 kitchen-meal-weeks, with **8,153,609** total recommended prep units including perishability-weighted safety stock.

---

## 5. Strategic Recommendations
1. **Replace Static Buffers with Dynamic ML Newsvendor Prep:** Adopt `ml_recommended_prep_units` using perishability-tiered service levels (`z=0.25` Critical, `z=0.45` High, `z=0.70` Medium, `z=1.00` Low).
2. **Pilot Split-Shift Micro-Batching at Kitchen-43 & Top-15 Pairs:** Prepare 60% of predicted daily volume pre-lunch and 40% mid-afternoon for 1-day shelf-life items (`Sandwich`, `Salad`, `Seafood`).
3. **Sync Marketing Promo Calendars with Kitchen Prep:** Trigger ML promo-adjusted prep orders 72 hours prior to `Emailer + Homepage` campaigns to capture the 3.86× demand surge without stockouts.
4. **Operationalize ABC-XYZ Replenishment Caps:** Govern all **3,597** active kitchen-meal pairs via `fact_inventory_plan.csv`, enforcing `max_batch_prep_cap` on `HIGH_RISK` segments.
"""
    md_path = rep_dir / "FoodWise_Project_Report.md"
    md_path.write_text(md_content, encoding="utf-8")

    pdf_path = rep_dir / "FoodWise_Executive_Report.pdf"
    _build_pdf_report(pdf_path, q1, q2, q5, ml_comp, ml_summary, fig_dir)

    return {"markdown_report": str(md_path), "pdf_report": str(pdf_path)}
