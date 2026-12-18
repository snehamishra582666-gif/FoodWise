"""Automated end-to-end validation suite for FoodWise pipeline outputs."""

import sqlite3
import unittest
from pathlib import Path
import pandas as pd
from src.config_loader import load_config


class TestFoodWisePipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cfg = load_config()
        cls.root = cls.cfg["project_root"]
        cls.proc = cls.cfg["resolved_paths"]["processed_dir"]
        cls.sql_out = cls.cfg["resolved_paths"]["sql_outputs_dir"]
        cls.fig_dir = cls.cfg["resolved_paths"]["figures_dir"]
        cls.exp_dir = cls.cfg["resolved_paths"]["exports_dir"]
        cls.rep_dir = cls.cfg["resolved_paths"]["reports_dir"]
        cls.dash_dir = cls.cfg["resolved_paths"]["dashboard_dir"]

    def test_star_schema_files_exist_and_nonempty(self) -> None:
        expected = [
            "dim_calendar.csv",
            "dim_center.csv",
            "dim_meal.csv",
            "fact_demand_waste.csv",
            "fact_ml_forecasts.csv",
            "fact_inventory_plan.csv",
            "ml_model_comparison.csv",
        ]
        for fname in expected:
            fpath = self.proc / fname
            self.assertTrue(fpath.exists(), f"Missing processed file: {fpath}")
            df = pd.read_csv(fpath)
            self.assertGreater(len(df), 0, f"Empty file: {fpath}")

    def test_waste_simulation_invariants(self) -> None:
        fact = pd.read_csv(self.proc / "fact_demand_waste.csv")
        self.assertEqual(len(fact), 456548)
        self.assertFalse(fact.isnull().any().any(), "Unexpected nulls in fact_demand_waste")
        self.assertTrue((fact["sim_wasted_units"] <= fact["sim_overproduction_units"]).all())
        self.assertTrue((fact["sim_waste_cost"] >= 0).all())
        self.assertTrue((fact["sim_overproduction_risk_score"].between(0, 100)).all())

    def test_sqlite_database_and_queries(self) -> None:
        db_path = self.proc / "foodwise.db"
        self.assertTrue(db_path.exists(), "Missing SQLite database foodwise.db")
        conn = sqlite3.connect(db_path)
        try:
            tables = {
                row[0]
                for row in conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')").fetchall()
            }
            for req in [
                "dim_calendar",
                "dim_center",
                "dim_meal",
                "fact_demand_waste",
                "fact_ml_forecasts",
                "fact_inventory_plan",
                "vw_executive_weekly_kpi",
            ]:
                self.assertIn(req, tables)
        finally:
            conn.close()

        for qfile in [
            "q1_executive_kpis.csv",
            "q2_category_waste_scorecard.csv",
            "q3_abc_xyz_meal_matrix.csv",
            "q4_regional_center_efficiency.csv",
            "q5_promo_channel_impact.csv",
            "q6_weekly_momentum_trend.csv",
            "q7_top15_high_waste_pairs.csv",
        ]:
            self.assertTrue((self.sql_out / qfile).exists(), f"Missing SQL output: {qfile}")

    def test_ml_forecasts_and_inventory_plan(self) -> None:
        fc = pd.read_csv(self.proc / "fact_ml_forecasts.csv")
        self.assertIn("VALIDATION", set(fc["split_type"]))
        self.assertIn("FUTURE_FORECAST", set(fc["split_type"]))
        self.assertTrue((fc["ml_pred_orders"] >= 0).all())
        self.assertTrue((fc["ml_recommended_prep_units"] >= 1).all())

        inv = pd.read_csv(self.proc / "fact_inventory_plan.csv")
        self.assertTrue(set(inv["abc_class"]).issubset({"A", "B", "C"}))
        self.assertTrue(set(inv["xyz_class"]).issubset({"X", "Y", "Z"}))

    def test_deliverables_generated(self) -> None:
        self.assertTrue((self.exp_dir / "FoodWise_Analytics_Workbook.xlsx").exists())
        self.assertTrue((self.dash_dir / "index.html").exists())
        self.assertTrue((self.rep_dir / "FoodWise_Project_Report.md").exists())
        self.assertTrue((self.rep_dir / "FoodWise_Executive_Report.pdf").exists())
        self.assertTrue((self.root / "models" / "best_demand_model.joblib").exists())
        figs = list(self.fig_dir.glob("*.png"))
        self.assertEqual(len(figs), 8, f"Expected 8 PNG figures, found {len(figs)}")


if __name__ == "__main__":
    unittest.main()
