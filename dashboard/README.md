# dashboard/

Day 5: the 4-page interactive dashboard (plus two bonus pages: Projections with the Monte Carlo results, and a Markowitz Portfolio Optimiser), as a Streamlit app (the brief's bonus option) plus everything needed to build the same pages in Power BI.

| File | What it is |
|---|---|
| `app.py` | Streamlit app: Industry Overview, Fund Performance, Investor Analytics, SIP & Market Trends. Each page has KPI cards and 2-4 slicers in the sidebar. Clicking a scorecard row on page 2 drills through to that fund's NAV vs benchmark chart. Page 5, Projections, is a Monte Carlo fan chart (slicers: sub-category, fund, amount, horizon) with a peer comparison. Page 6, Portfolio Optimiser, computes the Markowitz frontier live for 2-8 chosen funds (slicers: funds, lookback, weights to show). |
| `prepare_dashboard_data.py` | Builds the dashboard-ready CSVs in `data/` from `data/processed/` and `reports/performance/`. |
| `data/` | 11 flat tables (fund dimension, scorecard, NAV vs benchmark, industry AUM, SIP vs Nifty, category inflows, folios, transactions, KPI summary, and the Monte Carlo bands and year-end summary for all 40 funds). Power BI imports these directly. |
| `POWERBI_SPEC.md` | Page-by-page build spec for `bluestock_mf.pbix` (the built file, with `PowerBI_Dashboard.pdf`): model, DAX measures, theme, visuals, slicers, drill-through. |
| `export_dashboard.py` | Screenshots each Streamlit page with headless Chromium and combines them into `Dashboard.pdf`. |
| `screenshots/` | One PNG per page. |
| `Dashboard.pdf` | All 6 pages in one PDF. |

## Run

```bash
python dashboard/prepare_dashboard_data.py       # or: python run_pipeline.py
streamlit run dashboard/app.py                   # opens http://localhost:8501
```

To refresh the screenshots and PDF (needs `pip install playwright && python -m playwright install chromium`), keep the app running and:

```bash
python dashboard/export_dashboard.py --url http://localhost:8501
```

## Design notes

- Colours follow the project's fixed categorical order (`#257de0`, `#f47230`, `#00b894`, ...), with a blue sequential ramp for the heatmap.
- The brief asks for a dual-axis SIP vs Nifty 50 chart. The app shows both series indexed to 100 on one axis (or as two aligned panels, a sidebar toggle), because with two independent y-axes the axis ranges decide how related the lines look.
- KPI values are for the 10 fund houses in the dataset (₹62.74 L Cr AUM, 1,522 schemes at Dec 2025). The brief's ₹81 L Cr and 1,908 schemes are whole-industry figures.
- Projections: 5,000 bootstrap paths per fund from its last 3 years of daily returns, each fund with its own seed, so the page matches `reports/advanced/monte_carlo_projection.csv`. Values scale linearly with the amount. 12 of the 40 simulated funds compounded at 25-35% a year over 3 years, so the page asks the reader to read the spread, not the level.
- Portfolio Optimiser: calls `advanced_analytics.markowitz` (long-only, SLSQP, risk-free 6.5%) on the last 252 × years trading days, so the default view reproduces the Day 6 frontier. The funds' daily returns are almost uncorrelated, which makes diversification look far stronger than it would with real funds; the page says so.
- The dataset is simulated: fund NAVs are uncorrelated with their benchmarks, so the drill-through chart shows fund and benchmark moving independently.
