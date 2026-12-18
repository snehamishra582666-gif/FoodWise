"""Step 1: Data ingestion, validation, cleaning, and star-schema dimension building."""

from typing import Any, Dict, Tuple
import numpy as np
import pandas as pd


REQUIRED_SCHEMAS = {
    "train.csv": [
        "id",
        "week",
        "center_id",
        "meal_id",
        "checkout_price",
        "base_price",
        "emailer_for_promotion",
        "homepage_featured",
        "num_orders",
    ],
    "test.csv": [
        "id",
        "week",
        "center_id",
        "meal_id",
        "checkout_price",
        "base_price",
        "emailer_for_promotion",
        "homepage_featured",
    ],
    "meal_info.csv": ["meal_id", "category", "cuisine"],
    "fulfilment_center_info.csv": [
        "center_id",
        "city_code",
        "region_code",
        "center_type",
        "op_area",
    ],
}


def _validate_dataframe(df: pd.DataFrame, filename: str) -> None:
    """Verify required columns and basic integrity constraints."""
    expected_cols = REQUIRED_SCHEMAS[filename]
    missing = [col for col in expected_cols if col not in df.columns]
    if missing:
        raise ValueError(f"{filename} is missing required columns: {missing}")
    if df.empty:
        raise ValueError(f"{filename} is empty.")
    null_counts = df[expected_cols].isnull().sum()
    if null_counts.any():
        bad = null_counts[null_counts > 0].to_dict()
        raise ValueError(f"{filename} contains unexpected nulls: {bad}")


def build_calendar_dimension(max_week: int, anchor_start_date: str) -> pd.DataFrame:
    """Map relative week numbers (1..N) to a derived Monday-anchored calendar table."""
    anchor = pd.Timestamp(anchor_start_date)
    weeks = np.arange(1, max_week + 1)
    dates = [anchor + pd.Timedelta(weeks=int(w - 1)) for w in weeks]
    cal = pd.DataFrame({"week": weeks, "week_start_date": dates})
    cal["year_num"] = cal["week_start_date"].dt.year
    cal["quarter_num"] = cal["week_start_date"].dt.quarter
    cal["year_quarter"] = cal["year_num"].astype(str) + "-Q" + cal["quarter_num"].astype(str)
    cal["month_num"] = cal["week_start_date"].dt.month
    cal["month_name"] = cal["week_start_date"].dt.strftime("%b")
    cal["week_of_year"] = ((cal["week"] - 1) % 52) + 1
    cal["is_holiday_season"] = cal["month_num"].isin([11, 12]).astype(int)
    cal["week_start_date"] = cal["week_start_date"].dt.strftime("%Y-%m-%d")
    return cal


def build_center_dimension(centers_df: pd.DataFrame) -> pd.DataFrame:
    """Enrich fulfillment center/kitchen metadata with size and operational tiers."""
    dim = centers_df.drop_duplicates(subset=["center_id"]).copy()
    dim["center_type"] = dim["center_type"].astype(str).str.strip()
    dim["center_label"] = "Kitchen-" + dim["center_id"].astype(str)
    dim["kitchen_size_tier"] = pd.cut(
        dim["op_area"],
        bins=[0, 3.5, 5.0, 10.0],
        labels=["Compact (<3.5 km2)", "Standard (3.5-5.0 km2)", "Hub (>5.0 km2)"],
    ).astype(str)
    return dim.sort_values("center_id").reset_index(drop=True)


def build_meal_dimension(meals_df: pd.DataFrame, cfg: Dict[str, Any]) -> pd.DataFrame:
    """Enrich meal catalog with domain-calibrated shelf life and COGS assumptions."""
    dim = meals_df.drop_duplicates(subset=["meal_id"]).copy()
    dim["category"] = dim["category"].astype(str).str.strip()
    dim["cuisine"] = dim["cuisine"].astype(str).str.strip()
    dim["meal_label"] = dim["category"] + " (" + dim["cuisine"] + ") #" + dim["meal_id"].astype(str)

    profiles = cfg["category_profiles"]
    missing_cats = set(dim["category"].unique()) - set(profiles.keys())
    if missing_cats:
        raise KeyError(f"Missing category_profiles in config for: {missing_cats}")

    dim["est_shelf_life_days"] = dim["category"].map(lambda c: profiles[c]["shelf_life_days"])
    dim["est_spoilage_rate"] = dim["category"].map(lambda c: profiles[c]["spoilage_rate_of_excess"])
    dim["est_cogs_pct"] = dim["category"].map(lambda c: profiles[c]["cogs_pct"])
    dim["perishability_tier"] = dim["category"].map(lambda c: profiles[c]["perishability_tier"])
    return dim.sort_values("meal_id").reset_index(drop=True)


