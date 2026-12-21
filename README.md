# MF_Analyzer

Mutual Fund Analytics Platform: Bluestock Fintech Capstone Project 1.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Day 1: Data ingestion

```bash
python scripts/data_ingestion.py   # loads the 10 provided CSVs and prints shape, dtypes, head and a quality summary
python scripts/live_nav_fetch.py   # fetches live NAV history for 6 large-cap Direct-Growth schemes from mfapi.in
```

- `notebooks/01_data_ingestion.ipynb`: exploration of the fund master (fund houses, categories, plans, risk grades).
- `reports/data_quality_day1.md`: amfi_code validation across files and data quality findings.

Note: the scheme codes in the task brief return different funds on mfapi.in. `live_nav_fetch.py` uses the corrected codes. See section 3 of the report.

## Day 2: Data cleaning + SQLite database

```bash
python scripts/etl_pipeline.py   # cleans the 10 datasets -> data/processed/, builds data/db/bluestock_mf.db
python scripts/run_queries.py    # runs sql/queries.sql and writes reports/sql_query_results.md
```

- `scripts/clean_data.py`: cleaning and validation for each dataset. Logs every check to `reports/cleaning_log_day2.md`.
- `sql/schema.sql`: star schema with 2 dimensions (`dim_fund`, `dim_date`) and 9 fact tables, plus foreign keys and indexes.
- `sql/queries.sql`: 10 analytical queries (CTEs, window functions, joins).
- `reports/data_dictionary.md`: every table and column, with types, units and sources.
- `notebooks/02_data_cleaning.ipynb`: runs the pipeline and shows the before/after checks.

The database file is not committed (`*.db` is in `.gitignore`). Rebuild it with `etl_pipeline.py`.

## Day 3: Exploratory data analysis

- `notebooks/03_eda_analysis.ipynb` (the brief's EDA_Analysis notebook) covers NAV and benchmark trends, AUM by AMC, SIP inflows, category heatmap, demographics, geography, folios, return correlations and sector allocation. It ends with 10 key findings.
- 17 charts are exported as PNG to `reports/figures/day3/`, with interactive Plotly versions (`*_interactive.html`) of the NAV, SIP and folio charts.
- Main data caveat: fund NAVs are uncorrelated with each other and with their benchmarks (r about 0), so the NAVs behave like independent simulations. See finding 6.

## Day 4: Fund performance analytics

```bash
python scripts/compute_metrics.py   # writes all metric CSVs to reports/performance/
```

- `scripts/compute_metrics.py` computes daily and annualised returns, 1-year, 3-year and since-start CAGR, Sharpe and Sortino (Rf 6.5%), OLS alpha and beta vs Nifty 100 and vs each fund's own benchmark, max drawdown with peak, trough and recovery dates, the composite scorecard, and tracking error.
- `notebooks/04_performance_analytics.ipynb` explains each metric and covers best and worst funds per category, the benchmark comparison, a check against file 07, and 8 findings.
- Outputs in `reports/performance/`: `returns_computed.csv`, `cagr_report.csv`, `sharpe_values.csv`, `sortino_values.csv`, `alpha_beta.csv`, `max_drawdown.csv`, `fund_scorecard.csv`, `tracking_error.csv` and `best_worst_by_category.csv`. Charts, including `benchmark_chart.png`, are in `reports/figures/day4/`.
- Two caveats:
  - The NAV history covers 4.4 years, so a 5-year CAGR can't be computed; since-start CAGR is used instead.
  - Beta is about 0 for every fund, because the NAVs don't co-move with the indices, and file 07's metrics (other than volatility) don't match the NAV history. Computed metrics are used throughout.

## Day 5: Dashboard

```bash
python dashboard/prepare_dashboard_data.py   # dashboard-ready CSVs -> dashboard/data/
streamlit run dashboard/app.py               # 4-page interactive dashboard at http://localhost:8501
```

- `dashboard/app.py`: Streamlit version of the 4 dashboard pages (Industry Overview, Fund Performance, Investor Analytics, SIP & Market Trends), with KPI cards, 2-4 slicers per page and drill-through from the fund scorecard to the NAV vs benchmark chart.
- `dashboard/POWERBI_SPEC.md`: page-by-page build spec (model, DAX measures, theme, visuals) for the Power BI `.pbix`, which needs Power BI Desktop on Windows.
- `dashboard/Dashboard.pdf` and `dashboard/screenshots/`: exported pages.
- The SIP vs Nifty 50 chart uses one indexed axis instead of the brief's dual axis; see `dashboard/README.md`.

## Day 6: Advanced analytics

```bash
python scripts/advanced_analytics.py   # VaR/CVaR, rolling Sharpe, cohorts, SIP continuity, HHI, Monte Carlo, Markowitz
python scripts/recommender.py          # top 3 funds by Sharpe for Low / Moderate / High risk appetite
```

- `notebooks/05_advanced_analytics.ipynb` (the brief's Advanced_Analytics notebook) explains each analysis and ends with 7 findings.
- Outputs in `reports/advanced/`: `var_cvar_report.csv`, `rolling_sharpe.csv`, `cohort_analysis.csv`, `cohort_quarterly.csv`, `sip_continuity.csv`, `sector_hhi.csv`, plus the bonus `monte_carlo_projection.csv`, `efficient_frontier.csv`, `optimal_portfolios.csv`. Charts, including `rolling_sharpe_chart.png` and `sector_hhi.png`, are in `reports/figures/day6/`.
- Caveats: 97.8% of investors with 6+ SIPs are flagged at-risk because the simulated SIP dates are not monthly mandates, and the 2024 cohort includes everyone who invested before the transaction data starts.

## Project structure

```
data/raw/        10 provided CSVs (01_ to 10_, read-only) + live nav_<code>.csv files
data/processed/  clean_*.csv, the 10 cleaned datasets
data/db/         bluestock_mf.db SQLite database (not committed)
scripts/         Python scripts
notebooks/       Jupyter notebooks
sql/             SQL queries
dashboard/       dashboard files
reports/         reports, data dictionary, query results; figures/ holds exported charts
```
