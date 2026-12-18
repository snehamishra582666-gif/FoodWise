# FoodWise – Smart Food Waste & Demand Intelligence System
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
| Total Fulfilled Orders | **119,557,485** | Observed |
| Total Gross Revenue | **₹31,922,771,040.11** (`₹31.92B`) | Observed |
| Sim. Legacy Prep Units | **140,184,675** | Simulated Baseline |
| Sim. Wasted Units | **23,748,111** (16.94% waste rate) | Simulated Baseline |
| Sim. Total Waste Cost | **₹2,722,754,998.04** (`₹2.72B`) | Simulated Baseline |
| Sim. Stockout Risk Units | **18,531,780** | Simulated Baseline |

### Key Analytical Insights
1. **Pareto Waste Concentration:** The top 5 categories (**Sandwich, Rice Bowl, Pizza, Seafood, Salad**) account for **83.96%** of total simulated waste cost (`₹2.29B`). **Seafood** shows the highest category waste rate (**42.50%**) due to 1-day shelf life combined with volatile demand, while **Sandwich** carries the largest absolute simulated waste cost (**₹598.44M**).
2. **The Promotion Paradox:** Compared to unpromoted weeks (**211.4 avg orders/wk**, **19.25% waste rate**), joint **Emailer + Homepage** promotions boost mean weekly demand **3.86×** to **816.2 orders/wk**. Because legacy kitchen heuristics only add +22% for promos, stockout risk surges to **48.39%** during dual-channel campaigns.
3. **Kitchen Hotspot Concentration:** **Kitchen-43 (`TYPE_A`, Region 56)** appears **4 times in the Top 5** highest-waste kitchen-meal pairs (`Sandwich #1971` at `₹10.31M`, `Rice Bowl #2290` at `₹8.37M`, `Sandwich #1754` at `₹7.55M`, `Rice Bowl #1727` at `₹6.92M`), making it the #1 pilot site for split-shift micro-batching.

---

## 4. Machine Learning Forecasting Benchmark (Chronological Holdout: Weeks 126–145)

| Model | RMSLE | RMSE | MAE | WAPE (%) | R² | Bias (%) |
|---|---|---|---|---|---|---|
| **Random_Forest** | 0.4867 | 158.36 | 69.36 | 28.27% | 0.8028 | -9.71% |
| **XGBoost_Regressor** | 0.4799 | 161.87 | 69.57 | 28.36% | 0.794 | -10.95% |
| **Hist_Gradient_Boosting** | 0.4816 | 166.89 | 70.7 | 28.82% | 0.781 | -10.95% |
| **Baseline_4Wk_MA** | 0.6491 | 263.13 | 101.26 | 41.28% | 0.4557 | 1.4% |
| **Ridge_Regression** | 0.6602 | 1010.61 | 154.82 | 63.11% | -7.03 | 9.1% |

- **Top Predictive Features:** `ewm_mean_4, pair_train_mean, emailer_for_promotion, price_vs_meal_avg, checkout_price`
- **Business ROI on 20-Week Holdout (Weeks 126–145):**
  - **Simulated Waste Reduction:** Reduced wasted units from **3,161,420** to **1,527,908** (**-51.67%**).
  - **Simulated Cost Savings:** **₹201,748,586.97** (`₹201.75M` in 20 weeks alone).
  - **Stockout Reduction:** Simultaneously reduced stockout risk units from **2,239,664** to **1,922,048**.
- **Future 10-Week Outlook (Weeks 146–155):** Predicted **7,377,073** orders across 32,573 kitchen-meal-weeks, with **8,153,609** total recommended prep units including perishability-weighted safety stock.

---

## 5. Strategic Recommendations
1. **Replace Static Buffers with Dynamic ML Newsvendor Prep:** Adopt `ml_recommended_prep_units` using perishability-tiered service levels (`z=0.25` Critical, `z=0.45` High, `z=0.70` Medium, `z=1.00` Low).
2. **Pilot Split-Shift Micro-Batching at Kitchen-43 & Top-15 Pairs:** Prepare 60% of predicted daily volume pre-lunch and 40% mid-afternoon for 1-day shelf-life items (`Sandwich`, `Salad`, `Seafood`).
3. **Sync Marketing Promo Calendars with Kitchen Prep:** Trigger ML promo-adjusted prep orders 72 hours prior to `Emailer + Homepage` campaigns to capture the 3.86× demand surge without stockouts.
4. **Operationalize ABC-XYZ Replenishment Caps:** Govern all **3,597** active kitchen-meal pairs via `fact_inventory_plan.csv`, enforcing `max_batch_prep_cap` on `HIGH_RISK` segments.