def _engineer_pricing_and_promo(df: pd.DataFrame, is_train: bool = True) -> pd.DataFrame:
    """Derive standardized pricing, discount, markup, and promotion features."""
    out = df.copy()
    if (out["checkout_price"] <= 0).any() or (out["base_price"] <= 0).any():
        raise ValueError("Non-positive pricing values detected during cleaning.")

    out["price_diff"] = (out["base_price"] - out["checkout_price"]).round(2)
    out["discount_amount"] = np.maximum(out["price_diff"], 0.0).round(2)
    out["markup_amount"] = np.maximum(-out["price_diff"], 0.0).round(2)
    out["discount_pct"] = np.where(
        out["base_price"] > 0,
        (out["price_diff"] / out["base_price"]).round(4),
        0.0,
    )
    out["is_discounted"] = (out["checkout_price"] < out["base_price"]).astype(int)
    out["is_markup"] = (out["checkout_price"] > out["base_price"]).astype(int)

    conditions = [
        (out["emailer_for_promotion"] == 1) & (out["homepage_featured"] == 1),
        (out["emailer_for_promotion"] == 1) & (out["homepage_featured"] == 0),
        (out["emailer_for_promotion"] == 0) & (out["homepage_featured"] == 1),
    ]
    choices = ["Emailer + Homepage", "Emailer Only", "Homepage Only"]
    out["promo_channel"] = np.select(conditions, choices, default="No Promo")
    out["promo_intensity"] = out["emailer_for_promotion"] + out["homepage_featured"]

    if is_train:
        if (out["num_orders"] < 0).any():
            raise ValueError("Negative num_orders detected in training data.")
        out["gross_revenue"] = (out["checkout_price"] * out["num_orders"]).round(2)
        out["base_revenue_potential"] = (out["base_price"] * out["num_orders"]).round(2)
        # Flag extreme statistical spikes (>99.5th percentile) without deleting real demand
        p995 = float(out["num_orders"].quantile(0.995))
        out["is_demand_spike"] = (out["num_orders"] >= p995).astype(int)

    return out


def run_data_cleaning(cfg: Dict[str, Any]) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """Execute full cleaning, validation, and dimension generation pipeline."""
    raw_dir = cfg["resolved_paths"]["raw_dir"]
    proc_dir = cfg["resolved_paths"]["processed_dir"]

    train_raw = pd.read_csv(raw_dir / "train.csv")
    test_raw = pd.read_csv(raw_dir / "test.csv")
    meals_raw = pd.read_csv(raw_dir / "meal_info.csv")
    centers_raw = pd.read_csv(raw_dir / "fulfilment_center_info.csv")

    for df, fname in [
        (train_raw, "train.csv"),
        (test_raw, "test.csv"),
        (meals_raw, "meal_info.csv"),
        (centers_raw, "fulfilment_center_info.csv"),
    ]:
        _validate_dataframe(df, fname)

    # Deduplicate safety check
    dup_train = int(train_raw.duplicated(subset=["week", "center_id", "meal_id"]).sum())
    if dup_train > 0:
        train_raw = train_raw.drop_duplicates(subset=["week", "center_id", "meal_id"], keep="first")

    # Referential integrity validation
    if not set(train_raw["meal_id"]).issubset(set(meals_raw["meal_id"])):
        raise ValueError("Referential integrity violation: unknown meal_id in train.csv")
    if not set(train_raw["center_id"]).issubset(set(centers_raw["center_id"])):
        raise ValueError("Referential integrity violation: unknown center_id in train.csv")

    max_week = int(max(train_raw["week"].max(), test_raw["week"].max()))
    dim_calendar = build_calendar_dimension(max_week, cfg["project"]["anchor_start_date"])
    dim_center = build_center_dimension(centers_raw)
    dim_meal = build_meal_dimension(meals_raw, cfg)

    train_clean = _engineer_pricing_and_promo(train_raw, is_train=True)
    test_clean = _engineer_pricing_and_promo(test_raw, is_train=False)

    # Sort chronologically by center, meal, week for clean lag construction later
    train_clean = train_clean.sort_values(["center_id", "meal_id", "week"]).reset_index(drop=True)
    test_clean = test_clean.sort_values(["center_id", "meal_id", "week"]).reset_index(drop=True)

    # Save dimensions
    dim_calendar.to_csv(proc_dir / "dim_calendar.csv", index=False)
    dim_center.to_csv(proc_dir / "dim_center.csv", index=False)
    dim_meal.to_csv(proc_dir / "dim_meal.csv", index=False)
    test_clean.to_csv(proc_dir / "test_cleaned.csv", index=False)

    audit = {
        "train_rows": int(len(train_clean)),
        "test_rows": int(len(test_clean)),
        "duplicate_keys_removed": dup_train,
        "train_weeks": f"{int(train_clean['week'].min())}-{int(train_clean['week'].max())}",
        "test_weeks": f"{int(test_clean['week'].min())}-{int(test_clean['week'].max())}",
        "unique_centers": int(dim_center["center_id"].nunique()),
        "unique_meals": int(dim_meal["meal_id"].nunique()),
        "markup_rows_pct": round(float(train_clean["is_markup"].mean() * 100), 2),
        "discounted_rows_pct": round(float(train_clean["is_discounted"].mean() * 100), 2),
        "spike_rows_count": int(train_clean["is_demand_spike"].sum()),
    }
    return train_clean, test_clean, dim_calendar, dim_center, dim_meal, audit
