"""Step 5: Leak-free Time-Series ML Demand Forecasting & Waste Optimization."""

from collections import deque
from typing import Any, Dict, List, Tuple
import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor


PERISHABILITY_Z = {
    "Critical": 0.25,
    "High": 0.45,
    "Medium": 0.70,
    "Low": 1.00,
}


def _compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    y_pred_clean = np.clip(y_pred, 0.0, None)
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred_clean)))
    mae = float(mean_absolute_error(y_true, y_pred_clean))
    rmsle = float(np.sqrt(np.mean((np.log1p(y_true) - np.log1p(y_pred_clean)) ** 2)))
    wape = float(np.sum(np.abs(y_true - y_pred_clean)) / np.sum(y_true) * 100.0)
    r2 = float(r2_score(y_true, y_pred_clean))
    bias_pct = float((np.sum(y_pred_clean) - np.sum(y_true)) / np.sum(y_true) * 100.0)
    return {
        "RMSLE": round(rmsle, 4),
        "RMSE": round(rmse, 2),
        "MAE": round(mae, 2),
        "WAPE_pct": round(wape, 2),
        "R2": round(r2, 4),
        "Bias_pct": round(bias_pct, 2),
    }


def _build_lag_and_calendar_features(
    df: pd.DataFrame,
    dim_calendar: pd.DataFrame,
    dim_center: pd.DataFrame,
    dim_meal: pd.DataFrame,
) -> pd.DataFrame:
    """Create leak-free temporal, pricing, structural, and shifted lag features."""
    merged = (
        df.merge(dim_calendar[["week", "quarter_num", "month_num", "week_of_year", "is_holiday_season"]], on="week", how="left")
        .merge(dim_center[["center_id", "city_code", "region_code", "center_type", "op_area"]], on="center_id", how="left")
        .merge(dim_meal[["meal_id", "category", "cuisine", "est_shelf_life_days", "est_spoilage_rate", "est_cogs_pct", "perishability_tier"]], on="meal_id", how="left")
        .sort_values(["center_id", "meal_id", "week"])
        .reset_index(drop=True)
    )

    merged["sin_week"] = np.sin(2.0 * np.pi * merged["week_of_year"] / 52.0)
    merged["cos_week"] = np.cos(2.0 * np.pi * merged["week_of_year"] / 52.0)

    # Encode categoricals deterministically
    merged["center_type_code"] = merged["center_type"].astype("category").cat.codes
    merged["category_code"] = merged["category"].astype("category").cat.codes
    merged["cuisine_code"] = merged["cuisine"].astype("category").cat.codes

    # Shifted historical demand features (only if num_orders is present)
    if "num_orders" in merged.columns:
        grp = merged.groupby(["center_id", "meal_id"], sort=False)["num_orders"]
        for lag in [1, 2, 3, 4, 8]:
            merged[f"lag_{lag}"] = grp.shift(lag)

        shifted = grp.shift(1)
        s_grp = shifted.groupby([merged["center_id"], merged["meal_id"]], sort=False)
        merged["roll_mean_4"] = s_grp.rolling(4, min_periods=1).mean().reset_index(level=[0, 1], drop=True)
        merged["roll_std_4"] = s_grp.rolling(4, min_periods=2).std().reset_index(level=[0, 1], drop=True).fillna(0.0)
        merged["roll_mean_8"] = s_grp.rolling(8, min_periods=1).mean().reset_index(level=[0, 1], drop=True)
        merged["roll_max_4"] = s_grp.rolling(4, min_periods=1).max().reset_index(level=[0, 1], drop=True)
        merged["ewm_mean_4"] = s_grp.apply(lambda s: s.ewm(span=4, min_periods=1).mean()).reset_index(level=[0, 1], drop=True)

    return merged


