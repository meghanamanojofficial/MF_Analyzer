"""Master ETL pipeline: raw CSVs -> clean CSVs -> SQLite star schema.

Steps:
  1. Extract + transform: scripts/clean_data.py cleans the 10 raw datasets and
     writes data/processed/clean_*.csv.
  2. Load: creates data/db/bluestock_mf.db from sql/schema.sql and loads every
     table with pandas.to_sql through SQLAlchemy.
  3. Verify: row counts per table and a foreign-key check.

Run: python scripts/etl_pipeline.py
"""
from pathlib import Path
import sqlite3
import sys

import pandas as pd
from sqlalchemy import create_engine, event

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clean_data import run_cleaning  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "db" / "bluestock_mf.db"
SCHEMA_PATH = ROOT / "sql" / "schema.sql"

# clean CSV -> (table, {csv column: table column})
TABLE_MAP = {
    "clean_fund_master.csv": ("dim_fund", {}),
    "clean_nav.csv": ("fact_nav", {"date": "nav_date"}),
    "clean_transactions.csv": ("fact_transactions", {}),
    "clean_performance.csv": ("fact_performance", {}),
    "clean_holdings.csv": ("fact_portfolio", {}),
    "clean_benchmarks.csv": ("fact_benchmark", {}),
    "clean_aum.csv": ("fact_aum", {}),
    "clean_sip_inflows.csv": ("fact_sip_industry", {}),
    "clean_category_inflows.csv": ("fact_category_inflows", {}),
    "clean_folio_count.csv": ("fact_folio_count", {}),
}


def build_dim_date(start, end):
    """One row per calendar day. Indian fiscal year runs April to March."""
    dates = pd.date_range(start, end, freq="D")
    fy_start = dates.year - (dates.month < 4)
    return pd.DataFrame({
        "date_id": dates.strftime("%Y%m%d").astype(int),
        "date": dates.strftime("%Y-%m-%d"),
        "year": dates.year,
        "quarter": dates.quarter,
        "month": dates.month,
        "month_name": dates.strftime("%b"),
        "year_month": dates.strftime("%Y-%m"),
        "day_of_week": dates.strftime("%a"),
        "is_weekday": (dates.day_of_week < 5).astype(int),
        "fiscal_year": [f"FY{y}-{str(y + 1)[-2:]}" for y in fy_start],
    })


def create_schema(db_path):
    """Create a fresh SQLite database from sql/schema.sql."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(SCHEMA_PATH.read_text())


def make_engine(db_path):
    """SQLAlchemy engine for the database, with foreign keys switched on."""
    engine = create_engine(f"sqlite:///{db_path}")

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _):
        """Turn on SQLite foreign-key checks for each new connection."""
        dbapi_conn.execute("PRAGMA foreign_keys = ON")

    return engine


def load_tables(engine, cleaned):
    # Date range covers every dated table (NAV, benchmarks, transactions).
    """Load the cleaned frames (and dim_date) into their tables with pandas.to_sql."""
    all_dates = pd.concat([cleaned["clean_nav.csv"]["date"],
                           cleaned["clean_benchmarks.csv"]["date"],
                           cleaned["clean_transactions.csv"]["transaction_date"]])
    dim_date = build_dim_date(all_dates.min(), all_dates.max())

    loads = [("dim_date", dim_date)]
    for csv_name, (table, renames) in TABLE_MAP.items():
        df = cleaned[csv_name].rename(columns=renames)
        bool_cols = df.select_dtypes(include="bool").columns
        df[bool_cols] = df[bool_cols].astype(int)
        loads.append((table, df))

    # dim_fund must load before the facts that reference it.
    loads.sort(key=lambda item: 0 if item[0].startswith("dim_") else 1)
    with engine.begin() as conn:
        for table, df in loads:
            df.to_sql(table, conn, if_exists="append", index=False, chunksize=5000)
            print(f"  loaded {table:<24} {len(df):>7,} rows")


def verify(db_path):
    """Print row counts per table and the number of foreign-key violations."""
    with sqlite3.connect(db_path) as conn:
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        print("\nRow counts:")
        for t in tables:
            print(f"  {t:<24} {conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>7,}")
        violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        print(f"Foreign-key violations: {len(violations)}")
        if violations:
            raise RuntimeError(f"Foreign-key check failed: {violations[:5]}")


def main():
    """Run clean -> load -> verify."""
    print("Step 1/3: cleaning raw datasets")
    cleaned = run_cleaning(write_files=True)

    print(f"\nStep 2/3: loading {DB_PATH.relative_to(ROOT)}")
    create_schema(DB_PATH)
    engine = make_engine(DB_PATH)
    load_tables(engine, cleaned)
    engine.dispose()

    print("\nStep 3/3: verifying")
    verify(DB_PATH)
    print("\nETL complete.")


if __name__ == "__main__":
    main()
