"""Flask REST API over the capstone outputs (JSON endpoints).

Endpoints (all GET)
  /                                   list of endpoints
  /api/health                         status and whether the database is present
  /api/kpis                           headline industry KPIs (dashboard/data/kpi_summary.csv)
  /api/funds                          fund scorecard; filters: category, sub_category, plan, fund_house, risk_grade
  /api/funds/<amfi_code>              one fund: scorecard metrics, VaR/CVaR and sector HHI
  /api/funds/<amfi_code>/nav          daily NAV from the SQLite database; optional start, end (YYYY-MM-DD)
  /api/recommend?risk=Moderate&top=3  top funds by Sharpe for a risk appetite (Low / Moderate / High)
  /api/risk/var                       95% VaR and CVaR for every fund, worst first

Data: the CSVs in reports/ and dashboard/data/, and data/db/bluestock_mf.db for NAVs.
Build them first with `python run_pipeline.py`.

Run: python api/app.py   (serves http://127.0.0.1:5000)
"""
import math
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pandas as pd
from flask import Flask, jsonify, request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import recommender  # noqa: E402

DB_PATH = ROOT / "data" / "db" / "bluestock_mf.db"
DASH = ROOT / "dashboard" / "data"
ADV = ROOT / "reports" / "advanced"
FILTERS = ["category", "sub_category", "plan", "fund_house", "risk_grade"]

app = Flask(__name__)
app.json.sort_keys = False


def records(df):
    """DataFrame -> list of dicts, with NaN turned into None so the JSON is valid."""
    return [{k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in row.items()}
            for row in df.to_dict(orient="records")]


def read(path):
    """Read a CSV with amfi_code as text."""
    return pd.read_csv(path, dtype={"amfi_code": str})


def error(message, status):
    """JSON error response."""
    return jsonify({"error": message}), status


@app.get("/")
def index():
    """List the available endpoints."""
    return jsonify({"name": "Bluestock MF Analytics API",
                    "endpoints": ["/api/health", "/api/kpis", "/api/funds", "/api/funds/<amfi_code>",
                                  "/api/funds/<amfi_code>/nav", "/api/recommend?risk=Moderate", "/api/risk/var"],
                    "note": "Simulated dataset; metrics computed from the NAV history. Not investment advice."})


@app.get("/api/health")
def health():
    """Service status."""
    return jsonify({"status": "ok", "database": DB_PATH.exists(), "dashboard_data": DASH.exists()})


@app.get("/api/kpis")
def kpis():
    """Headline KPIs shown on the dashboard."""
    return jsonify(records(read(DASH / "kpi_summary.csv")))


@app.get("/api/funds")
def funds():
    """Fund scorecard, optionally filtered by query parameters (case-insensitive exact match)."""
    df = read(DASH / "fund_scorecard.csv")
    for col in FILTERS:
        value = request.args.get(col)
        if value:
            df = df[df[col].str.lower() == value.lower()]
    cols = ["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "plan", "risk_grade",
            "cagr_3yr_pct", "volatility_3yr_pct", "sharpe_ratio", "max_drawdown_pct", "expense_ratio_pct",
            "aum_crore", "score_0_100", "overall_rank"]
    return jsonify({"count": len(df), "funds": records(df[cols].round(4))})


@app.get("/api/funds/<amfi_code>")
def fund_detail(amfi_code):
    """All computed metrics for one fund."""
    card = read(DASH / "fund_scorecard.csv")
    row = card[card["amfi_code"] == amfi_code]
    if row.empty:
        return error(f"unknown amfi_code {amfi_code}", 404)
    out = records(row.round(4))[0]
    var = read(ADV / "var_cvar_report.csv").set_index("amfi_code")
    out["risk"] = {k: round(float(var.loc[amfi_code, k]), 4) for k in
                   ["var_95_daily_pct", "cvar_95_daily_pct", "var_95_loss_per_lakh_inr"]}
    hhi = read(ADV / "sector_hhi.csv").set_index("amfi_code")
    out["sector_concentration"] = (
        {"hhi": round(float(hhi.loc[amfi_code, "hhi"]), 4), "top_sector": hhi.loc[amfi_code, "top_sector"],
         "concentration": hhi.loc[amfi_code, "concentration"]} if amfi_code in hhi.index else None)
    return jsonify(out)


@app.get("/api/funds/<amfi_code>/nav")
def fund_nav(amfi_code):
    """Daily NAV for one fund between optional start and end dates (parameterised SQL)."""
    if not DB_PATH.exists():
        return error("database not built; run python run_pipeline.py", 503)
    try:
        start = date.fromisoformat(request.args.get("start", "2000-01-01")).isoformat()
        end = date.fromisoformat(request.args.get("end", "2100-01-01")).isoformat()
    except ValueError:
        return error("start and end must be YYYY-MM-DD", 400)
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute("SELECT nav_date, nav FROM fact_nav WHERE amfi_code = ? AND nav_date BETWEEN ? AND ? "
                            "ORDER BY nav_date", (amfi_code, start, end)).fetchall()
    if not rows:
        return error(f"no NAV rows for {amfi_code} in {start}..{end}", 404)
    return jsonify({"amfi_code": amfi_code, "count": len(rows),
                    "nav": [{"date": d, "nav": v} for d, v in rows]})


@app.get("/api/recommend")
def recommend():
    """Top funds by Sharpe ratio for ?risk=Low|Moderate|High (&top=N, default 3)."""
    risk = request.args.get("risk", "")
    try:
        top = int(request.args.get("top", 3))
        picks = recommender.recommend(risk, top_n=max(1, min(top, 10)))
    except ValueError as exc:
        return error(str(exc), 400)
    return jsonify({"risk_appetite": risk.title(), "risk_grades": recommender.RISK_MAP[risk.strip().title()],
                    "recommendations": records(picks.round(4))})


@app.get("/api/risk/var")
def risk_var():
    """Daily 95% VaR and CVaR for every fund, worst first."""
    df = read(ADV / "var_cvar_report.csv")
    cols = ["amfi_code", "scheme_name", "sub_category", "risk_grade", "var_95_daily_pct", "cvar_95_daily_pct"]
    return jsonify(records(df[cols].round(4)))


if __name__ == "__main__":
    app.run(debug=False)