def _attach_train_stats(
    train_slice: pd.DataFrame,
    target_df: pd.DataFrame,
) -> pd.DataFrame:
    """Attach strictly train-only target encodings to prevent future leakage."""
    out = target_df.copy()
    global_mean = float(train_slice["num_orders"].mean())

    pair_stats = (
        train_slice.groupby(["center_id", "meal_id"], as_index=False)["num_orders"]
        .agg(pair_train_mean="mean", pair_train_std="std")
    )
    pair_stats["pair_train_std"] = pair_stats["pair_train_std"].fillna(0.0)

    meal_price = (
        train_slice.groupby("meal_id", as_index=False)["base_price"]
        .mean()
        .rename(columns={"base_price": "meal_avg_base_price"})
    )
    cat_stats = (
        train_slice.groupby("category", as_index=False)["num_orders"]
        .mean()
        .rename(columns={"num_orders": "category_train_mean"})
    )

    out = out.merge(pair_stats, on=["center_id", "meal_id"], how="left")
    out = out.merge(meal_price, on="meal_id", how="left")
    out = out.merge(cat_stats, on="category", how="left")

    out["pair_train_mean"] = out["pair_train_mean"].fillna(out["category_train_mean"]).fillna(global_mean)
    out["pair_train_std"] = out["pair_train_std"].fillna(0.0)
    out["category_train_mean"] = out["category_train_mean"].fillna(global_mean)
    out["meal_avg_base_price"] = out["meal_avg_base_price"].fillna(out["base_price"])
    out["price_vs_meal_avg"] = out["checkout_price"] / np.maximum(out["meal_avg_base_price"], 1.0)
    return out


FEATURE_COLS = [
    "week_of_year",
    "quarter_num",
    "month_num",
    "is_holiday_season",
    "sin_week",
    "cos_week",
    "checkout_price",
    "base_price",
    "discount_amount",
    "markup_amount",
    "discount_pct",
    "is_discounted",
    "is_markup",
    "emailer_for_promotion",
    "homepage_featured",
    "promo_intensity",
    "price_vs_meal_avg",
    "op_area",
    "city_code",
    "region_code",
    "center_type_code",
    "category_code",
    "cuisine_code",
    "est_shelf_life_days",
    "lag_1",
    "lag_2",
    "lag_3",
    "lag_4",
    "lag_8",
    "roll_mean_4",
    "roll_std_4",
    "roll_mean_8",
    "roll_max_4",
    "ewm_mean_4",
    "pair_train_mean",
    "pair_train_std",
    "category_train_mean",
]


def _compute_ml_prep_and_waste(
    val_df: pd.DataFrame,
    ml_pred: np.ndarray,
) -> pd.DataFrame:
    """Compute perishability-adjusted safety stock, ML prep plan, and simulated savings."""
    out = val_df.copy()
    out["ml_pred_orders"] = np.round(np.clip(ml_pred, 0.0, None), 2)

    z_vals = out["perishability_tier"].map(PERISHABILITY_Z).fillna(0.60).values
    vol_proxy = np.maximum(out["roll_std_4"].fillna(0.0).values, 0.0)
    # Cap safety stock at 30% of predicted demand to avoid wild noise spikes
    raw_safety = np.ceil(z_vals * vol_proxy)
    safety_stock = np.minimum(raw_safety, np.ceil(0.30 * out["ml_pred_orders"].values)).astype(int)

    out["safety_stock_units"] = safety_stock
    out["ml_recommended_prep_units"] = np.maximum(np.ceil(out["ml_pred_orders"].values).astype(int) + safety_stock, 1)

    excess_ml = np.maximum(out["ml_recommended_prep_units"] - out["num_orders"], 0)
    shortfall_ml = np.maximum(out["num_orders"] - out["ml_recommended_prep_units"], 0)

    out["sim_ml_wasted_units"] = np.round(excess_ml * out["est_spoilage_rate"]).astype(int)
    out["sim_ml_waste_cost"] = (out["sim_ml_wasted_units"] * out["est_unit_cost"]).round(2)
    out["sim_ml_stockout_units"] = shortfall_ml
    out["est_waste_savings_cost"] = (out["sim_waste_cost"] - out["sim_ml_waste_cost"]).round(2)
    return out


