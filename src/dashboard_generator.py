"""Step 6b: Build self-contained Interactive Executive HTML Dashboard (Power BI Web Twin)."""

import json
from typing import Any, Dict
import pandas as pd


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>FoodWise – Smart Food Waste & Demand Intelligence Dashboard</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
  <style>
    :root {
      --bg: #f1f5f9;
      --card: #ffffff;
      --primary: #0f4c5c;
      --accent: #2a9d8f;
      --warn: #e36414;
      --danger: #d62828;
      --text: #0f172a;
      --muted: #64748b;
      --border: #e2e8f0;
    }
    * { box-sizing: border-box; font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; }
    body { margin: 0; background: var(--bg); color: var(--text); }
    header {
      background: linear-gradient(135deg, #0f4c5c 0%, #16697a 100%);
      color: #fff;
      padding: 18px 28px;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      box-shadow: 0 2px 8px rgba(15,23,42,0.15);
    }
    header h1 { margin: 0; font-size: 1.35rem; letter-spacing: -0.01em; }
    header p { margin: 4px 0 0; font-size: 0.84rem; opacity: 0.88; }
    .badge {
      background: rgba(255,255,255,0.16);
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 600;
    }
    .toolbar {
      background: var(--card);
      border-bottom: 1px solid var(--border);
      padding: 12px 28px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
    }
    .tabs { display: flex; gap: 8px; flex-wrap: wrap; }
    .tab-btn {
      border: 1px solid var(--border);
      background: #f8fafc;
      color: var(--text);
      padding: 8px 14px;
      border-radius: 8px;
      cursor: pointer;
      font-weight: 600;
      font-size: 0.84rem;
      transition: all 0.15s;
    }
    .tab-btn.active {
      background: var(--primary);
      color: #fff;
      border-color: var(--primary);
    }
    .filters { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; }
    .filters label { font-size: 0.78rem; color: var(--muted); font-weight: 600; }
    .filters select {
      padding: 6px 10px;
      border: 1px solid var(--border);
      border-radius: 6px;
      font-size: 0.83rem;
      background: #fff;
    }
    main { max-width: 1400px; margin: 20px auto; padding: 0 24px 40px; }
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 14px;
      margin-bottom: 20px;
    }
    .kpi-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px 18px;
      box-shadow: 0 1px 3px rgba(15,23,42,0.05);
      border-top: 4px solid var(--primary);
    }
    .kpi-card.accent { border-top-color: var(--accent); }
    .kpi-card.warn { border-top-color: var(--warn); }
    .kpi-card.danger { border-top-color: var(--danger); }
    .kpi-label { font-size: 0.76rem; font-weight: 600; color: var(--muted); text-transform: uppercase; }
    .kpi-value { font-size: 1.55rem; font-weight: 700; margin: 6px 0 4px; color: var(--text); }
    .kpi-sub { font-size: 0.76rem; color: var(--muted); }
    .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 18px; margin-bottom: 20px; }
    .panel {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px 20px;
      box-shadow: 0 1px 3px rgba(15,23,42,0.05);
    }
    .panel h3 { margin: 0 0 4px; font-size: 1rem; color: var(--primary); }
    .panel .sub { margin: 0 0 14px; font-size: 0.8rem; color: var(--muted); }
    .chart-box { position: relative; height: 310px; }
    table { width: 100%; border-collapse: collapse; font-size: 0.83rem; }
    th, td { padding: 8px 10px; border-bottom: 1px solid var(--border); text-align: left; }
    th { background: #f8fafc; font-weight: 700; color: var(--primary); }
    tr:hover td { background: #f8fafc; }
    .pill { padding: 2px 8px; border-radius: 999px; font-size: 0.74rem; font-weight: 700; display: inline-block; }
    .pill-Critical, .pill-HIGH_RISK { background: #fee2e2; color: #b91c1c; }
    .pill-High, .pill-MEDIUM_RISK { background: #ffedd5; color: #c2410c; }
    .pill-Medium { background: #fef3c7; color: #b45309; }
    .pill-Low, .pill-LOW_RISK { background: #d1fae5; color: #047857; }
    .hidden { display: none; }
    .note-banner {
      background: #fffbeb;
      border: 1px solid #fde68a;
      color: #92400e;
      border-radius: 10px;
      padding: 10px 16px;
      font-size: 0.82rem;
      margin-bottom: 18px;
    }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>FoodWise – Smart Food Waste &amp; Demand Intelligence System</h1>
      <p>End-to-End Restaurant Demand, Spoilage Risk &amp; ML Prep Optimization (77 Kitchens · 51 Meals · Weeks 1–155)</p>
    </div>
    <div class="badge">Data Transparency: Observed Orders + Simulated Waste Layer</div>
  </header>

  <div class="toolbar">
    <div class="tabs">
      <button class="tab-btn active" onclick="switchTab('overview', this)">1. Executive Overview</button>
      <button class="tab-btn" onclick="switchTab('waste', this)">2. Waste &amp; Perishability</button>
      <button class="tab-btn" onclick="switchTab('promo', this)">3. Promo &amp; Kitchen Efficiency</button>
      <button class="tab-btn" onclick="switchTab('ml', this)">4. ML Forecast &amp; ABC-XYZ Plan</button>
    </div>
    <div class="filters">
      <label>Region:
        <select id="regionFilter" onchange="renderAll()">
          <option value="ALL">All Regions</option>
        </select>
      </label>
      <label>Kitchen Type:
        <select id="typeFilter" onchange="renderAll()">
          <option value="ALL">All Types</option>
        </select>
      </label>
      <label>Perishability:
        <select id="tierFilter" onchange="renderAll()">
          <option value="ALL">All Tiers</option>
        </select>
      </label>
    </div>
  </div>

  <main>
    <div class="note-banner">
      <strong>Data Provenance:</strong> Fulfilled orders and prices are observed from the real-world Food Demand Forecasting dataset (Weeks 1–145).
      Prep quantities, spoilage units, waste costs, and ML savings are transparently estimated using domain-calibrated hospitality benchmarks.
    </div>

    <!-- TAB 1: OVERVIEW -->
    <section id="tab-overview">
      <div class="kpi-grid" id="kpi-overview"></div>
      <div class="grid-2">
        <div class="panel">
          <h3>Weekly Order Demand &amp; Simulated Waste Cost Trajectory</h3>
          <p class="sub">Observed orders (Weeks 1–145) overlaid with simulated legacy kitchen waste cost (₹M)</p>
          <div class="chart-box"><canvas id="chartWeekly"></canvas></div>
        </div>
        <div class="panel">
          <h3>Simulated Waste Cost by Meal Category (Filtered)</h3>
          <p class="sub">Interactive response to Region, Kitchen Type &amp; Perishability filters</p>
          <div class="chart-box"><canvas id="chartCatWaste"></canvas></div>
        </div>
      </div>
    </section>

    <!-- TAB 2: WASTE & PERISHABILITY -->
    <section id="tab-waste" class="hidden">
      <div class="grid-2">
        <div class="panel">
          <h3>Revenue vs. Simulated Waste Exposure by Perishability Tier</h3>
          <p class="sub">Critical (1-day) &amp; High (2-day) shelf-life categories drive disproportionate waste</p>
          <div class="chart-box"><canvas id="chartTier"></canvas></div>
        </div>
        <div class="panel">
          <h3>Top 15 High-Waste Kitchen-Meal Intervention Targets</h3>
          <p class="sub">Prioritized by simulated waste cost (INR) for split-shift micro-batching</p>
          <div style="max-height: 310px; overflow: auto;">
            <table id="tableTopPairs"></table>
          </div>
        </div>
      </div>
    </section>

    <!-- TAB 3: PROMO & KITCHEN EFFICIENCY -->
    <section id="tab-promo" class="hidden">
      <div class="grid-2">
        <div class="panel">
          <h3>Promo Channel Lift vs. Waste &amp; Stockout Dilemma</h3>
          <p class="sub">Emailer + Homepage lifts avg orders 3.86x, exposing static prep buffers to severe stockouts</p>
          <div class="chart-box"><canvas id="chartPromo"></canvas></div>
        </div>
        <div class="panel">
          <h3>Regional &amp; Kitchen-Type Performance Summary</h3>
          <p class="sub">Simulated waste rate &amp; average risk score across filtered kitchen segments</p>
          <div style="max-height: 310px; overflow: auto;">
            <table id="tableRegions"></table>
          </div>
        </div>
      </div>
    </section>

    <!-- TAB 4: ML FORECAST & INVENTORY -->
    <section id="tab-ml" class="hidden">
      <div class="kpi-grid" id="kpi-ml"></div>
      <div class="grid-2">
        <div class="panel">
          <h3>Holdout Backtest (Wks 126–145) &amp; 10-Week Future Forecast (Wks 146–155)</h3>
          <p class="sub">Random Forest / XGBoost demand vs actuals + recursive 10-week prep plan</p>
          <div class="chart-box"><canvas id="chartMLForecast"></canvas></div>
        </div>
        <div class="panel">
          <h3>ABC-XYZ Inventory &amp; Safety Stock Summary</h3>
          <p class="sub">Active kitchen-meal pairs segmented by Revenue Pareto (ABC) &amp; Volatility (XYZ)</p>
          <div class="chart-box"><canvas id="chartABCXYZ"></canvas></div>
        </div>
      </div>
    </section>
  </main>

  <script>
    const DATA = __DASHBOARD_JSON__;
    const charts = {};

    function fmtINR(v) {
      if (v >= 1e9) return '₹' + (v / 1e9).toFixed(2) + 'B';
      if (v >= 1e6) return '₹' + (v / 1e6).toFixed(1) + 'M';
      if (v >= 1e3) return '₹' + (v / 1e3).toFixed(1) + 'K';
      return '₹' + v.toFixed(0);
    }
    function fmtNum(v) {
      if (v >= 1e6) return (v / 1e6).toFixed(2) + 'M';
      if (v >= 1e3) return (v / 1e3).toFixed(1) + 'K';
      return Number(v).toLocaleString();
    }

    function initFilters() {
      const regSel = document.getElementById('regionFilter');
      const typeSel = document.getElementById('typeFilter');
      const tierSel = document.getElementById('tierFilter');
      [...new Set(DATA.cube.map(r => r.region_code))].sort((a,b)=>a-b).forEach(r => {
        regSel.innerHTML += `<option value="${r}">Region ${r}</option>`;
      });
      [...new Set(DATA.cube.map(r => r.center_type))].sort().forEach(t => {
        typeSel.innerHTML += `<option value="${t}">${t}</option>`;
      });
      ['Critical', 'High', 'Medium', 'Low'].forEach(p => {
        tierSel.innerHTML += `<option value="${p}">${p}</option>`;
      });
    }

    function getFilteredCube() {
      const r = document.getElementById('regionFilter').value;
      const t = document.getElementById('typeFilter').value;
      const p = document.getElementById('tierFilter').value;
      return DATA.cube.filter(row =>
        (r === 'ALL' || String(row.region_code) === r) &&
        (t === 'ALL' || row.center_type === t) &&
        (p === 'ALL' || row.perishability_tier === p)
      );
    }

    function renderKPIs(rows) {
      const orders = rows.reduce((s, r) => s + r.orders, 0);
      const rev = rows.reduce((s, r) => s + r.revenue, 0);
      const prep = rows.reduce((s, r) => s + r.prep_units, 0);
      const wasted = rows.reduce((s, r) => s + r.wasted_units, 0);
      const wasteCost = rows.reduce((s, r) => s + r.waste_cost, 0);
      const wasteRate = prep > 0 ? (wasted / prep * 100) : 0;

      document.getElementById('kpi-overview').innerHTML = `
        <div class="kpi-card"><div class="kpi-label">Fulfilled Orders (Observed)</div><div class="kpi-value">${fmtNum(orders)}</div><div class="kpi-sub">Weeks 1–145 filtered volume</div></div>
        <div class="kpi-card accent"><div class="kpi-label">Gross Revenue (Observed)</div><div class="kpi-value">${fmtINR(rev)}</div><div class="kpi-sub">Actual checkout revenue</div></div>
        <div class="kpi-card warn"><div class="kpi-label">Sim. Legacy Waste Rate</div><div class="kpi-value">${wasteRate.toFixed(2)}%</div><div class="kpi-sub">${fmtNum(wasted)} wasted units</div></div>
        <div class="kpi-card danger"><div class="kpi-label">Sim. Waste Cost Exposure</div><div class="kpi-value">${fmtINR(wasteCost)}</div><div class="kpi-sub">Estimated COGS spoilage</div></div>
        <div class="kpi-card accent"><div class="kpi-label">ML Holdout Waste Savings</div><div class="kpi-value">${DATA.ml_kpis.waste_reduction_pct}%</div><div class="kpi-sub">${fmtINR(DATA.ml_kpis.cost_savings_inr)} saved (Wks 126–145)</div></div>
      `;

      document.getElementById('kpi-ml').innerHTML = `
        <div class="kpi-card accent"><div class="kpi-label">Best ML Model</div><div class="kpi-value">${DATA.ml_kpis.best_model.replace('_',' ')}</div><div class="kpi-sub">WAPE: ${DATA.ml_kpis.wape_pct}% (vs 41.3% Baseline)</div></div>
        <div class="kpi-card"><div class="kpi-label">Holdout R² / RMSLE</div><div class="kpi-value">${DATA.ml_kpis.r2} / ${DATA.ml_kpis.rmsle}</div><div class="kpi-sub">Out-of-time Weeks 126–145</div></div>
        <div class="kpi-card accent"><div class="kpi-label">Sim. Waste Reduction</div><div class="kpi-value">-${DATA.ml_kpis.waste_reduction_pct}%</div><div class="kpi-sub">${fmtINR(DATA.ml_kpis.cost_savings_inr)} saved in 20 wks</div></div>
        <div class="kpi-card warn"><div class="kpi-label">Future 10-Wk Forecast</div><div class="kpi-value">${fmtNum(DATA.ml_kpis.future_orders)}</div><div class="kpi-sub">Prep Rec: ${fmtNum(DATA.ml_kpis.future_prep)} units</div></div>
      `;
    }

    function upsertChart(id, config) {
      if (charts[id]) charts[id].destroy();
      const ctx = document.getElementById(id).getContext('2d');
      charts[id] = new Chart(ctx, config);
    }

    function renderAll() {
      const rows = getFilteredCube();
      renderKPIs(rows);

      // Weekly trend (portfolio level)
      upsertChart('chartWeekly', {
        type: 'line',
        data: {
          labels: DATA.weekly.map(w => 'W' + w.week),
          datasets: [
            { label: 'Orders (K)', data: DATA.weekly.map(w => Math.round(w.weekly_orders / 1000)), borderColor: '#0f4c5c', tension: 0.25, yAxisID: 'y' },
            { label: 'Sim. Waste Cost (₹M)', data: DATA.weekly.map(w => +(w.weekly_waste_cost_inr / 1e6).toFixed(2)), borderColor: '#e36414', backgroundColor: 'rgba(227,100,20,0.12)', fill: true, tension: 0.25, yAxisID: 'y1' }
          ]
        },
        options: {
          responsive: true, maintainAspectRatio: false,
          scales: {
            y: { position: 'left', title: { display: true, text: 'Orders (Thousands)' } },
            y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'Waste Cost (₹M)' } }
          }
        }
      });

      // Category waste filtered
      const catMap = {};
      rows.forEach(r => {
        if (!catMap[r.category]) catMap[r.category] = { cost: 0, rev: 0, tier: r.perishability_tier };
        catMap[r.category].cost += r.waste_cost;
        catMap[r.category].rev += r.revenue;
      });
      const catList = Object.entries(catMap).sort((a,b) => b[1].cost - a[1].cost);
      upsertChart('chartCatWaste', {
        type: 'bar',
        data: {
          labels: catList.map(c => c[0]),
          datasets: [{
            label: 'Sim. Waste Cost (₹M)',
            data: catList.map(c => +(c[1].cost / 1e6).toFixed(2)),
            backgroundColor: catList.map(c => c[1].tier === 'Critical' ? '#d62828' : c[1].tier === 'High' ? '#e36414' : c[1].tier === 'Medium' ? '#f4a261' : '#2a9d8f')
          }]
        },
        options: { indexAxis: 'y', responsive: true, maintainAspectRatio: false }
      });

      // Tier chart
      const tierMap = {};
      rows.forEach(r => {
        if (!tierMap[r.perishability_tier]) tierMap[r.perishability_tier] = { waste: 0, rev: 0 };
        tierMap[r.perishability_tier].waste += r.waste_cost;
        tierMap[r.perishability_tier].rev += r.revenue;
      });
      const tiers = ['Critical', 'High', 'Medium', 'Low'].filter(t => tierMap[t]);
      upsertChart('chartTier', {
        type: 'bar',
        data: {
          labels: tiers,
          datasets: [
            { label: 'Gross Revenue (₹B)', data: tiers.map(t => +(tierMap[t].rev / 1e9).toFixed(2)), backgroundColor: '#0f4c5c' },
            { label: 'Sim. Waste Cost (₹B)', data: tiers.map(t => +(tierMap[t].waste / 1e9).toFixed(2)), backgroundColor: '#d62828' }
          ]
        },
        options: { responsive: true, maintainAspectRatio: false }
      });

      // Top 15 table
      const topHtml = `<thead><tr><th>#</th><th>Kitchen</th><th>Meal</th><th>Tier</th><th>Waste Rate</th><th>Sim. Waste Cost</th></tr></thead><tbody>` +
        DATA.top_pairs.map(p => `<tr><td>${p.intervention_priority}</td><td>Kitchen-${p.center_id} (${p.center_type})</td><td>#${p.meal_id} ${p.category}</td><td><span class="pill pill-${p.perishability_tier}">${p.perishability_tier}</span></td><td>${p.waste_rate_pct}%</td><td>${fmtINR(p.total_waste_cost_inr)}</td></tr>`).join('') + `</tbody>`;
      document.getElementById('tableTopPairs').innerHTML = topHtml;

      // Promo chart
      upsertChart('chartPromo', {
        type: 'bar',
        data: {
          labels: DATA.promo.map(p => p.promo_channel),
          datasets: [
            { label: 'Avg Orders/Wk', data: DATA.promo.map(p => p.avg_orders_per_week), backgroundColor: '#0f4c5c', yAxisID: 'y' },
            { label: 'Sim. Waste Rate %', data: DATA.promo.map(p => p.sim_waste_rate_pct), type: 'line', borderColor: '#e36414', yAxisID: 'y1' },
            { label: 'Stockout Risk %', data: DATA.promo.map(p => p.stockout_rate_pct), type: 'line', borderColor: '#d62828', yAxisID: 'y1' }
          ]
        },
        options: {
          responsive: true, maintainAspectRatio: false,
          scales: {
            y: { position: 'left', title: { display: true, text: 'Mean Weekly Orders' } },
            y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'Rate (%)' } }
          }
        }
      });

      // Region table (filtered)
      const regAgg = {};
      rows.forEach(r => {
        const k = `Reg ${r.region_code} | ${r.center_type}`;
        if (!regAgg[k]) regAgg[k] = { orders: 0, rev: 0, prep: 0, wasted: 0, cost: 0 };
        regAgg[k].orders += r.orders;
        regAgg[k].rev += r.revenue;
        regAgg[k].prep += r.prep_units;
        regAgg[k].wasted += r.wasted_units;
        regAgg[k].cost += r.waste_cost;
      });
      const regRows = Object.entries(regAgg).sort((a,b)=>b[1].cost - a[1].cost);
      document.getElementById('tableRegions').innerHTML = `<thead><tr><th>Segment</th><th>Orders</th><th>Revenue</th><th>Waste Rate</th><th>Sim. Waste Cost</th></tr></thead><tbody>` +
        regRows.map(([k, v]) => `<tr><td>${k}</td><td>${fmtNum(v.orders)}</td><td>${fmtINR(v.rev)}</td><td>${(v.wasted/Math.max(v.prep,1)*100).toFixed(2)}%</td><td>${fmtINR(v.cost)}</td></tr>`).join('') + `</tbody>`;

      // ML Forecast Chart
      upsertChart('chartMLForecast', {
        type: 'line',
        data: {
          labels: DATA.ml_weekly.map(w => 'W' + w.week),
          datasets: [
            { label: 'Actual Orders (K)', data: DATA.ml_weekly.map(w => w.actual_orders ? +(w.actual_orders/1000).toFixed(1) : null), borderColor: '#0f172a', tension: 0.2 },
            { label: 'ML Predicted Orders (K)', data: DATA.ml_weekly.map(w => +(w.ml_pred_orders/1000).toFixed(1)), borderColor: '#2a9d8f', borderDash: [5,3], tension: 0.2 },
            { label: 'ML Recommended Prep (K)', data: DATA.ml_weekly.map(w => +(w.ml_recommended_prep_units/1000).toFixed(1)), borderColor: '#e36414', tension: 0.2 }
          ]
        },
        options: { responsive: true, maintainAspectRatio: false }
      });

      // ABC-XYZ Chart
      upsertChart('chartABCXYZ', {
        type: 'bar',
        data: {
          labels: DATA.abc_xyz.map(a => a.abc_xyz_segment),
          datasets: [
            { label: 'Kitchen-Meal Pairs', data: DATA.abc_xyz.map(a => a.pair_count), backgroundColor: '#0f4c5c' },
            { label: 'Avg Waste Rate %', data: DATA.abc_xyz.map(a => a.avg_waste_rate_pct), backgroundColor: '#e36414' }
          ]
        },
        options: { responsive: true, maintainAspectRatio: false }
      });
    }

    function switchTab(tabName, btn) {
      ['overview', 'waste', 'promo', 'ml'].forEach(t => {
        document.getElementById('tab-' + t).classList.toggle('hidden', t !== tabName);
      });
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
    }

    initFilters();
    renderAll();
  </script>
</body>
</html>
"""


def build_interactive_dashboard(cfg: Dict[str, Any], ml_summary: Dict[str, Any]) -> str:
    """Aggregate star-schema tables and write self-contained interactive HTML dashboard."""
    proc_dir = cfg["resolved_paths"]["processed_dir"]
    sql_dir = cfg["resolved_paths"]["sql_outputs_dir"]
    dash_dir = cfg["resolved_paths"]["dashboard_dir"]

    fact = pd.read_csv(proc_dir / "fact_demand_waste.csv")
    dim_center = pd.read_csv(proc_dir / "dim_center.csv")
    dim_meal = pd.read_csv(proc_dir / "dim_meal.csv")
    forecasts = pd.read_csv(proc_dir / "fact_ml_forecasts.csv")
    inv_plan = pd.read_csv(proc_dir / "fact_inventory_plan.csv")

    cube = (
        fact.merge(dim_center[["center_id", "region_code", "center_type"]], on="center_id", how="left")
        .merge(dim_meal[["meal_id", "category", "perishability_tier"]], on="meal_id", how="left")
        .groupby(["region_code", "center_type", "category", "perishability_tier"], as_index=False)
        .agg(
            orders=("num_orders", "sum"),
            revenue=("gross_revenue", "sum"),
            prep_units=("sim_legacy_prep_units", "sum"),
            wasted_units=("sim_wasted_units", "sum"),
            waste_cost=("sim_waste_cost", "sum"),
        )
    )
    cube["revenue"] = cube["revenue"].round(2)
    cube["waste_cost"] = cube["waste_cost"].round(2)

    weekly = pd.read_csv(sql_dir / "q6_weekly_momentum_trend.csv")[["week", "weekly_orders", "weekly_waste_cost_inr"]]
    promo = pd.read_csv(sql_dir / "q5_promo_channel_impact.csv")[["promo_channel", "avg_orders_per_week", "sim_waste_rate_pct", "stockout_rate_pct"]]
    top_pairs = pd.read_csv(sql_dir / "q7_top15_high_waste_pairs.csv")[[
        "intervention_priority", "center_id", "center_type", "meal_id", "category", "perishability_tier", "waste_rate_pct", "total_waste_cost_inr"
    ]]

    ml_weekly = (
        forecasts.groupby("week", as_index=False)
        .agg(
            actual_orders=("actual_orders", "sum"),
            ml_pred_orders=("ml_pred_orders", "sum"),
            ml_recommended_prep_units=("ml_recommended_prep_units", "sum"),
        )
        .sort_values("week")
    )
    # Replace 0 sum on future weeks where actual_orders are NaN with None
    ml_weekly["actual_orders"] = ml_weekly["actual_orders"].where(ml_weekly["week"] <= 145, None)

    abc_xyz = (
        inv_plan.groupby("abc_xyz_segment", as_index=False)
        .agg(pair_count=("meal_id", "count"), avg_waste_rate_pct=("avg_waste_rate_pct", "mean"))
        .sort_values("abc_xyz_segment")
    )
    abc_xyz["avg_waste_rate_pct"] = abc_xyz["avg_waste_rate_pct"].round(2)

    payload = {
        "cube": cube.to_dict(orient="records"),
        "weekly": weekly.to_dict(orient="records"),
        "promo": promo.to_dict(orient="records"),
        "top_pairs": top_pairs.to_dict(orient="records"),
        "ml_weekly": ml_weekly.where(pd.notnull(ml_weekly), None).to_dict(orient="records"),
        "abc_xyz": abc_xyz.to_dict(orient="records"),
        "ml_kpis": {
            "best_model": ml_summary["best_model"],
            "wape_pct": ml_summary["best_metrics"]["WAPE_pct"],
            "r2": ml_summary["best_metrics"]["R2"],
            "rmsle": ml_summary["best_metrics"]["RMSLE"],
            "waste_reduction_pct": ml_summary["val_waste_reduction_pct"],
            "cost_savings_inr": ml_summary["val_waste_cost_savings_inr"],
            "future_orders": ml_summary["future_10wk_forecast_orders"],
            "future_prep": ml_summary["future_10wk_recommended_prep"],
        },
    }

    html_out = HTML_TEMPLATE.replace("__DASHBOARD_JSON__", json.dumps(payload))
    out_path = dash_dir / "index.html"
    out_path.write_text(html_out, encoding="utf-8")
    return str(out_path)
