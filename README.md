# FoodWise – Smart Food Waste & Demand Intelligence System

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Oracle SQL](https://img.shields.io/badge/SQL-Oracle%20%26%20SQLite-F80000?logo=oracle&logoColor=white)](sql/oracle_analytics.sql)
[![Power BI](https://img.shields.io/badge/BI-Power%20BI%20%26%20Web%20Dashboard-F2C811?logo=powerbi&logoColor=black)](powerbi/PowerBI_Dashboard_Build_Guide.md)
[![Scikit-Learn & XGBoost](https://img.shields.io/badge/ML-Random%20Forest%20%26%20XGBoost-2A9D8F)](src/ml_forecasting.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

An end-to-end **Data Analyst & Applied Machine Learning portfolio system** solving multi-kitchen restaurant demand forecasting, promotional stockout risk, perishable food wastage, and ABC-XYZ inventory replenishment across **77 kitchens**, **51 menu items**, and **155 operating weeks** (**456,548** historical records + **32,573** future forecast records).

---

## Data Transparency Statement (Real vs. Simulated)

| Layer | Provenance | Details |
|---|---|---|
| **Demand, Pricing & Metadata** | **100% Real Observed Data** | Sourced from the public *Food Demand Forecasting* relational dataset (`train.csv`, `test.csv`, `meal_info.csv`, `fulfilment_center_info.csv`). Captures fulfilled orders, base/checkout prices, promotions, kitchen footprints, and categories. |
| **Food Waste, Prep & Inventory** | **Clearly Tagged `[SIMULATED / ESTIMATED]`** | Because the source dataset lacks kitchen prep logs and physical spoilage counts, `src/waste_inventory_sim.py` models legacy static kitchen prep, category shelf-life spoilage, COGS (`est_*`), and waste costs (`sim_*`) calibrated to hospitality benchmarks (`config/config.yaml`). |

---

## Key Verified Business & ML Results

- **Observed Scale (Weeks 1–145):** **119,557,485** fulfilled orders generating **₹31.92 Billion** (`₹31,922,771,040`) in gross revenue across 77 fulfillment kitchens.
- **Simulated Legacy Waste Exposure:** Under static rolling-average + 12% buffer prep rules, kitchens waste **23,748,111 units** (**16.94% waste rate**, **₹2.72 Billion** estimated COGS loss).
- **Pareto Waste Concentration:** Top 5 categories (**Sandwich, Rice Bowl, Pizza, Seafood, Salad**) generate **83.96%** of total simulated waste cost. **Seafood** suffers the highest waste rate (**42.50%**), while **Sandwich** incurs the largest total waste cost (**₹598.44M**).
- **The Promotion Paradox:** Joint **Emailer + Homepage** promotions lift mean weekly demand **3.86×** (`816.2` vs `211.4` orders/wk), exposing static +22% heuristic promo buffers to **48.39%** stockout risk.
- **Chronological ML Benchmark (Holdout Weeks 126–145):**
  - **Random Forest** achieved **28.27% WAPE**, **RMSE 158.36**, **MAE 69.36**, **R² 0.8028** (a **31.5% relative error reduction** vs the 4-Week Moving Average baseline at **41.28% WAPE**), alongside **XGBoost (0.4799 RMSLE, 28.36% WAPE)**.
- **Simulated ML Business Impact (20-Week Holdout):** Replacing static buffers with perishability-weighted ML prep (`z = 0.25` for 1-day Critical items up to `z = 1.00` for shelf-stable Beverages) cut simulated wasted units by **51.67%** (**₹201.75M saved** over 20 weeks) while simultaneously lowering stockout risk units by **14.2%**.
- **Future 10-Week Forecast (Weeks 146–155):** Recursive forecasting predicts **7,377,073** orders and prescribes **8,153,609** prep units across **3,597** active kitchen-meal pairs.

---

## System Architecture

```mermaid
flowchart LR
    A["Raw CSVs<br/>(train, test, meal_info, center_info)"] --> B["1. Data Cleaning & Star Schema<br/>(src/data_cleaning.py)"]
    B --> C["2. Waste & Inventory Simulation<br/>(src/waste_inventory_sim.py)"]
    C --> D["3. EDA & 300-DPI Visuals<br/>(src/eda_analysis.py)"]
    C --> E["4. Chronological ML Pipeline<br/>(RF, XGBoost, HistGB, Ridge)"]
    E --> F["5. SQLite DB & Oracle SQL<br/>(sql/oracle_*.sql & foodwise.db)"]
    F --> G["6. Excel Operational Workbook<br/>(FoodWise_Analytics_Workbook.xlsx)"]
    F --> H["7. Power BI Assets & Web Twin<br/>(powerbi/ & dashboard/index.html)"]
    F --> I["8. Executive Reports<br/>(PDF & Markdown)"]
```

---

## Project Structure

```text
FoodWise/
├── config/config.yaml                     # Paths, ML split weeks & category shelf-life/COGS profiles
├── data/
│   ├── raw/                               # Original real-world CSV datasets
│   ├── processed/                         # Star schema CSVs, SQLite DB (foodwise.db), SQL query outputs
│   └── exports/                           # Formatted Excel workbook (FoodWise_Analytics_Workbook.xlsx)
├── sql/
│   ├── oracle_schema.sql                  # Production Oracle DDL (PK/FK/Check constraints, indexes)
│   ├── oracle_analytics.sql               # CTEs, Window Functions, ROLLUP, ABC-XYZ Pareto queries
│   ├── oracle_views_procedures.sql        # Oracle Executive Views & PL/SQL MERGE Inventory Procedure
│   └── sqlite_analytics.sql               # Executable SQLite mirror verified against foodwise.db
├── src/
│   ├── config_loader.py                   # YAML config & path resolver
│   ├── data_cleaning.py                   # Validation, markup/discount separation, dimensions
│   ├── waste_inventory_sim.py             # Transparent [SIMULATED] kitchen prep & spoilage model
│   ├── eda_analysis.py                    # Statistical EDA & 6 Matplotlib/Seaborn figures
│   ├── ml_forecasting.py                  # Leak-free lag features, 5-model benchmark, 10-wk forecast
│   ├── sql_pipeline.py                    # Builds SQLite DB & exports 7 analytical query CSVs
│   ├── excel_exporter.py                  # Multi-tab Excel workbook with SUM formulas & styling
│   ├── dashboard_generator.py             # Self-contained 4-tab interactive HTML dashboard
│   └── report_generator.py                # Automated Markdown & ReportLab PDF executive reports
├── notebooks/
│   ├── 01_EDA_and_Data_Quality.ipynb      # Data audit, pricing analysis & EDA notebook
│   └── 02_Demand_Forecasting_and_Waste_Optimization.ipynb
├── powerbi/
│   ├── FoodWise_Theme.json                # Corporate Power BI JSON theme
│   ├── FoodWise_DAX_Measures.dax          # 25+ DAX measures (Demand, Waste, ML ROI, ABC-XYZ)
│   ├── FoodWise_PowerQuery.m              # Power Query M star-schema ingestion scripts
│   └── PowerBI_Dashboard_Build_Guide.md   # 4-page Power BI Desktop visual specification
├── dashboard/index.html                   # Live interactive web dashboard (open directly in browser)
├── reports/
│   ├── figures/                           # 8 high-resolution 300-DPI PNG charts
│   ├── FoodWise_Project_Report.md         # Complete technical & business report
│   └── FoodWise_Executive_Report.pdf      # Presentation-ready PDF report with embedded charts
├── tests/test_pipeline.py                 # Automated unittest verification suite
├── main.py                                # Single-command end-to-end orchestrator
└── requirements.txt
```

---

## Quickstart & Execution Instructions

### 1. Environment Setup
```bash
git clone <your-repo-url>
cd FoodWise
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Run Complete End-to-End Pipeline
```bash
python main.py
```
This single command executes data cleaning, waste simulation, EDA chart generation, ML model training & 10-week recursive forecasting, SQLite database creation & analytical queries, Excel workbook generation, interactive HTML dashboard creation, and PDF/Markdown reporting.

### 3. Run Automated Validation Tests
```bash
python -m unittest discover -s tests -v
```

### 4. Explore Deliverables
- **Interactive Web Dashboard:** Open [`dashboard/index.html`](dashboard/index.html) directly in Chrome/Edge (no server required).
- **Excel Operational Workbook:** Open [`data/exports/FoodWise_Analytics_Workbook.xlsx`](data/exports/FoodWise_Analytics_Workbook.xlsx).
- **Executive PDF Report:** Open [`reports/FoodWise_Executive_Report.pdf`](reports/FoodWise_Executive_Report.pdf).
- **Power BI Desktop:** Follow [`powerbi/PowerBI_Dashboard_Build_Guide.md`](powerbi/PowerBI_Dashboard_Build_Guide.md) using `data/processed/*.csv`, `powerbi/FoodWise_Theme.json`, and `powerbi/FoodWise_DAX_Measures.dax`.
- **Oracle SQL Deployment:** Execute `sql/oracle_schema.sql`, `sql/oracle_views_procedures.sql`, and `sql/oracle_analytics.sql` on Oracle 10g/11g/12c/19c+.