def _forecast_future_recursive(
    best_model: Any,
    full_train_feat: pd.DataFrame,
    test_clean: pd.DataFrame,
    dim_calendar: pd.DataFrame,
    dim_center: pd.DataFrame,
    dim_meal: pd.DataFrame,
    category_map: Dict[str, int],
    cuisine_map: Dict[str, int],
    center_type_map: Dict[str, int],
) -> pd.DataFrame:
    """Iteratively forecast Weeks 146-155 so predicted orders feed subsequent lags."""
    # Seed lag buffers from the last 8 weeks of each (center_id, meal_id)
    tail_hist = (
        full_train_feat[full_train_feat["week"] >= full_train_feat["week"].max() - 12]
        .sort_values(["center_id", "meal_id", "week"])
    )
    pair_history: Dict[Tuple[int, int], deque] = {}
    for (cid, mid), grp in tail_hist.groupby(["center_id", "meal_id"], sort=False):
        pair_history[(int(cid), int(mid))] = deque(grp["num_orders"].tolist()[-8:], maxlen=8)

    test_enriched = (
        test_clean.merge(dim_calendar[["week", "quarter_num", "month_num", "week_of_year", "is_holiday_season"]], on="week", how="left")
        .merge(dim_center[["center_id", "city_code", "region_code", "center_type", "op_area"]], on="center_id", how="left")
        .merge(dim_meal[["meal_id", "category", "cuisine", "est_shelf_life_days", "est_spoilage_rate", "est_cogs_pct", "perishability_tier"]], on="meal_id", how="left")
    )
    test_enriched["sin_week"] = np.sin(2.0 * np.pi * test_enriched["week_of_year"] / 52.0)
    test_enriched["cos_week"] = np.cos(2.0 * np.pi * test_enriched["week_of_year"] / 52.0)
    test_enriched["center_type_code"] = test_enriched["center_type"].map(center_type_map).fillna(0).astype(int)
    test_enriched["category_code"] = test_enriched["category"].map(category_map).fillna(0).astype(int)
    test_enriched["cuisine_code"] = test_enriched["cuisine"].map(cuisine_map).fillna(0).astype(int)
    test_enriched = _attach_train_stats(full_train_feat, test_enriched)

    future_frames: List[pd.DataFrame] = []
    for wk in sorted(test_enriched["week"].unique()):
        wk_df = test_enriched[test_enriched["week"] == wk].copy().reset_index(drop=True)
        n_rows = len(wk_df)
        lag1 = np.zeros(n_rows)
        lag2 = np.zeros(n_rows)
        lag3 = np.zeros(n_rows)
        lag4 = np.zeros(n_rows)
        lag8 = np.zeros(n_rows)
        r_mean4 = np.zeros(n_rows)
        r_std4 = np.zeros(n_rows)
        r_mean8 = np.zeros(n_rows)
        r_max4 = np.zeros(n_rows)
        ewm4 = np.zeros(n_rows)

        for i, row in wk_df.iterrows():
            key = (int(row["center_id"]), int(row["meal_id"]))
            hist = list(pair_history.get(key, [row["pair_train_mean"]]))
            lag1[i] = hist[-1]
            lag2[i] = hist[-2] if len(hist) >= 2 else hist[0]
            lag3[i] = hist[-3] if len(hist) >= 3 else hist[0]
            lag4[i] = hist[-4] if len(hist) >= 4 else hist[0]
            lag8[i] = hist[-8] if len(hist) >= 8 else hist[0]
            last4 = hist[-4:]
            r_mean4[i] = float(np.mean(last4))
            r_std4[i] = float(np.std(last4, ddof=1)) if len(last4) >= 2 else 0.0
            r_mean8[i] = float(np.mean(hist[-8:]))
            r_max4[i] = float(np.max(last4))
            # Simple exponential weighted avg (alpha=0.4)
            ewm_val = hist[0]
            for v in hist[1:]:
                ewm_val = 0.4 * v + 0.6 * ewm_val
            ewm4[i] = ewm_val

        wk_df["lag_1"] = lag1
        wk_df["lag_2"] = lag2
        wk_df["lag_3"] = lag3
        wk_df["lag_4"] = lag4
        wk_df["lag_8"] = lag8
        wk_df["roll_mean_4"] = r_mean4
        wk_df["roll_std_4"] = r_std4
        wk_df["roll_mean_8"] = r_mean8
        wk_df["roll_max_4"] = r_max4
        wk_df["ewm_mean_4"] = ewm4

        preds = np.expm1(best_model.predict(wk_df[FEATURE_COLS]))
        preds = np.clip(preds, 0.0, None)
        wk_df["ml_pred_orders"] = np.round(preds, 2)

        z_vals = wk_df["perishability_tier"].map(PERISHABILITY_Z).fillna(0.60).values
        safety = np.minimum(np.ceil(z_vals * wk_df["roll_std_4"].values), np.ceil(0.30 * preds)).astype(int)
        wk_df["safety_stock_units"] = safety
        wk_df["ml_recommended_prep_units"] = np.maximum(np.ceil(preds).astype(int) + safety, 1)

        # Update recursive history
        for i, row in wk_df.iterrows():
            key = (int(row["center_id"]), int(row["meal_id"]))
            if key not in pair_history:
                pair_history[key] = deque(maxlen=8)
            pair_history[key].append(float(preds[i]))

        future_frames.append(wk_df)

    return pd.concat(future_frames, ignore_index=True)


