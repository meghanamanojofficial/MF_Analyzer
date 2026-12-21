# dashboard/

Day 5: the 4-page interactive dashboard, as a Streamlit app (the brief's bonus option) plus everything needed to build the same pages in Power BI.

| File | What it is |
|---|---|
| `app.py` | Streamlit app: Industry Overview, Fund Performance, Investor Analytics, SIP & Market Trends. Each page has KPI cards and 2-4 slicers in the sidebar. Clicking a scorecard row on page 2 drills through to that fund's NAV vs benchmark chart. |
| `prepare_dashboard_data.py` | Builds the dashboard-ready CSVs in `data/` from `data/processed/` and `reports/performance/`. |
| `data/` | 9 flat tables (fund dimension, scorecard, NAV vs benchmark, industry AUM, SIP vs Nifty, category inflows, folios, transactions, KPI summary). Power BI imports these directly. |
| `POWERBI_SPEC.md` | Page-by-page build spec for `bluestock_mf_dashboard.pbix`: model, DAX measures, theme, visuals, slicers, drill-through. |
| `export_dashboard.py` | Screenshots each Streamlit page with headless Chromium and combines them into `Dashboard.pdf`. |
| `screenshots/` | One PNG per page. |
| `Dashboard.pdf` | The 4 pages in one PDF. |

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
- The dataset is simulated: fund NAVs are uncorrelated with their benchmarks, so the drill-through chart shows fund and benchmark moving independently.
