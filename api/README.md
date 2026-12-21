# api/

A small Flask REST API (JSON) over the capstone outputs.

```bash
python run_pipeline.py      # build the data first
python api/app.py           # http://127.0.0.1:5000
```

| Endpoint | Returns |
|---|---|
| `GET /api/health` | status, and whether the database and dashboard data exist |
| `GET /api/kpis` | headline industry KPIs |
| `GET /api/funds?category=Equity&plan=Direct` | fund scorecard; filters `category`, `sub_category`, `plan`, `fund_house`, `risk_grade` |
| `GET /api/funds/<amfi_code>` | one fund's metrics, VaR/CVaR and sector HHI |
| `GET /api/funds/<amfi_code>/nav?start=2026-01-01&end=2026-05-29` | daily NAV from SQLite (parameterised query) |
| `GET /api/recommend?risk=Moderate&top=3` | top funds by Sharpe for a risk appetite |
| `GET /api/risk/var` | 95% daily VaR and CVaR for every fund |

Errors come back as JSON with status 400 (bad parameter), 404 (unknown fund) or 503 (database not built). Tests: `python -m unittest discover tests`.
