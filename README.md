# MF_Analyzer

**Live dashboard:** https://mfanalyzer-yjymud7c4vkqvxfsqwkkwu.streamlit.app/


Mutual Fund Analytics Platform: Bluestock Fintech Data Analyst Internship, Capstone Project 1.

An end-to-end analytics pipeline over 40 mutual fund schemes (Jan 2022 to May 2026): data validation and ETL into a SQLite star schema, SQL analysis, EDA, fund performance and risk metrics, a 4-page interactive dashboard, advanced risk and investor analytics, a fund recommender, a Flask JSON API, and a final report and deck.

**Final deliverables:** [`reports/Final_Report.pdf`](reports/Final_Report.pdf) (19 pages) · [`reports/Presentation.pptx`](reports/Presentation.pptx) (12 slides) · [`dashboard/Dashboard.pdf`](dashboard/Dashboard.pdf)

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python run_pipeline.py                 # ETL + SQLite + SQL queries + Day 4 metrics + Day 6 analytics + dashboard data (~11 s)
streamlit run dashboard/app.py         # interactive dashboard at http://localhost:8501
python api/app.py                      # JSON API at http://127.0.0.1:5000
python scripts/recommender.py --risk Moderate
python -m unittest discover tests      # formula, recommender and API tests
```

Options: `python run_pipeline.py --fetch-live` also fetches live NAVs from mfapi.in first, and `--notebooks` re-executes the 5 notebooks. Rebuild the report and deck with `python reports/build_final_report.py` and `python reports/build_presentation.py`.

## Headline results

- SIP inflows rose 169% to a record ₹31,002 crore a month (Dec 2025); folios doubled to 26.12 crore.
- Top fund on the composite scorecard: ICICI Pru Bluechip Direct (89.0/100; 31.2% 3-year CAGR, Sharpe 1.48).
- Small caps carry the deepest drawdowns (to -52.6%) and the highest daily 95% VaR (-2.54% on average).
- 11 of 40 funds returned less than the 6.5% risk-free rate over 3 years.

**Data caveat:** the dataset is simulated. Fund NAV returns are uncorrelated with each other and with every benchmark, so beta ≈ 0 and alpha is not meaningful, and the metrics in `07_scheme_performance.csv` don't match the NAV history. All fund metrics here are computed from the NAVs.

## How to open the dashboard

- **Streamlit (built):** `streamlit run dashboard/app.py`. The brief's four pages, with KPI cards, sidebar slicers and drill-through from the fund scorecard to the NAV vs benchmark chart, plus two bonus pages: **Projections** (a Monte Carlo fan chart for any fund, amount and horizon) and **Portfolio Optimiser** (a Markowitz efficient frontier for 2-8 chosen funds).
- **Power BI (spec):** load the CSVs in `dashboard/data/` and follow `dashboard/POWERBI_SPEC.md` (model, DAX measures, theme and every visual). Power BI Desktop runs on Windows only.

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
streamlit run dashboard/app.py               # interactive dashboard (4 pages + 2 bonus pages) at http://localhost:8501
```

- `dashboard/app.py`: Streamlit version of the 4 dashboard pages (Industry Overview, Fund Performance, Investor Analytics, SIP & Market Trends), with KPI cards, 2-4 slicers per page and drill-through from the fund scorecard to the NAV vs benchmark chart.
- `dashboard/POWERBI_SPEC.md`: page-by-page build spec (model, DAX measures, theme, visuals) for the Power BI `.pbix`, which needs Power BI Desktop on Windows.
- `dashboard/Dashboard.pdf` and `dashboard/screenshots/`: exported pages.
- A fifth page, Projections, shows the Day 6 Monte Carlo for every fund: pick a sub-category, fund, amount (₹) and horizon (1-5 years) to see the median, 25th-75th and 5th-95th percentile paths, the chance of a loss, and the fund's peers. It uses the same per-fund seeded simulation as `reports/advanced/monte_carlo_projection.csv`.
- A sixth page, Portfolio Optimiser, computes the Markowitz efficient frontier live for 2-8 funds you choose and a 1-3 year lookback: random portfolios, the frontier, the max-Sharpe and min-volatility portfolios and their weights, and a correlation heatmap. With its default funds it reproduces the Day 6 results (`reports/advanced/portfolio_summary.csv`).
- The SIP vs Nifty 50 chart uses one indexed axis instead of the brief's dual axis; see `dashboard/README.md`.

## Day 6: Advanced analytics

```bash
python scripts/advanced_analytics.py   # VaR/CVaR, rolling Sharpe, cohorts, SIP continuity, HHI, Monte Carlo, Markowitz
python scripts/recommender.py          # top 3 funds by Sharpe for Low / Moderate / High risk appetite
```

