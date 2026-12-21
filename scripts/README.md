# scripts/

Every script runs from the repo root (`python scripts/<name>.py`) and uses paths relative to the repo, so it works on any machine. `python run_pipeline.py` runs the main ones in order.

| Script | Day | What it does | Output |
|---|---|---|---|
| `data_ingestion.py` | 1 | Loads the 10 raw CSVs and prints shape, dtypes and a quality summary | console |
| `live_nav_fetch.py` | 1 | Fetches live NAV history for 6 large-cap Direct-Growth funds from mfapi.in and checks the scheme names | `data/raw/nav_<code>.csv` |
| `clean_data.py` | 2 | Cleans and validates each dataset, logging every check | `data/processed/clean_*.csv`, `reports/cleaning_log_day2.md` |
| `etl_pipeline.py` | 2 | Runs the cleaning, builds the SQLite star schema from `sql/schema.sql`, loads it and checks foreign keys | `data/db/bluestock_mf.db` |
| `run_queries.py` | 2 | Runs the 10 queries in `sql/queries.sql` | `reports/sql_query_results.md` |
| `compute_metrics.py` | 4 | Returns, CAGR, Sharpe, Sortino, alpha/beta, max drawdown, scorecard, tracking error | `reports/performance/*.csv` |
| `advanced_analytics.py` | 6 | VaR/CVaR, rolling Sharpe, cohorts, SIP continuity, sector HHI, Monte Carlo, Markowitz | `reports/advanced/*.csv` |
| `scheduled_nav_update.py` | bonus | Weekday 8 PM IST live NAV update: fetch, name-check, merge into the raw files, write a summary; `--install-cron` / `--remove-cron` manage the schedule | `data/raw/nav_<code>.csv`, `data/processed/live_nav_summary.csv`, `logs/nav_update.log` |
| `weekly_email_report.py` | bonus | Weekly HTML performance email over SMTP (settings in `.env`); `--dry-run` saves the HTML only; `--install-cron` schedules Friday 21:00 IST | `reports/email/weekly_report_<date>.html`, email, `logs/email_report.log` |
| `recommender.py` | 6 | Top 3 funds by Sharpe for a Low / Moderate / High risk appetite (`--risk`, `--top`) | console |

Conventions: 252 trading days a year, risk-free rate 6.5%, units in column names (`_pct`, `_crore`, `_lakh_crore`, `_inr`).