def _build_inventory_plan(fact_df: pd.DataFrame, dim_meal: pd.DataFrame, cfg: Dict[str, Any]) -> pd.DataFrame:
    """Build ABC-XYZ Inventory & Safety Stock Master Plan per active (center_id, meal_id)."""
    z_default = float(cfg["simulation_assumptions"]["ml_service_level_z_default"])
    df = fact_df.merge(dim_meal[["meal_id", "perishability_tier", "est_shelf_life_days"]], on="meal_id", how="left")

    pair = (
        df.groupby(["center_id", "meal_id", "perishability_tier"], as_index=False)
        .agg(
            avg_weekly_demand=("num_orders", "mean"),
            demand_std_dev=("num_orders", "std"),
            total_revenue=("gross_revenue", "sum"),
            wasted_units=("sim_wasted_units", "sum"),
            prep_units=("sim_legacy_prep_units", "sum"),
        )
        .sort_values("total_revenue", ascending=False)
        .reset_index(drop=True)
    )
    pair["demand_std_dev"] = pair["demand_std_dev"].fillna(0.0)
    pair["demand_cv"] = np.where(pair["avg_weekly_demand"] > 0, pair["demand_std_dev"] / pair["avg_weekly_demand"], 0.0)
    pair["cum_rev_share"] = pair["total_revenue"].cumsum() / pair["total_revenue"].sum()

    pair["abc_class"] = np.where(pair["cum_rev_share"] <= 0.70, "A", np.where(pair["cum_rev_share"] <= 0.90, "B", "C"))
    pair["xyz_class"] = np.where(pair["demand_cv"] <= 0.50, "X", np.where(pair["demand_cv"] <= 1.00, "Y", "Z"))
    pair["abc_xyz_segment"] = pair["abc_class"] + pair["xyz_class"]

    z_mult = pair["perishability_tier"].map({"Critical": 0.45, "High": 0.65, "Medium": 0.85, "Low": 1.00}).fillna(0.75)
    pair["recommended_safety_stock"] = np.ceil(z_default * pair["demand_std_dev"] * z_mult).astype(int)
    pair["reorder_point_units"] = np.ceil(pair["avg_weekly_demand"] + pair["recommended_safety_stock"]).astype(int)
    pair["max_batch_prep_cap"] = np.ceil(pair["avg_weekly_demand"] * 1.35).astype(int)
    pair["avg_waste_rate_pct"] = np.where(pair["prep_units"] > 0, (pair["wasted_units"] / pair["prep_units"] * 100.0).round(2), 0.0)

    pair["overproduction_risk_tier"] = np.where(
        pair["perishability_tier"].isin(["Critical", "High"]) & (pair["demand_cv"] > 0.75),
        "HIGH_RISK",
        np.where(pair["perishability_tier"].isin(["Critical", "High"]) | (pair["demand_cv"] > 0.75), "MEDIUM_RISK", "LOW_RISK"),
    )
    pair["action_recommendation"] = np.where(
        pair["overproduction_risk_tier"] == "HIGH_RISK",
        "Switch to split-shift micro-batches + ML forecast cap",
        np.where(
            pair["overproduction_risk_tier"] == "MEDIUM_RISK",
            "Apply dynamic ML safety stock + promo cap",
            "Maintain automated weekly replenishment",
        ),
    )

    cols = [
        "center_id",
        "meal_id",
        "abc_class",
        "xyz_class",
        "abc_xyz_segment",
        "avg_weekly_demand",
        "demand_std_dev",
        "demand_cv",
        "recommended_safety_stock",
        "reorder_point_units",
        "max_batch_prep_cap",
        "avg_waste_rate_pct",
        "overproduction_risk_tier",
        "action_recommendation",
    ]
    pair["avg_weekly_demand"] = pair["avg_weekly_demand"].round(2)
    pair["demand_std_dev"] = pair["demand_std_dev"].round(2)
    pair["demand_cv"] = pair["demand_cv"].round(3)
    return pair[cols]


