# FoodWise – Power BI Desktop Dashboard Build Guide

This guide documents how to assemble the 4-page **FoodWise – Smart Food Waste & Demand Intelligence** Power BI report directly from the generated Star Schema CSVs in `data/processed/`.

> **Note:** An interactive HTML twin of this exact 4-page dashboard is pre-built at [`dashboard/index.html`](../dashboard/index.html) so stakeholders can explore all KPIs and charts immediately in any browser.

---

## 1. Data Model (Star Schema Relationships)

Import the 6 tables using `powerbi/FoodWise_PowerQuery.m`:
- **Dimensions**: `dim_calendar`, `dim_center`, `dim_meal`
- **Facts**: `fact_demand_waste`, `fact_ml_forecasts`, `fact_inventory_plan`

Create **Single-Direction (1-to-Many)** relationships:
| Dimension | Key | Fact Table | Foreign Key | Cardinality |
|---|---|---|---|---|
| `dim_calendar` | `week` | `fact_demand_waste` | `week` | `1 : *` |
| `dim_calendar` | `week` | `fact_ml_forecasts` | `week` | `1 : *` |
| `dim_center` | `center_id` | `fact_demand_waste` | `center_id` | `1 : *` |
| `dim_center` | `center_id` | `fact_ml_forecasts` | `center_id` | `1 : *` |
| `dim_center` | `center_id` | `fact_inventory_plan` | `center_id` | `1 : *` |
| `dim_meal` | `meal_id` | `fact_demand_waste` | `meal_id` | `1 : *` |
| `dim_meal` | `meal_id` | `fact_ml_forecasts` | `meal_id` | `1 : *` |
| `dim_meal` | `meal_id` | `fact_inventory_plan` | `meal_id` | `1 : *` |

Apply `powerbi/FoodWise_Theme.json` via **View → Themes → Browse for themes**, then paste measures from `powerbi/FoodWise_DAX_Measures.dax` into a dedicated `_Measures` table.

---

## 2. Dashboard Page Architecture (4 Interactive Pages)

### Page 1: Executive Demand & Waste Overview
- **Top Slicer Bar**: `Year-Quarter`, `Region Code`, `Center Type`, `Category`, `Promo Channel`.
- **KPI Cards (Top Row)**: `Total Orders`, `Total Gross Revenue (INR)`, `Sim. Waste Rate %`, `Sim. Waste Cost (INR)`, `Sim. Waste Reduction % (ML vs Legacy)`.
- **Visual 1 (Line & Clustered Column)**: `Week` on X-axis; `Total Orders` + `Orders 4-Week Rolling Avg` on Y-axis; `Sim. Waste Cost (INR)` on secondary axis.
- **Visual 2 (Clustered Bar)**: `Category` vs `Sim. Waste Cost (INR)` colored by `Perishability Tier`.
- **Visual 3 (Donut Chart)**: `Total Gross Revenue (INR)` by `Cuisine`.

### Page 2: Food Waste & Overproduction Deep Dive
- **KPI Cards**: `Sim. Wasted Units`, `Sim. Overproduction Units`, `Avg Overproduction Risk Score`, `High Risk Kitchen-Meal Records`.
- **Visual 1 (Matrix Table with Conditional Data Bars)**: `Center Label` × `Category` showing `Sim. Waste Rate %` and `Sim. Waste Cost (INR)`.
- **Visual 2 (Scatter Plot)**: `Est. Demand CV` (X) vs `Total Gross Revenue (INR)` (Y), Bubble Size = `Sim. Waste Cost (INR)`, Legend = `Perishability Tier`.
- **Visual 3 (Top-N Table)**: Top 15 High-Waste Kitchen-Meal pairs with drillthrough to Page 4.

### Page 3: Promotional Elasticity & Kitchen Efficiency
- **Visual 1 (Combo Chart)**: `Promo Channel` vs `Avg Orders/Week` (Bars) and `Sim. Waste Rate %` & `Stockout Rate %` (Lines).
- **Visual 2 (Heatmap Matrix)**: `Region Code` × `Center Type` showing `Sim. Waste Rate %` and `Total Orders`.
- **Visual 3 (Line/Bar Chart)**: `Discount Band` vs `Mean Weekly Orders` illustrating price elasticity.

### Page 4: ML Forecast & ABC-XYZ Inventory Planner
- **KPI Cards**: `Validation WAPE %`, `Sim. Waste Cost Savings (INR Holdout)`, `Future 10Wk Forecast Orders`, `High Risk SKU-Kitchen Count`.
- **Visual 1 (Line Chart)**: `Week (126–155)` comparing `Validation Actual Orders`, `Validation ML Forecast Orders`, and `Future 10Wk Forecast Orders`.
- **Visual 2 (ABC-XYZ Matrix)**: `ABC Class` (Rows) × `XYZ Class` (Columns) showing SKU count and `Total Recommended Safety Stock`.
- **Visual 3 (Actionable Replenishment Table)**: `center_id`, `meal_id`, `abc_xyz_segment`, `reorder_point_units`, `max_batch_prep_cap`, `action_recommendation`.
