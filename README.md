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

## Project structure

```
data/raw/        10 provided CSVs (01_ to 10_, read-only) + live nav_<code>.csv files
data/processed/  clean_*.csv, the 10 cleaned datasets
data/db/         bluestock_mf.db SQLite database (not committed)
scripts/         Python scripts
notebooks/       Jupyter notebooks
sql/             SQL queries
dashboard/       dashboard files
reports/         reports
```
