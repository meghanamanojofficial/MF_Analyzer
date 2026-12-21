# notebooks/

Run from this folder (`jupyter lab`), or headless from the repo root:
`jupyter nbconvert --to notebook --execute --inplace notebooks/<name>.ipynb`
(`python run_pipeline.py --notebooks` re-executes all five).

| Notebook | Day | Contents |
|---|---|---|
| `01_data_ingestion.ipynb` | 1 | First look at the 10 datasets and the fund master |
| `02_data_cleaning.ipynb` | 2 | Runs the ETL pipeline and shows the before/after checks |
| `03_eda_analysis.ipynb` | 3 | 17 charts on NAV, AUM, SIP, categories, investors and holdings; 10 findings |
| `04_performance_analytics.ipynb` | 4 | Fund metrics, scorecard, benchmark comparison; 8 findings |
| `05_advanced_analytics.ipynb` | 6 | VaR/CVaR, rolling Sharpe, cohorts, SIP continuity, recommender, HHI, Monte Carlo, Markowitz; 7 findings |

Charts are saved to `reports/figures/day3/`, `day4/` and `day6/`. The calculations live in `scripts/`, so the notebooks stay short.
