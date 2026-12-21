# data/

| Folder | Contents | In git |
|---|---|---|
| `raw/` | The 10 provided CSVs (`01_fund_master.csv` to `10_benchmark_indices.csv`), read-only, plus live NAV pulls `nav_<code>.csv` from mfapi.in (`scripts/live_nav_fetch.py`) | yes |
| `processed/` | `clean_*.csv`: one cleaned file per raw dataset, written by `scripts/clean_data.py` | yes |
| `db/` | `bluestock_mf.db`, the SQLite star schema (2 dimensions + 9 fact tables) | no (`*.db` is git-ignored) |

Rebuild `processed/` and the database with `python run_pipeline.py` (or `python scripts/etl_pipeline.py`). The schema is in `sql/schema.sql` and every column is described in `reports/data_dictionary.md`.

Caveats:
- The dataset is simulated: fund NAV returns are uncorrelated with each other and with the benchmarks.
- The live `nav_<code>.csv` files use real AMFI codes, which differ from the dataset's codes for the same fund names. Never join them on `amfi_code` (see `reports/data_quality_day1.md`, section 4).
- Coverage: NAV and benchmarks Jan 2022 to May 2026; AUM, SIP and folios to Dec 2025; transactions Jan 2024 to May 2025.
