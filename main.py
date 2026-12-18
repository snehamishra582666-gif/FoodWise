"""FoodWise – Smart Food Waste & Demand Intelligence System
End-to-End Pipeline Orchestrator.

Usage:
    python main.py
"""

import logging
import time
from src.config_loader import load_config
from src.dashboard_generator import build_interactive_dashboard
from src.data_cleaning import run_data_cleaning
from src.eda_analysis import run_eda_and_visuals
from src.excel_exporter import build_excel_workbook
from src.ml_forecasting import run_ml_forecasting
from src.report_generator import generate_reports
from src.sql_pipeline import build_and_run_sql_pipeline
from src.waste_inventory_sim import simulate_waste_and_inventory


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("FoodWise")


def main() -> None:
    t0 = time.perf_counter()
    cfg = load_config()
    logger.info("Starting %s v%s", cfg["project"]["name"], cfg["project"]["version"])

    logger.info("[1/7] Running data cleaning, validation, and dimension modeling...")
    train_clean, test_clean, dim_cal, dim_cen, dim_meal, audit = run_data_cleaning(cfg)
    logger.info("      Cleaned %s train rows, %s test rows.", audit["train_rows"], audit["test_rows"])

    logger.info("[2/7] Running domain-calibrated food waste & inventory simulation...")
    fact_df, sim_sum = simulate_waste_and_inventory(train_clean, dim_meal, cfg)
    logger.info(
        "      Total Orders: %s | Sim Waste Rate: %s%% | Sim Waste Cost: INR %s",
        f"{sim_sum['total_orders']:,}",
        sim_sum["sim_overall_waste_rate_pct"],
        f"{sim_sum['sim_total_waste_cost']:,.2f}",
    )

    logger.info("[3/7] Running EDA and generating 6 high-resolution Matplotlib/Seaborn charts...")
    eda_sum = run_eda_and_visuals(fact_df, dim_cal, dim_cen, dim_meal, cfg)
    logger.info("      Generated %s EDA figures in reports/figures/.", eda_sum["figures_generated"])

    logger.info("[4/7] Training & evaluating ML demand forecasting models (Chronological Split)...")
    ml_sum = run_ml_forecasting(fact_df, test_clean, dim_cal, dim_cen, dim_meal, cfg)
    logger.info(
        "      Best Model: %s | WAPE: %s%% | Holdout Waste Reduction: %s%% (INR %s saved)",
        ml_sum["best_model"],
        ml_sum["best_metrics"]["WAPE_pct"],
        ml_sum["val_waste_reduction_pct"],
        f"{ml_sum['val_waste_cost_savings_inr']:,.2f}",
    )

    logger.info("[5/7] Building SQLite analytical DB and executing all SQL queries...")
    sql_res = build_and_run_sql_pipeline(cfg, include_ml_tables=True)
    logger.info("      Executed %s analytical SQL queries -> data/processed/sql_outputs/.", len(sql_res))

    logger.info("[6/7] Generating Excel operational workbook & interactive HTML dashboard...")
    xl_path = build_excel_workbook(cfg, ml_sum)
    dash_path = build_interactive_dashboard(cfg, ml_sum)
    logger.info("      Excel: %s", xl_path)
    logger.info("      Dashboard: %s", dash_path)

    logger.info("[7/7] Generating Executive Markdown & PDF Project Reports...")
    rep_paths = generate_reports(cfg, ml_sum)
    logger.info("      Reports: %s & %s", rep_paths["markdown_report"], rep_paths["pdf_report"])

    elapsed = time.perf_counter() - t0
    logger.info("FoodWise end-to-end pipeline completed successfully in %.1fs.", elapsed)


if __name__ == "__main__":
    main()
