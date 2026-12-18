"""Step 3: Build local SQLite analytical database & execute business SQL queries."""

import re
import sqlite3
from pathlib import Path
from typing import Any, Dict
import pandas as pd


INDEX_STATEMENTS = [
    "CREATE INDEX IF NOT EXISTS idx_fact_week ON fact_demand_waste (week);",
    "CREATE INDEX IF NOT EXISTS idx_fact_center_meal ON fact_demand_waste (center_id, meal_id);",
    "CREATE INDEX IF NOT EXISTS idx_fact_promo ON fact_demand_waste (promo_channel);",
]


def _parse_named_queries(sql_text: str) -> Dict[str, str]:
    """Split a multi-query SQL file marked with '-- [QUERY: name]' comments."""
    pattern = re.compile(r"--\s*\[QUERY:\s*([a-zA-Z0-9_]+)\s*\]")
    matches = list(pattern.finditer(sql_text))
    queries: Dict[str, str] = {}
    for idx, m in enumerate(matches):
        name = m.group(1)
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(sql_text)
        stmt = sql_text[start:end].strip()
        if stmt:
            queries[name] = stmt
    return queries


def build_and_run_sql_pipeline(cfg: Dict[str, Any], include_ml_tables: bool = False) -> Dict[str, pd.DataFrame]:
    """Load star-schema CSVs into SQLite, build indexes/views, and run analytics queries."""
    proc_dir = cfg["resolved_paths"]["processed_dir"]
    out_dir = cfg["resolved_paths"]["sql_outputs_dir"]
    sql_path = cfg["project_root"] / "sql" / "sqlite_analytics.sql"
    db_path = proc_dir / "foodwise.db"

    tables_to_load = {
        "dim_calendar": proc_dir / "dim_calendar.csv",
        "dim_center": proc_dir / "dim_center.csv",
        "dim_meal": proc_dir / "dim_meal.csv",
        "fact_demand_waste": proc_dir / "fact_demand_waste.csv",
    }
    if include_ml_tables:
        for opt_name in ["fact_ml_forecasts", "fact_inventory_plan"]:
            opt_path = proc_dir / f"{opt_name}.csv"
            if opt_path.exists():
                tables_to_load[opt_name] = opt_path

    conn = sqlite3.connect(db_path)
    try:
        for table_name, csv_path in tables_to_load.items():
            if not csv_path.exists():
                raise FileNotFoundError(f"Required processed table missing: {csv_path}")
            df = pd.read_csv(csv_path)
            df.to_sql(table_name, conn, if_exists="replace", index=False)

        cur = conn.cursor()
        for idx_sql in INDEX_STATEMENTS:
            cur.execute(idx_sql)

        cur.execute(
            """
            CREATE VIEW IF NOT EXISTS vw_executive_weekly_kpi AS
            SELECT
                cal.week,
                cal.week_start_date,
                cal.year_num,
                cal.year_quarter,
                COUNT(DISTINCT f.center_id) AS active_kitchens,
                SUM(f.num_orders) AS total_orders,
                ROUND(SUM(f.gross_revenue), 2) AS gross_revenue_inr,
                ROUND(SUM(f.est_gross_margin_amount), 2) AS est_gross_margin_inr,
                SUM(f.sim_legacy_prep_units) AS sim_prep_units,
                SUM(f.sim_wasted_units) AS sim_wasted_units,
                ROUND(SUM(f.sim_waste_cost), 2) AS sim_waste_cost_inr,
                ROUND(SUM(f.sim_wasted_units) * 100.0 / NULLIF(SUM(f.sim_legacy_prep_units), 0), 2) AS sim_waste_rate_pct,
                SUM(f.sim_stockout_risk_units) AS sim_stockout_units
            FROM fact_demand_waste f
            JOIN dim_calendar cal ON f.week = cal.week
            GROUP BY cal.week, cal.week_start_date, cal.year_num, cal.year_quarter;
            """
        )
        conn.commit()

        sql_text = Path(sql_path).read_text(encoding="utf-8")
        named_queries = _parse_named_queries(sql_text)
        if not named_queries:
            raise ValueError(f"No named queries found in {sql_path}")

        results: Dict[str, pd.DataFrame] = {}
        for name, query in named_queries.items():
            res_df = pd.read_sql_query(query, conn)
            res_df.to_csv(out_dir / f"{name}.csv", index=False)
            results[name] = res_df
    finally:
        conn.close()

    return results
