"""Day 1: load the 10 provided CSVs and print a data quality summary.

Prints the shape, dtypes and first rows of each dataset, then one table of
row counts, null cells and duplicate rows.

Run: python scripts/data_ingestion.py
"""
from pathlib import Path
import pandas as pd

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"

def load_all_datasets(raw_dir=RAW_DIR):
    """Load every 01_ to 10_ CSV in data/raw/ into {file stem: DataFrame}."""
    csv_files = sorted(Path(raw_dir).glob("[0-9][0-9]_*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found in {raw_dir}")
    datasets = {}
    for file_path in csv_files:
        datasets[file_path.stem] = pd.read_csv(file_path, dtype={"amfi_code": str})
    return datasets

def summarize(name, df):
    """Print the shape, dtypes and first rows of one dataset."""
    print("=" * 60)
    print(f"DATASET: {name}")
    print(f"SHAPE:   {df.shape[0]} rows x {df.shape[1]} columns\n")
    print("DTYPES:")
    print(df.dtypes)
    print("\nHEAD:")
    print(df.head())
    print("=" * 60 + "\n")

def build_quality_table(datasets):
    """One row per dataset with row/column counts, null cells and duplicate rows."""
    rows = []
    for name, df in datasets.items():
        null_columns = df.columns[df.isna().any()].tolist()
        rows.append({
            "dataset": name,
            "rows": df.shape[0],
            "columns": df.shape[1],
            "null_cells": int(df.isna().sum().sum()),
            "duplicate_rows": int(df.duplicated().sum()),
            "columns_with_nulls": ", ".join(null_columns) if null_columns else "-",
        })
    return pd.DataFrame(rows)

def main():
    """Load all datasets, print each summary and the quality table."""
    datasets = load_all_datasets()
    for name, df in datasets.items():
        summarize(name, df)
    print("DATA QUALITY SUMMARY")
    print(build_quality_table(datasets).to_string(index=False))
    print(f"\nLoaded {len(datasets)} datasets.")

if __name__ == "__main__":
    main()