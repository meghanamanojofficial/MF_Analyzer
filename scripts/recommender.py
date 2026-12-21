"""Day 6: simple fund recommender.

Input: an investor's risk appetite (Low, Moderate or High).
Output: the top 3 funds by Sharpe ratio within the matching risk grades.

Risk appetite -> risk_grade (from 07_scheme_performance.csv)
  Low       -> Low
  Moderate  -> Moderate, Moderately High
  High      -> High, Very High

The Sharpe ratio is the one computed from the NAV history in Day 4
(reports/performance/sharpe_values.csv, 3-year window, Rf 6.5%), not the
value given in file 07, which does not match the NAV data.

Run:
  python scripts/recommender.py                 # all three appetites
  python scripts/recommender.py --risk High --top 5
"""
import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
PERF = ROOT / "reports" / "performance"

RISK_MAP = {
    "Low": ["Low"],
    "Moderate": ["Moderate", "Moderately High"],
    "High": ["High", "Very High"],
}
COLUMNS = ["amfi_code", "scheme_name", "sub_category", "plan", "risk_grade", "sharpe_ratio",
           "cagr_3yr_pct", "volatility_3yr_pct", "max_drawdown_pct", "expense_ratio_pct", "aum_crore"]


def load_universe():
    """One row per fund with its risk grade, computed Sharpe and supporting metrics."""
    perf = pd.read_csv(DATA / "clean_performance.csv", dtype={"amfi_code": str})
    card = pd.read_csv(PERF / "fund_scorecard.csv", dtype={"amfi_code": str})
    rets = pd.read_csv(PERF / "returns_computed.csv", dtype={"amfi_code": str})
    df = card.merge(perf[["amfi_code", "risk_grade", "aum_crore"]], on="amfi_code") \
             .merge(rets[["amfi_code", "volatility_3yr_pct"]], on="amfi_code")
    return df.rename(columns={"return_3yr_pct": "cagr_3yr_pct"})


def recommend(risk_appetite, top_n=3, universe=None):
    """Return the top_n funds by Sharpe ratio whose risk grade matches the appetite.

    Raises ValueError for an unknown appetite. The returned frame also has a
    `beats_risk_free` column: False means the fund earned less than 6.5% a year.
    """
    key = str(risk_appetite).strip().title()
    if key not in RISK_MAP:
        raise ValueError(f"risk_appetite must be one of {list(RISK_MAP)}, got {risk_appetite!r}")
    df = universe if universe is not None else load_universe()
    picks = df[df["risk_grade"].isin(RISK_MAP[key])].nlargest(top_n, "sharpe_ratio")[COLUMNS].copy()
    picks.insert(0, "rank", range(1, len(picks) + 1))
    picks["beats_risk_free"] = picks["sharpe_ratio"] > 0
    return picks.reset_index(drop=True)


def print_table(risk, picks):
    """Print the recommendations for one risk appetite."""
    print(f"\nRisk appetite: {risk}  (risk grades: {', '.join(RISK_MAP[risk])})")
    show = picks[["rank", "scheme_name", "sub_category", "risk_grade", "sharpe_ratio", "cagr_3yr_pct",
                  "volatility_3yr_pct", "max_drawdown_pct", "expense_ratio_pct"]]
    print(show.round(2).to_string(index=False))
    if not picks["beats_risk_free"].all():
        print("  Note: a negative Sharpe means the fund returned less than the 6.5% risk-free rate.")


def main():
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description="Top funds by Sharpe ratio for a risk appetite.")
    parser.add_argument("--risk", choices=list(RISK_MAP), help="risk appetite (default: show all three)")
    parser.add_argument("--top", type=int, default=3, help="number of funds (default 3)")
    args = parser.parse_args()
    universe = load_universe()
    for risk in [args.risk] if args.risk else RISK_MAP:
        print_table(risk, recommend(risk, args.top, universe))
    print("\nMetrics are computed from the simulated NAV history (3-year window to 29 May 2026). Not investment advice.")


if __name__ == "__main__":
    main()
