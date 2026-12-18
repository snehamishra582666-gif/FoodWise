"""Step 2: Domain-calibrated Food Waste, Overproduction Risk & Inventory Planning simulation.

Transparency note:
The source Food Demand Forecasting dataset captures fulfilled orders (`num_orders`)
and pricing (`base_price`, `checkout_price`), but lacks direct kitchen preparation logs
or physical spoilage counts. This module creates an explicitly tagged simulation layer
(`est_*` and `sim_*` columns) calibrated to restaurant industry perishability and COGS benchmarks.
"""

from typing import Any, Dict, Tuple
import numpy as np
import pandas as pd


def simulate_waste_and_inventory(
    train_clean: pd.DataFrame,
    dim_meal: pd.DataFrame,
    cfg: Dict[str, Any],
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Simulate legacy kitchen prep, overproduction, food waste, and inventory metrics."""
    sim_cfg = cfg["simulation_assumptions"]
    rng = np.random.default_rng(int(cfg["project"]["random_seed"]))

    df = train_clean.merge(
        dim_meal[["meal_id", "category", "est_shelf_life_days", "est_spoilage_rate", "est_cogs_pct", "perishability_tier"]],
        on="meal_id",
        how="left",
    ).sort_values(["center_id", "meal_id", "week"]).reset_index(drop=True)

    # Estimated unit food cost (COGS) & gross margin based on category profile
    df["est_unit_cost"] = (df["base_price"] * df["est_cogs_pct"]).round(2)
    df["est_gross_margin_amount"] = (df["gross_revenue"] - (df["est_unit_cost"] * df["num_orders"])).round(2)

    # Legacy kitchen planning baseline: shifted 4-week rolling average per (center, meal)
    grp = df.groupby(["center_id", "meal_id"], sort=False)["num_orders"]
    shifted_orders = grp.shift(1)
    roll4 = (
        shifted_orders.groupby([df["center_id"], df["meal_id"]], sort=False)
        .rolling(window=4, min_periods=1)
        .mean()
        .reset_index(level=[0, 1], drop=True)
    )
    # Week 1 cold-start fallback uses actual orders with slight variance
    baseline_expectation = roll4.fillna(df["num_orders"]).values

    # Legacy kitchens apply a fixed safety buffer + manual promo uplift + execution noise
    safety_mult = 1.0 + float(sim_cfg["legacy_safety_buffer_pct"])
    has_promo = ((df["emailer_for_promotion"] == 1) | (df["homepage_featured"] == 1)).astype(float).values
    promo_mult = 1.0 + has_promo * float(sim_cfg["legacy_promo_overestimate_pct"])
    kitchen_noise = np.clip(rng.normal(loc=1.0, scale=0.045, size=len(df)), 0.88, 1.15)

    sim_prep = np.ceil(baseline_expectation * safety_mult * promo_mult * kitchen_noise).astype(int)
    sim_prep = np.maximum(sim_prep, 1)
    df["sim_legacy_prep_units"] = sim_prep

    # Overproduction vs unmet demand (stockout risk)
    excess = np.maximum(df["sim_legacy_prep_units"] - df["num_orders"], 0)
    shortfall = np.maximum(df["num_orders"] - df["sim_legacy_prep_units"], 0)

    df["sim_overproduction_units"] = excess
    df["sim_wasted_units"] = np.round(excess * df["est_spoilage_rate"]).astype(int)
    df["sim_carried_over_units"] = df["sim_overproduction_units"] - df["sim_wasted_units"]
    df["sim_stockout_risk_units"] = shortfall

    df["sim_waste_cost"] = (df["sim_wasted_units"] * df["est_unit_cost"]).round(2)
    df["sim_stockout_lost_margin"] = (
        df["sim_stockout_risk_units"] * np.maximum(df["checkout_price"] - df["est_unit_cost"], 0.0)
    ).round(2)
    df["sim_waste_rate_pct"] = np.where(
        df["sim_legacy_prep_units"] > 0,
        (df["sim_wasted_units"] / df["sim_legacy_prep_units"] * 100.0).round(2),
        0.0,
    )

    # Trailing 4-week demand volatility (Coefficient of Variation) for Inventory Planning
    roll4_std = (
        shifted_orders.groupby([df["center_id"], df["meal_id"]], sort=False)
        .rolling(window=4, min_periods=2)
        .std()
        .reset_index(level=[0, 1], drop=True)
        .fillna(0.0)
    )
    demand_cv = np.where(baseline_expectation > 0, roll4_std / baseline_expectation, 0.0)
    df["est_demand_cv"] = np.round(demand_cv, 3)

    # Composite Overproduction Risk Score (0-100): volatility + spoilage rate + historical excess ratio
    excess_ratio = np.clip(df["sim_overproduction_units"] / np.maximum(df["sim_legacy_prep_units"], 1), 0, 1)
    cv_norm = np.clip(demand_cv / 1.0, 0, 1)
    risk_score = (0.40 * df["est_spoilage_rate"] + 0.35 * excess_ratio + 0.25 * cv_norm) * 100.0
    df["sim_overproduction_risk_score"] = np.round(risk_score, 1)

    # Save master cleaned & simulated fact table
    proc_dir = cfg["resolved_paths"]["processed_dir"]
    fact_cols = [
        "id",
        "week",
        "center_id",
        "meal_id",
        "checkout_price",
        "base_price",
        "discount_amount",
        "markup_amount",
        "discount_pct",
        "is_discounted",
        "is_markup",
        "emailer_for_promotion",
        "homepage_featured",
        "promo_channel",
        "promo_intensity",
        "num_orders",
        "gross_revenue",
        "is_demand_spike",
        "est_unit_cost",
        "est_gross_margin_amount",
        "sim_legacy_prep_units",
        "sim_overproduction_units",
        "sim_wasted_units",
        "sim_carried_over_units",
        "sim_stockout_risk_units",
        "sim_waste_cost",
        "sim_stockout_lost_margin",
        "sim_waste_rate_pct",
        "est_demand_cv",
        "sim_overproduction_risk_score",
    ]
    fact_df = df[fact_cols].copy()
    fact_df.to_csv(proc_dir / "fact_demand_waste.csv", index=False)

    summary = {
        "total_orders": int(fact_df["num_orders"].sum()),
        "total_gross_revenue": round(float(fact_df["gross_revenue"].sum()), 2),
        "sim_total_prep_units": int(fact_df["sim_legacy_prep_units"].sum()),
        "sim_total_wasted_units": int(fact_df["sim_wasted_units"].sum()),
        "sim_overall_waste_rate_pct": round(
            float(fact_df["sim_wasted_units"].sum() / fact_df["sim_legacy_prep_units"].sum() * 100.0), 2
        ),
        "sim_total_waste_cost": round(float(fact_df["sim_waste_cost"].sum()), 2),
        "sim_total_stockout_units": int(fact_df["sim_stockout_risk_units"].sum()),
    }
    return fact_df, summary
