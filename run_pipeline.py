"""Master script: rebuild every output of the Bluestock MF capstone in order.

Steps
  1. ETL           scripts/etl_pipeline.py     raw CSVs -> data/processed/ + data/db/bluestock_mf.db
  2. SQL queries   scripts/run_queries.py      sql/queries.sql -> reports/sql_query_results.md
  3. Metrics       scripts/compute_metrics.py  Day 4 performance CSVs -> reports/performance/
  4. Advanced      scripts/advanced_analytics.py  Day 6 risk/cohort CSVs -> reports/advanced/
  5. Dashboard     dashboard/prepare_dashboard_data.py  dashboard-ready CSVs -> dashboard/data/

Options
  --fetch-live   first fetch live NAVs from mfapi.in (scripts/live_nav_fetch.py; needs internet)
  --notebooks    afterwards re-execute the 5 notebooks in place (slow; regenerates the charts)

Run: python run_pipeline.py [--fetch-live] [--notebooks]
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "dashboard"))

NOTEBOOKS = ["01_data_ingestion", "02_data_cleaning", "03_eda_analysis",
             "04_performance_analytics", "05_advanced_analytics"]


def step_etl():
    """Clean the raw data and load the SQLite database."""
    import etl_pipeline
    etl_pipeline.main()


def step_queries():
    """Run the 10 analytical SQL queries."""
    import run_queries
    run_queries.main()


def step_metrics():
    """Compute the Day 4 performance metrics and scorecard."""
    import compute_metrics
    compute_metrics.compute_all(write=True)


def step_advanced():
    """Compute the Day 6 VaR, cohort, SIP continuity, HHI and bonus outputs."""
    import advanced_analytics
    advanced_analytics.compute_all(write=True)


def step_dashboard():
    """Build the dashboard tables used by Streamlit and Power BI."""
    import prepare_dashboard_data
    prepare_dashboard_data.main()


def step_live_nav():
    """Fetch live NAVs from mfapi.in."""
    import live_nav_fetch
    live_nav_fetch.main()


def step_notebooks():
    """Execute every notebook in place with nbconvert (run from notebooks/)."""
    for name in NOTEBOOKS:
        print(f"  executing notebooks/{name}.ipynb")
        subprocess.run([sys.executable, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute",
                        "--inplace", f"{name}.ipynb"], cwd=ROOT / "notebooks", check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def run(steps):
    """Run each (label, function) in order. Stops at the first failure and returns an exit code."""
    start = time.time()
    for i, (label, func) in enumerate(steps, start=1):
        print(f"\n{'=' * 70}\n[{i}/{len(steps)}] {label}\n{'=' * 70}")
        t0 = time.time()
        try:
            func()
        except Exception as error:   # report which step failed, then stop
            print(f"\nFAILED at step {i} ({label}): {type(error).__name__}: {error}")
            return 1
        print(f"-- done in {time.time() - t0:.1f}s")
    print(f"\nPipeline complete: {len(steps)} steps in {time.time() - start:.1f}s")
    return 0


def main():
    """Parse the options and run the pipeline."""
    parser = argparse.ArgumentParser(description="Rebuild every capstone output.")
    parser.add_argument("--fetch-live", action="store_true", help="fetch live NAVs from mfapi.in first")
    parser.add_argument("--notebooks", action="store_true", help="re-execute the notebooks at the end")
    args = parser.parse_args()

    steps = [("ETL: clean data + build SQLite database", step_etl),
             ("SQL analytical queries", step_queries),
             ("Day 4 performance metrics", step_metrics),
             ("Day 6 advanced analytics", step_advanced),
             ("Day 5 dashboard tables", step_dashboard)]
    if args.fetch_live:
        steps.insert(0, ("Live NAV fetch (mfapi.in)", step_live_nav))
    if args.notebooks:
        steps.append(("Execute notebooks", step_notebooks))
    sys.exit(run(steps))


if __name__ == "__main__":
    main()
