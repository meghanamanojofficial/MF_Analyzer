"""Day 4: fund performance and risk metrics computed from NAV history.

Reads the clean NAV, benchmark, fund master and performance files from
data/processed/ and writes these CSVs to reports/performance/:

  returns_computed.csv   per-fund daily-return summary and annualised return
  cagr_report.csv        1-year, 3-year and since-start CAGR
  sharpe_values.csv      annualised Sharpe ratio (Rf = 6.5%)
  sortino_values.csv     annualised Sortino ratio
  alpha_beta.csv         OLS alpha/beta vs Nifty 100 and vs each fund's own benchmark
  max_drawdown.csv       worst drawdown with peak, trough and recovery dates
  fund_scorecard.csv     composite 0-100 score and ranks
  tracking_error.csv     top-5 funds vs Nifty 50 and Nifty 100

Conventions
- 252 trading days per year. Annualisation counts NAV rows, not calendar days.
- Risk metrics (volatility, Sharpe, Sortino, alpha, beta) use the trailing
  3-year window ending on the last NAV date, to line up with the 3-year return
  in the scorecard. Max drawdown uses the full history.
- The dataset holds 4.4 years of NAV, so a true 5-year CAGR cannot be computed;
  the since-start CAGR (Jan 2022 to May 2026) is reported instead.

Run: python scripts/compute_metrics.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
OUT = ROOT / "reports" / "performance"

TRADING_DAYS = 252
RISK_FREE = 0.065                      # RBI repo-rate proxy, from the brief
RF_DAILY = (1 + RISK_FREE) ** (1 / TRADING_DAYS) - 1
WINDOW_YEARS = 3

# Fund benchmark name -> index series available in 10_benchmark_indices.
# Three benchmarks have no series of their own and map to the closest one.
BENCHMARK_MAP = {
    "NIFTY 100 TRI": "NIFTY100",
    "NIFTY 50 TRI": "NIFTY50",
    "NIFTY 500 TRI": "NIFTY500",
    "NIFTY Midcap 150 TRI": "NIFTY_MIDCAP150",
    "NIFTY Midcap 50 TRI": "NIFTY_MIDCAP150",        # closest: midcap index
    "NIFTY Large Midcap 250 TRI": "NIFTY500",         # closest: broad large+mid index
    "BSE 250 SmallCap TRI": "BSE_SMALLCAP",
    "CRISIL Liquid Fund AI Index": "CRISIL_LIQUID",
    "CRISIL Dynamic Gilt Index": "CRISIL_GILT",
    "CRISIL Short Term Bond Index": "CRISIL_GILT",    # closest: debt index
}

SCORE_WEIGHTS = {"return_3yr": 0.30, "sharpe": 0.25, "alpha": 0.20, "expense": 0.15, "max_dd": 0.10}


def load():
    """Load fund master, wide NAV and benchmark tables (date x code) and the performance file."""
    fund = pd.read_csv(DATA / "clean_fund_master.csv", dtype={"amfi_code": str})
    nav = pd.read_csv(DATA / "clean_nav.csv", dtype={"amfi_code": str}, parse_dates=["date"])
    bench = pd.read_csv(DATA / "clean_benchmarks.csv", parse_dates=["date"])
    perf = pd.read_csv(DATA / "clean_performance.csv", dtype={"amfi_code": str})
    nav_wide = nav.pivot(index="date", columns="amfi_code", values="nav").sort_index()
    bench_wide = bench.pivot(index="date", columns="index_name", values="close_value").sort_index()
    return fund, nav_wide, bench_wide, perf


def daily_returns(prices):
    """Daily percentage change of each column, without the first (empty) row."""
    return prices.pct_change().iloc[1:]


def annualised_return(returns):
    """(1 + r).prod() ** (252 / n) - 1, with n = number of daily returns."""
    r = returns.dropna()
    return (1 + r).prod() ** (TRADING_DAYS / len(r)) - 1


def trailing_window(df, years, end=None):
    """Rows of df within the last `years` years up to `end` (default: last date)."""
    end = end or df.index[-1]
    start = end - pd.DateOffset(years=years)
    return df.loc[df.index >= start]


def cagr(prices, years, end=None):
    """CAGR = (NAV_end / NAV_start) ** (1 / n) - 1.

    NAV_start is the last NAV on or before `end - years`. n is the number of
    trading days between the two NAVs divided by 252.
    """
    end = end or prices.index[-1]
    start_target = end - pd.DateOffset(years=years)
    before = prices.loc[:start_target]
    if before.empty:
        return np.nan, pd.NaT
    start = before.index[-1]
    n_years = (len(prices.loc[start:end]) - 1) / TRADING_DAYS
    return (prices.loc[end] / prices.loc[start]) ** (1 / n_years) - 1, start


def sharpe_ratio(returns):
    """(Rp - Rf) / sd(Rp), both annualised. Rp is the annualised mean daily return."""
    r = returns.dropna()
    rp = r.mean() * TRADING_DAYS
    sd = r.std() * np.sqrt(TRADING_DAYS)
    return (rp - RISK_FREE) / sd


def sortino_ratio(returns):
    """(Rp - Rf) / downside deviation.

    Downside deviation = sqrt(mean(min(r, 0)^2)) * sqrt(252): only negative-return
    days add to it, but it is averaged over all days (the standard definition, so
    rare small losses give a small denominator).
    """
    r = returns.dropna()
    rp = r.mean() * TRADING_DAYS
    downside = np.sqrt(np.mean(np.minimum(r, 0) ** 2)) * np.sqrt(TRADING_DAYS)
    return (rp - RISK_FREE) / downside


def alpha_beta(fund_returns, bench_returns):
    """OLS of fund daily returns on benchmark daily returns (scipy.stats.linregress).

    alpha = intercept * 252 (annualised), beta = slope.
    """
    df = pd.concat([fund_returns, bench_returns], axis=1).dropna()
    res = stats.linregress(df.iloc[:, 1], df.iloc[:, 0])
    return {"alpha_ann": res.intercept * TRADING_DAYS, "beta": res.slope,
            "r_squared": res.rvalue ** 2, "beta_p_value": res.pvalue, "n_days": len(df)}


def max_drawdown(prices):
    """max_dd = min(NAV / running_max - 1), with the peak, trough and recovery dates."""
    running_max = prices.cummax()
    dd = prices / running_max - 1
    trough = dd.idxmin()
    peak = prices.loc[:trough].idxmax()
    after = prices.loc[trough:]
    recovered = after[after >= prices.loc[peak]]
    recovery = recovered.index[0] if not recovered.empty else pd.NaT
    return {"max_drawdown_pct": dd.min() * 100, "peak_date": peak, "trough_date": trough,
            "recovery_date": recovery,
            "days_peak_to_trough": len(prices.loc[peak:trough]) - 1,
            "days_to_recover": (len(prices.loc[trough:recovery]) - 1) if pd.notna(recovery) else np.nan}


def tracking_error(fund_returns, bench_returns):
    """Annualised std of (fund - benchmark) daily returns, plus the information ratio."""
    active = (fund_returns - bench_returns).dropna()
    te = active.std() * np.sqrt(TRADING_DAYS)
    return te, active.mean() * TRADING_DAYS / te


def pct_rank(series, higher_is_better=True):
    """0-100 percentile rank. The best fund gets 100."""
    return series.rank(ascending=higher_is_better, pct=True) * 100


def compute_all(write=True):
    """Compute every Day 4 metric; write the CSVs if write=True and return {file name: DataFrame}."""
    fund, nav_wide, bench_wide, perf = load()
    meta = fund.set_index("amfi_code")[["scheme_name", "fund_house", "category", "sub_category",
                                        "plan", "benchmark", "expense_ratio_pct", "risk_category"]]
    rets = daily_returns(nav_wide)
    bench_rets = daily_returns(bench_wide)
    rets_3y = trailing_window(rets, WINDOW_YEARS)
    bench_3y = trailing_window(bench_rets, WINDOW_YEARS)
    end = nav_wide.index[-1]

    # Task 1: daily returns and annualised return
    returns = pd.DataFrame({
        "first_date": nav_wide.apply(lambda s: s.first_valid_index()),
        "last_date": end,
        "n_daily_returns": rets.count(),
        "mean_daily_return_pct": rets.mean() * 100,
        "std_daily_return_pct": rets.std() * 100,
        "best_day_pct": rets.max() * 100,
        "worst_day_pct": rets.min() * 100,
        "positive_days_pct": (rets > 0).mean() * 100,
        "total_return_pct": (nav_wide.iloc[-1] / nav_wide.iloc[0] - 1) * 100,
        "annualised_return_pct": rets.apply(annualised_return) * 100,
        "annualised_return_3yr_pct": rets_3y.apply(annualised_return) * 100,
        "volatility_3yr_pct": rets_3y.std() * np.sqrt(TRADING_DAYS) * 100,
    })

    # Task 2: CAGR
    cagr_rows = {}
    for code in nav_wide.columns:
        prices = nav_wide[code].dropna()
        c1, s1 = cagr(prices, 1)
        c3, s3 = cagr(prices, 3)
        n_all = (len(prices) - 1) / TRADING_DAYS
        cagr_rows[code] = {"cagr_1yr_pct": c1 * 100, "start_1yr": s1, "cagr_3yr_pct": c3 * 100, "start_3yr": s3,
                           "cagr_since_start_pct": ((prices.iloc[-1] / prices.iloc[0]) ** (1 / n_all) - 1) * 100,
                           "years_since_start": round(n_all, 2), "cagr_5yr_pct": np.nan}
    cagr_df = pd.DataFrame.from_dict(cagr_rows, orient="index")
    given = perf.set_index("amfi_code")
    cagr_df["given_return_1yr_pct"] = given["return_1yr_pct"]
    cagr_df["given_return_3yr_pct"] = given["return_3yr_pct"]
    cagr_df["given_return_5yr_pct"] = given["return_5yr_pct"]

    # Tasks 3-4: Sharpe and Sortino (3-year window)
    sharpe = pd.DataFrame({
        "ann_return_3yr_pct": rets_3y.mean() * TRADING_DAYS * 100,
        "ann_volatility_3yr_pct": rets_3y.std() * np.sqrt(TRADING_DAYS) * 100,
        "risk_free_pct": RISK_FREE * 100,
        "sharpe_ratio": rets_3y.apply(sharpe_ratio),
        "given_sharpe_ratio": given["sharpe_ratio"],
    })
    sharpe["is_negative"] = sharpe["sharpe_ratio"] < 0
    sortino = pd.DataFrame({
        "ann_return_3yr_pct": rets_3y.mean() * TRADING_DAYS * 100,
        "downside_dev_3yr_pct": rets_3y.apply(
            lambda r: np.sqrt(np.mean(np.minimum(r.dropna(), 0) ** 2)) * np.sqrt(TRADING_DAYS) * 100),
        "negative_days_pct": (rets_3y < 0).mean() * 100,
        "sortino_ratio": rets_3y.apply(sortino_ratio),
        "given_sortino_ratio": given["sortino_ratio"],
    })

    # Task 5: alpha and beta (3-year window), vs Nifty 100 and vs own benchmark
    ab_rows = {}
    for code in nav_wide.columns:
        own = BENCHMARK_MAP[meta.loc[code, "benchmark"]]
        n100 = alpha_beta(rets_3y[code], bench_3y["NIFTY100"])
        mine = alpha_beta(rets_3y[code], bench_3y[own])
        bench_ret = annualised_return(bench_3y[own])
        ab_rows[code] = {
            "alpha_nifty100_pct": n100["alpha_ann"] * 100, "beta_nifty100": n100["beta"],
            "r_squared_nifty100": n100["r_squared"], "beta_p_value_nifty100": n100["beta_p_value"],
            "own_benchmark_index": own,
            "alpha_own_pct": mine["alpha_ann"] * 100, "beta_own": mine["beta"],
            "r_squared_own": mine["r_squared"],
            "excess_return_vs_own_pct": (annualised_return(rets_3y[code]) - bench_ret) * 100,
            "own_benchmark_ann_return_3yr_pct": bench_ret * 100,
            "n_days": mine["n_days"],
        }
    ab = pd.DataFrame.from_dict(ab_rows, orient="index")
    ab["given_alpha"] = given["alpha"]
    ab["given_beta"] = given["beta"]

    # Task 6: max drawdown (full history)
    mdd = pd.DataFrame.from_dict({c: max_drawdown(nav_wide[c].dropna()) for c in nav_wide.columns}, orient="index")
    mdd["given_max_drawdown_pct"] = given["max_drawdown_pct"]

    # Task 7: composite scorecard
    card = meta[["scheme_name", "fund_house", "category", "sub_category", "plan", "expense_ratio_pct"]].copy()
    card["return_3yr_pct"] = cagr_df["cagr_3yr_pct"]
    card["sharpe_ratio"] = sharpe["sharpe_ratio"]
    card["alpha_pct"] = ab["alpha_own_pct"]
    card["max_drawdown_pct"] = mdd["max_drawdown_pct"]
    card["rank_score_return_3yr"] = pct_rank(card["return_3yr_pct"])
    card["rank_score_sharpe"] = pct_rank(card["sharpe_ratio"])
    card["rank_score_alpha"] = pct_rank(card["alpha_pct"])
    card["rank_score_expense"] = pct_rank(card["expense_ratio_pct"], higher_is_better=False)
    card["rank_score_max_dd"] = pct_rank(card["max_drawdown_pct"])   # -10% ranks above -30%
    # Weighted average of 0-100 percentile ranks, so the score is itself on a 0-100 scale.
    card["score"] = (SCORE_WEIGHTS["return_3yr"] * card["rank_score_return_3yr"]
                     + SCORE_WEIGHTS["sharpe"] * card["rank_score_sharpe"]
                     + SCORE_WEIGHTS["alpha"] * card["rank_score_alpha"]
                     + SCORE_WEIGHTS["expense"] * card["rank_score_expense"]
                     + SCORE_WEIGHTS["max_dd"] * card["rank_score_max_dd"])
    card["overall_rank"] = card["score"].rank(ascending=False, method="min").astype(int)
    card["rank_in_sub_category"] = card.groupby("sub_category")["score"].rank(ascending=False, method="min").astype(int)
    card["funds_in_sub_category"] = card.groupby("sub_category")["score"].transform("count")
    card = card.sort_values("overall_rank")

    # Task 8: tracking error for the top-5 equity funds by score
    top5 = card[card["category"] == "Equity"].head(5).index
    te_rows = []
    for code in top5:
        for idx in ["NIFTY50", "NIFTY100"]:
            te, ir = tracking_error(rets_3y[code], bench_3y[idx])
            te_rows.append({"amfi_code": code, "scheme_name": meta.loc[code, "scheme_name"], "benchmark": idx,
                            "fund_ann_return_3yr_pct": annualised_return(rets_3y[code]) * 100,
                            "benchmark_ann_return_3yr_pct": annualised_return(bench_3y[idx]) * 100,
                            "tracking_error_pct": te * 100, "information_ratio": ir})
    te_df = pd.DataFrame(te_rows)

    outputs = {
        "returns_computed.csv": meta[["scheme_name", "sub_category"]].join(returns),
        "cagr_report.csv": meta[["scheme_name", "sub_category"]].join(cagr_df),
        "sharpe_values.csv": meta[["scheme_name", "sub_category"]].join(sharpe).sort_values("sharpe_ratio", ascending=False),
        "sortino_values.csv": meta[["scheme_name", "sub_category"]].join(sortino).sort_values("sortino_ratio", ascending=False),
        "alpha_beta.csv": meta[["scheme_name", "sub_category", "benchmark"]].join(ab),
        "max_drawdown.csv": meta[["scheme_name", "sub_category"]].join(mdd).sort_values("max_drawdown_pct"),
        "fund_scorecard.csv": card,
        "tracking_error.csv": te_df,
    }
    if write:
        OUT.mkdir(parents=True, exist_ok=True)
        for name, df in outputs.items():
            out = df.copy()
            if out.index.name is None and name != "tracking_error.csv":
                out.index.name = "amfi_code"
            for col in out.select_dtypes(include="datetime").columns:
                out[col] = out[col].dt.strftime("%Y-%m-%d")
            out.round(4).to_csv(OUT / name, index=name != "tracking_error.csv")
        print(f"Wrote {len(outputs)} files to {OUT.relative_to(ROOT)}/")
    return outputs


if __name__ == "__main__":
    results = compute_all()
    card = results["fund_scorecard.csv"]
    print("\nTop 10 funds by composite score:")
    print(card[["scheme_name", "sub_category", "return_3yr_pct", "sharpe_ratio", "alpha_pct",
                "max_drawdown_pct", "expense_ratio_pct", "score"]].head(10).round(2).to_string())