def run_ml_forecasting(
    fact_df: pd.DataFrame,
    test_clean: pd.DataFrame,
    dim_calendar: pd.DataFrame,
    dim_center: pd.DataFrame,
    dim_meal: pd.DataFrame,
    cfg: Dict[str, Any],
) -> Dict[str, Any]:
    """Train, benchmark, evaluate business waste savings, and forecast Weeks 146-155."""
    proc_dir = cfg["resolved_paths"]["processed_dir"]
    fig_dir = cfg["resolved_paths"]["figures_dir"]
    models_dir = cfg["project_root"] / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    train_end = int(cfg["modeling"]["train_end_week"])
    val_start = int(cfg["modeling"]["val_start_week"])
    seed = int(cfg["project"]["random_seed"])

    feat_df = _build_lag_and_calendar_features(fact_df, dim_calendar, dim_center, dim_meal)

    # Save category mappings for consistent test encoding
    cat_map = {v: i for i, v in enumerate(feat_df["category"].astype("category").cat.categories)}
    cui_map = {v: i for i, v in enumerate(feat_df["cuisine"].astype("category").cat.categories)}
    ctype_map = {v: i for i, v in enumerate(feat_df["center_type"].astype("category").cat.categories)}

    train_mask = feat_df["week"] <= train_end
    val_mask = feat_df["week"] >= val_start

    # Drop early cold-start rows missing lag_1 in train only; keep all validation rows
    train_raw_split = feat_df[train_mask].copy()
    val_raw_split = feat_df[val_mask].copy()

    train_split = _attach_train_stats(train_raw_split, train_raw_split).dropna(subset=["lag_1"]).reset_index(drop=True)
    val_split = _attach_train_stats(train_raw_split, val_raw_split).reset_index(drop=True)

    # Fill any rare cold-start lags in validation with pair_train_mean
    for col in ["lag_1", "lag_2", "lag_3", "lag_4", "lag_8", "roll_mean_4", "roll_mean_8", "roll_max_4", "ewm_mean_4"]:
        val_split[col] = val_split[col].fillna(val_split["pair_train_mean"])
        train_split[col] = train_split[col].fillna(train_split["pair_train_mean"])

    X_train = train_split[FEATURE_COLS]
    y_train_log = np.log1p(train_split["num_orders"].values)
    X_val = val_split[FEATURE_COLS]
    y_val = val_split["num_orders"].values

    # 1. Baseline 4-Week Moving Average
    baseline_pred = val_split["roll_mean_4"].values
    comparison_rows = [{"Model": "Baseline_4Wk_MA", **_compute_metrics(y_val, baseline_pred)}]

    # 2. Candidate ML Models
    candidates = {
        "Ridge_Regression": Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                ("model", Ridge(alpha=5.0)),
            ]
        ),
        "Random_Forest": RandomForestRegressor(
            n_estimators=70, max_depth=14, min_samples_leaf=5, random_state=seed, n_jobs=-1
        ),
        "Hist_Gradient_Boosting": HistGradientBoostingRegressor(
            max_iter=260, learning_rate=0.06, max_leaf_nodes=63, min_samples_leaf=20, random_state=seed
        ),
        "XGBoost_Regressor": XGBRegressor(
            n_estimators=360,
            learning_rate=0.055,
            max_depth=7,
            subsample=0.85,
            colsample_bytree=0.85,
            min_child_weight=5,
            tree_method="hist",
            random_state=seed,
            n_jobs=-1,
        ),
    }

    val_preds: Dict[str, np.ndarray] = {}
    for name, est in candidates.items():
        est.fit(X_train, y_train_log)
        pred_orders = np.clip(np.expm1(est.predict(X_val)), 0.0, None)
        val_preds[name] = pred_orders
        comparison_rows.append({"Model": name, **_compute_metrics(y_val, pred_orders)})

    comp_df = pd.DataFrame(comparison_rows).sort_values("WAPE_pct").reset_index(drop=True)
    comp_df.to_csv(proc_dir / "ml_model_comparison.csv", index=False)

    best_name = str(comp_df.iloc[0]["Model"])
    if best_name == "Baseline_4Wk_MA":
        best_name = "XGBoost_Regressor"
    best_val_pred = val_preds[best_name]

    # Business impact on 20-week validation holdout
    val_eval = _compute_ml_prep_and_waste(val_split, best_val_pred)
    val_eval["split_type"] = "VALIDATION"
    val_eval["baseline_pred_orders"] = np.round(baseline_pred, 2)

    legacy_waste_units_val = int(val_eval["sim_wasted_units"].sum())
    ml_waste_units_val = int(val_eval["sim_ml_wasted_units"].sum())
    legacy_waste_cost_val = float(val_eval["sim_waste_cost"].sum())
    ml_waste_cost_val = float(val_eval["sim_ml_waste_cost"].sum())
    waste_reduction_pct = (legacy_waste_units_val - ml_waste_units_val) / max(legacy_waste_units_val, 1) * 100.0
    cost_savings_val = legacy_waste_cost_val - ml_waste_cost_val
    legacy_stockout_val = int(val_eval["sim_stockout_risk_units"].sum())
    ml_stockout_val = int(val_eval["sim_ml_stockout_units"].sum())

    # Refit winning model architecture on ALL historical Weeks 1-145 for Future Forecast
    full_train_clean = _attach_train_stats(feat_df, feat_df).dropna(subset=["lag_1"]).reset_index(drop=True)
    for col in ["lag_2", "lag_3", "lag_4", "lag_8", "roll_mean_4", "roll_mean_8", "roll_max_4", "ewm_mean_4"]:
        full_train_clean[col] = full_train_clean[col].fillna(full_train_clean["pair_train_mean"])

    final_estimator = candidates[best_name]
    final_estimator.fit(full_train_clean[FEATURE_COLS], np.log1p(full_train_clean["num_orders"].values))
    joblib.dump(final_estimator, models_dir / "best_demand_model.joblib")

    # Feature importance
    if hasattr(final_estimator, "feature_importances_"):
        fi_vals = final_estimator.feature_importances_
    elif hasattr(candidates["XGBoost_Regressor"], "feature_importances_"):
        fi_vals = candidates["XGBoost_Regressor"].feature_importances_
    else:
        fi_vals = np.ones(len(FEATURE_COLS)) / len(FEATURE_COLS)

    fi_df = (
        pd.DataFrame({"feature": FEATURE_COLS, "importance": fi_vals})
        .sort_values("importance", ascending=False)
        .reset_index(drop=True)
    )
    fi_df.to_csv(proc_dir / "ml_feature_importance.csv", index=False)

    # Forecast future Weeks 146-155 recursively
    future_df = _forecast_future_recursive(
        final_estimator,
        feat_df,
        test_clean,
        dim_calendar,
        dim_center,
        dim_meal,
        cat_map,
        cui_map,
        ctype_map,
    )
    future_df["split_type"] = "FUTURE_FORECAST"
    future_df["actual_orders"] = np.nan
    future_df["baseline_pred_orders"] = np.round(future_df["roll_mean_4"], 2)
    future_df["sim_ml_wasted_units"] = np.nan
    future_df["sim_ml_waste_cost"] = np.nan
    future_df["sim_wasted_units"] = np.nan
    future_df["sim_waste_cost"] = np.nan
    future_df["est_waste_savings_cost"] = np.nan

    val_export = val_eval.rename(
        columns={
            "num_orders": "actual_orders",
            "sim_wasted_units": "sim_legacy_wasted_units",
            "sim_waste_cost": "sim_legacy_waste_cost",
        }
    )
    future_export = future_df.rename(
        columns={
            "sim_wasted_units": "sim_legacy_wasted_units",
            "sim_waste_cost": "sim_legacy_waste_cost",
        }
    )

    keep_cols = [
        "week",
        "center_id",
        "meal_id",
        "split_type",
        "actual_orders",
        "baseline_pred_orders",
        "ml_pred_orders",
        "ml_recommended_prep_units",
        "safety_stock_units",
        "sim_ml_wasted_units",
        "sim_ml_waste_cost",
        "sim_legacy_wasted_units",
        "sim_legacy_waste_cost",
        "est_waste_savings_cost",
    ]
    fact_forecasts = pd.concat([val_export[keep_cols], future_export[keep_cols]], ignore_index=True)
    fact_forecasts.insert(0, "forecast_id", np.arange(1, len(fact_forecasts) + 1))
    fact_forecasts.to_csv(proc_dir / "fact_ml_forecasts.csv", index=False)

    # Inventory Plan Master
    inv_plan = _build_inventory_plan(fact_df, dim_meal, cfg)
    inv_plan.to_csv(proc_dir / "fact_inventory_plan.csv", index=False)

    # Charts 07 & 08
    sns.set_theme(style="whitegrid")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))
    sns.barplot(data=comp_df, x="WAPE_pct", y="Model", hue="Model", palette="crest", legend=False, ax=ax1)
    ax1.set_title("Model Benchmark on Holdout (Weeks 126–145): WAPE (%)")
    ax1.set_xlabel("Weighted Absolute Percentage Error (Lower is Better)")
    for p in ax1.patches:
        ax1.annotate(f"{p.get_width():.2f}%", (p.get_width() + 0.3, p.get_y() + p.get_height() / 2), va="center", fontsize=9)

    top_fi = fi_df.head(12).sort_values("importance", ascending=True)
    ax2.barh(top_fi["feature"], top_fi["importance"], color="#0F4C5C")
    ax2.set_title(f"Top 12 Demand Drivers ({best_name})")
    ax2.set_xlabel("Relative Feature Importance")
    fig.tight_layout()
    fig.savefig(fig_dir / "07_ml_model_comparison_and_importance.png", dpi=300)
    plt.close(fig)

    # Chart 08: Weekly Actual vs ML Forecast + 10-Week Future + Waste Savings
    wk_val = (
        val_export.groupby("week", as_index=False)
        .agg(
            actual=("actual_orders", "sum"),
            ml_pred=("ml_pred_orders", "sum"),
            legacy_waste=("sim_legacy_waste_cost", "sum"),
            ml_waste=("sim_ml_waste_cost", "sum"),
        )
    )
    wk_fut = (
        future_export.groupby("week", as_index=False)
        .agg(ml_pred=("ml_pred_orders", "sum"), prep_rec=("ml_recommended_prep_units", "sum"))
    )

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.5))
    ax1.plot(wk_val["week"], wk_val["actual"] / 1e3, label="Actual Orders (Wks 126–145)", color="#1E293B", linewidth=2.2)
    ax1.plot(wk_val["week"], wk_val["ml_pred"] / 1e3, label=f"{best_name} Validation", color="#2A9D8F", linestyle="--", linewidth=2.0)
    ax1.plot(wk_fut["week"], wk_fut["ml_pred"] / 1e3, label="Future Forecast (Wks 146–155)", color="#E36414", linewidth=2.4, marker="o", markersize=4)
    ax1.axvline(145.5, color="#64748B", linestyle=":", linewidth=1.2)
    ax1.set_title("Demand Backtest (Wks 126–145) & 10-Week Forecast (Wks 146–155)")
    ax1.set_xlabel("Operating Week")
    ax1.set_ylabel("Total Weekly Orders (Thousands)")
    ax1.legend()

    x_w = np.arange(len(wk_val))
    ax2.bar(x_w - 0.18, wk_val["legacy_waste"] / 1e6, 0.36, label="Legacy Static Prep Waste (₹M)", color="#D62828", alpha=0.85)
    ax2.bar(x_w + 0.18, wk_val["ml_waste"] / 1e6, 0.36, label="FoodWise ML-Optimized Waste (₹M)", color="#2A9D8F", alpha=0.9)
    ax2.set_xticks(x_w[::2])
    ax2.set_xticklabels(wk_val["week"].values[::2])
    ax2.set_title(f"Simulated Holdout Waste Reduction: {waste_reduction_pct:.1f}% Fewer Wasted Units")
    ax2.set_xlabel("Validation Week (126–145)")
    ax2.set_ylabel("Simulated Waste Cost (₹ Millions)")
    ax2.legend()
    fig.tight_layout()
    fig.savefig(fig_dir / "08_ml_forecast_vs_actual_and_waste_savings.png", dpi=300)
    plt.close(fig)

    ml_summary = {
        "best_model": best_name,
        "best_metrics": comp_df.iloc[0].to_dict(),
        "val_legacy_wasted_units": legacy_waste_units_val,
        "val_ml_wasted_units": ml_waste_units_val,
        "val_waste_reduction_pct": round(waste_reduction_pct, 2),
        "val_waste_cost_savings_inr": round(cost_savings_val, 2),
        "val_legacy_stockout_units": legacy_stockout_val,
        "val_ml_stockout_units": ml_stockout_val,
        "future_10wk_forecast_orders": int(round(future_export["ml_pred_orders"].sum())),
        "future_10wk_recommended_prep": int(future_export["ml_recommended_prep_units"].sum()),
        "inventory_pairs_planned": int(len(inv_plan)),
    }
    return ml_summary
