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

## Project structure

```
data/raw/        10 provided CSVs (01_ to 10_, read-only) + live nav_<code>.csv files
data/processed/  cleaned data (Day 2+)
data/db/         SQLite database (Day 2+, not committed)
scripts/         Python scripts
notebooks/       Jupyter notebooks
sql/             SQL queries
dashboard/       dashboard files
reports/         reports
```