- `notebooks/05_advanced_analytics.ipynb` (the brief's Advanced_Analytics notebook) explains each analysis and ends with 7 findings.
- Outputs in `reports/advanced/`: `var_cvar_report.csv`, `rolling_sharpe.csv`, `cohort_analysis.csv`, `cohort_quarterly.csv`, `sip_continuity.csv`, `sector_hhi.csv`, plus the bonus `monte_carlo_projection.csv`, `efficient_frontier.csv`, `optimal_portfolios.csv`. Charts, including `rolling_sharpe_chart.png` and `sector_hhi.png`, are in `reports/figures/day6/`.
- Caveats: 97.8% of investors with 6+ SIPs are flagged at-risk because the simulated SIP dates are not monthly mandates, and the 2024 cohort includes everyone who invested before the transaction data starts.

## Day 7: Final report, deck, API and pipeline

- `run_pipeline.py`: master script that rebuilds every output in order and stops at the first failing step.
- `api/app.py`: Flask API with 7 JSON endpoints (funds, fund detail, NAV, recommendations, VaR, KPIs, health). See `api/README.md`.
- `reports/Final_Report.pdf` and `reports/Presentation.pptx`, generated by `reports/build_final_report.py` and `reports/build_presentation.py` from the pipeline outputs.
- `tests/test_smoke.py`: unit tests for the formulas, the recommender and the API.
- Every folder has a README, and every script has docstrings.

## Bonus: scheduled live NAV update

```bash
python scripts/scheduled_nav_update.py                 # one update now
python scripts/scheduled_nav_update.py --install-cron  # every weekday at 20:00 IST (converted to local time)
python scripts/scheduled_nav_update.py --remove-cron
```

Each run fetches the 6 live schemes from mfapi.in, checks each scheme name, merges new dates into `data/raw/nav_<code>.csv` (a failed or mismatched fetch never overwrites a file), and writes `data/processed/live_nav_summary.csv` (latest NAV, 1-day and 1-year change). It logs to `logs/nav_update.log` (git-ignored); `--with-pipeline` also runs `run_pipeline.py`. Cron only runs while the machine (on WSL, the WSL instance) is on. The live NAVs use real AMFI codes and are kept separate from the simulated dataset.

## Bonus: weekly HTML email report

```bash
cp .env.example .env                                   # then fill in SMTP settings (git-ignored)
python scripts/weekly_email_report.py --dry-run        # build reports/email/weekly_report_<date>.html only
python scripts/weekly_email_report.py                  # build and send
python scripts/weekly_email_report.py --install-cron   # every Friday 21:00 IST, after the 8 PM NAV update
```

The email covers the live large-cap funds (1-week, 1-month and 1-year change, with an inline chart), the scorecard top 5, the highest-VaR funds, the recommender's pick per risk appetite and the past week's NAV-update status. It is built with inline styles only, with a plain-text alternative, so it renders in mail clients. Sample: `reports/figures/bonus/weekly_email_sample.png`. Runs are logged to `logs/email_report.log`.

## Project structure

```
run_pipeline.py  master script: rebuilds every output
data/raw/        10 provided CSVs (01_ to 10_, read-only) + live nav_<code>.csv files
data/processed/  clean_*.csv, the 10 cleaned datasets, + live_nav_summary.csv
data/db/         bluestock_mf.db SQLite database (not committed; rebuilt by run_pipeline.py)
scripts/         ETL, metrics, advanced analytics and recommender scripts
notebooks/       01-05 Jupyter notebooks (ingestion, cleaning, EDA, performance, advanced analytics)
sql/             schema.sql and queries.sql
dashboard/       Streamlit app, Power BI spec, dashboard data, screenshots, Dashboard.pdf
api/             Flask JSON API
reports/         final report and deck, data quality and cleaning logs, metric CSVs, figures/
tests/           unit tests
logs/            scheduled NAV update logs (not committed)
```

## Submission notes

- **Dashboard:** built in Streamlit (`streamlit run dashboard/app.py`) with 6 pages: the 4 pages from the brief (Industry Overview, Fund Performance, Investor Analytics, SIP & Market Trends) plus Projections and Portfolio Optimiser. Exports are in `dashboard/Dashboard.pdf` and `dashboard/screenshots/`. The Power BI version is `dashboard/bluestock_mf.pbix` (4 pages, 16 DAX measures, Date table, 11 relationships) with an export in `dashboard/PowerBI_Dashboard.pdf`; the build spec is `dashboard/POWERBI_SPEC.md`. Note: the spec's `CALCULATE(..., date = [Latest AUM Date])` pattern errors, so Total AUM and Schemes use `VAR d = MAX(industry_aum[date])`. The dataset is simulated, so beta is about 0 and alpha is not meaningful.
- **Data caveat:** the provided dataset is simulated. Fund returns are uncorrelated with the benchmarks, so alpha and beta are not meaningful. Fund metrics are computed from the NAV history (Day 4), not taken from `07_scheme_performance.csv`.
- **Notebooks:** numbered in order. `03_eda_analysis` is the EDA notebook, `04_performance_analytics` the performance metrics, and `05_advanced_analytics` the VaR/CVaR, cohort and HHI work.
- **Database:** `*.db` files are git-ignored, as the brief asks. Rebuild it with `python run_pipeline.py`. The Drive submission includes the built `bluestock_mf.db`.
