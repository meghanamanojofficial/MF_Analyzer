"""Day 6: advanced analytics: VaR/CVaR, rolling Sharpe, cohorts, SIP continuity, HHI.

Reads data/processed/ and reports/performance/fund_scorecard.csv and writes
these CSVs to reports/advanced/:

  var_cvar_report.csv         historical and parametric 95% VaR and CVaR per fund
  rolling_sharpe.csv          rolling 90-day Sharpe ratio for 5 funds (one per equity sub-category)
  cohort_analysis.csv         investors grouped by first-transaction year
  cohort_quarterly.csv        the same by first-transaction quarter, with later activity
  sip_continuity.csv          investors with 6+ SIPs: gaps between SIPs and an at-risk flag
  sector_hhi.csv              Herfindahl-Hirschman Index of sector weights per equity fund
  monte_carlo_projection.csv  bonus: 5-year bootstrap projection of Rs 1 lakh for 3 funds
                              (dashboard/prepare_dashboard_data.py runs the same simulation for all 40)
  efficient_frontier.csv      bonus: Markowitz frontier for the same 5 equity funds
  random_portfolios.csv       bonus: 5,000 random long-only portfolios of those funds
  optimal_portfolios.csv      bonus: max-Sharpe and min-volatility weights
  portfolio_summary.csv       bonus: return, volatility and Sharpe of each optimal portfolio

Conventions
- 252 trading days a year; risk-free rate 6.5% (as in Day 4).
- VaR and CVaR are daily, from the full NAV history (Jan 2022 to May 2026), and
  reported as returns (a VaR of -1.5% means a 1-in-20 day loses 1.5% or more).
- The rolling Sharpe follows the brief: mean / std * sqrt(252) over 90 days,
  using returns in excess of the daily risk-free rate.
- HHI = sum(w_i^2) with sector weights w_i as fractions (0-1). Above 0.25 is
  highly concentrated and 0.15-0.25 moderately concentrated (US DoJ bands).

Run: python scripts/advanced_analytics.py
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
PERF = ROOT / "reports" / "performance"
OUT = ROOT / "reports" / "advanced"

TRADING_DAYS = 252
RISK_FREE = 0.065
RF_DAILY = (1 + RISK_FREE) ** (1 / TRADING_DAYS) - 1
CONFIDENCE = 0.95
ROLL_WINDOW = 90
SIP_MIN_COUNT = 6
SIP_GAP_LIMIT_DAYS = 35
SEED = 42


def load():
    """Return fund master (+ risk grade), wide NAV, transactions, holdings and scorecard."""
    fund = pd.read_csv(DATA / "clean_fund_master.csv", dtype={"amfi_code": str})
    perf = pd.read_csv(DATA / "clean_performance.csv", dtype={"amfi_code": str})
    fund = fund.merge(perf[["amfi_code", "risk_grade", "aum_crore"]], on="amfi_code")
    nav = pd.read_csv(DATA / "clean_nav.csv", dtype={"amfi_code": str}, parse_dates=["date"])
    nav_wide = nav.pivot(index="date", columns="amfi_code", values="nav").sort_index()
    tx = pd.read_csv(DATA / "clean_transactions.csv", dtype={"amfi_code": str}, parse_dates=["transaction_date"])
    hold = pd.read_csv(DATA / "clean_holdings.csv", dtype={"amfi_code": str})
    card = pd.read_csv(PERF / "fund_scorecard.csv", dtype={"amfi_code": str})
    return fund, nav_wide, tx, hold, card


def historical_var(returns, confidence=CONFIDENCE):
    """VaR = the (1 - confidence) percentile of daily returns (numpy percentile)."""
    return np.percentile(returns.dropna(), (1 - confidence) * 100)


def historical_cvar(returns, confidence=CONFIDENCE):
    """CVaR (expected shortfall) = mean of the returns at or below the VaR."""
    r = returns.dropna()
    return r[r <= historical_var(r, confidence)].mean()


def parametric_var(returns, z=-1.6449):
    """Normal-distribution VaR: mean + z * std, with z for 95%."""
    r = returns.dropna()
    return r.mean() + z * r.std()


def var_cvar_report(fund, rets):
    """Historical and parametric VaR/CVaR per fund, with rupee losses on Rs 1 lakh."""
    rows = []
    for code in rets.columns:
        r = rets[code].dropna()
        var, cvar = historical_var(r), historical_cvar(r)
        rows.append({"amfi_code": code, "n_days": len(r),
                     "var_95_daily_pct": var * 100, "cvar_95_daily_pct": cvar * 100,
                     "parametric_var_95_daily_pct": parametric_var(r) * 100,
                     "var_95_10day_pct": var * np.sqrt(10) * 100,   # square-root-of-time scaling
                     "worst_day_pct": r.min() * 100,
                     "breach_days": int((r <= var).sum()),
                     "var_95_loss_per_lakh_inr": -var * 100_000,
                     "cvar_95_loss_per_lakh_inr": -cvar * 100_000})
    out = fund[["amfi_code", "scheme_name", "category", "sub_category", "plan", "risk_grade"]].merge(pd.DataFrame(rows))
    out["var_rank_worst_first"] = out["var_95_daily_pct"].rank(method="min").astype(int)
    return out.sort_values("var_95_daily_pct")


def pick_rolling_funds(card):
    """The top-scoring fund in each of 5 equity sub-categories."""
    subs = ["Large Cap", "Mid Cap", "Small Cap", "Flexi Cap", "Large & Mid Cap"]
    return card[card["sub_category"].isin(subs)].sort_values("overall_rank").groupby("sub_category").head(1)


def rolling_sharpe(returns, window=ROLL_WINDOW):
    """rolling_sharpe = rolling mean / rolling std * sqrt(252) of excess daily returns."""
    excess = returns - RF_DAILY
    return excess.rolling(window).mean() / excess.rolling(window).std() * np.sqrt(TRADING_DAYS)


def cohort_tables(tx, fund):
    """Cohort summaries by first-transaction year and by first-transaction quarter."""
    tx = tx.merge(fund[["amfi_code", "category", "sub_category", "scheme_name"]], on="amfi_code")
    first = tx.groupby("investor_id")["transaction_date"].min()
    tx["cohort_year"] = tx["investor_id"].map(first.dt.year)
    tx["cohort_quarter"] = tx["investor_id"].map(first.dt.to_period("Q").astype(str))
    tx["invested_inr"] = tx["amount_inr"].where(tx["transaction_type"] != "Redemption", 0)
    tx["redeemed_inr"] = tx["amount_inr"].where(tx["transaction_type"] == "Redemption", 0)

    def summarise(g):
        """Summary statistics for one cohort."""
        sip = g[g["transaction_type"] == "SIP"]
        investors = g["investor_id"].nunique()
        by_sub = g.groupby("sub_category")["invested_inr"].sum()
        by_fund = g.groupby("scheme_name")["invested_inr"].sum()
        return pd.Series({
            "investors": investors,
            "transactions": len(g),
            "sip_txns": len(sip),
            "avg_sip_amount_inr": sip["amount_inr"].mean(),
            "total_invested_inr": g["invested_inr"].sum(),
            "total_redeemed_inr": g["redeemed_inr"].sum(),
            "net_invested_inr": g["invested_inr"].sum() - g["redeemed_inr"].sum(),
            "invested_per_investor_inr": g["invested_inr"].sum() / investors,
            "sip_share_of_invested_pct": sip["amount_inr"].sum() / g["invested_inr"].sum() * 100,
            "equity_share_of_invested_pct": g.loc[g["category"] == "Equity", "invested_inr"].sum() / g["invested_inr"].sum() * 100,
            "top_sub_category": by_sub.idxmax(),
            "top_sub_category_share_pct": by_sub.max() / by_sub.sum() * 100,
            "top_fund": by_fund.idxmax(),
            "t30_investor_pct": g.loc[g["city_tier"] == "T30", "investor_id"].nunique() / investors * 100,
            "most_common_age_group": g.drop_duplicates("investor_id")["age_group"].mode().iloc[0],
        })

    yearly = tx.groupby("cohort_year").apply(summarise, include_groups=False).reset_index()
    yearly["share_of_investors_pct"] = yearly["investors"] / yearly["investors"].sum() * 100

    quarterly = tx.groupby("cohort_quarter").apply(summarise, include_groups=False).reset_index()
    # Activity: share of each quarterly cohort that transacts again in each later quarter.
    tx["txn_quarter"] = tx["transaction_date"].dt.to_period("Q").astype(str)
    active = tx.groupby(["cohort_quarter", "txn_quarter"])["investor_id"].nunique().unstack()
    active = active.div(quarterly.set_index("cohort_quarter")["investors"], axis=0) * 100
    active.columns = [f"active_{c}_pct" for c in active.columns]
    quarterly = quarterly.merge(active.reset_index(), on="cohort_quarter")
    return yearly, quarterly


def sip_continuity(tx):
    """Gaps between consecutive SIPs for investors with 6+ SIP transactions."""
    sip = tx[tx["transaction_type"] == "SIP"].sort_values(["investor_id", "transaction_date"])
    counts = sip.groupby("investor_id").size()
    sip = sip[sip["investor_id"].isin(counts[counts >= SIP_MIN_COUNT].index)].copy()
    sip["gap_days"] = sip.groupby("investor_id")["transaction_date"].diff().dt.days
    out = sip.groupby("investor_id").agg(
        sip_count=("tx_id", "count"), first_sip=("transaction_date", "min"), last_sip=("transaction_date", "max"),
        funds=("amfi_code", "nunique"), total_sip_inr=("amount_inr", "sum"), avg_sip_inr=("amount_inr", "mean"),
        avg_gap_days=("gap_days", "mean"), median_gap_days=("gap_days", "median"), max_gap_days=("gap_days", "max"),
        gaps_over_35_days=("gap_days", lambda g: int((g > SIP_GAP_LIMIT_DAYS).sum())),
        state=("state", "first"), city_tier=("city_tier", "first"), age_group=("age_group", "first"))
    out["at_risk"] = out["avg_gap_days"] > SIP_GAP_LIMIT_DAYS
    out["status"] = np.where(out["at_risk"], "at-risk", "regular")
    return out.reset_index().sort_values("avg_gap_days", ascending=False)


def sector_hhi(hold, fund):
    """HHI of sector weights for every equity fund that has holdings."""
    eq = hold.merge(fund[["amfi_code", "scheme_name", "category", "sub_category", "plan"]], on="amfi_code")
    eq = eq[eq["category"] == "Equity"]
    sectors = eq.groupby(["amfi_code", "sector"])["weight_pct"].sum().reset_index()
    sectors["w"] = sectors["weight_pct"] / sectors.groupby("amfi_code")["weight_pct"].transform("sum")
    top = sectors.sort_values("w", ascending=False).groupby("amfi_code").head(1).set_index("amfi_code")
    stock_w = eq.groupby("amfi_code")["weight_pct"].apply(lambda w: ((w / w.sum()) ** 2).sum())
    out = sectors.groupby("amfi_code").agg(n_sectors=("sector", "count"), hhi=("w", lambda w: (w ** 2).sum()))
    out["hhi_points"] = out["hhi"] * 10_000
    out["effective_sectors"] = 1 / out["hhi"]
    out["top_sector"] = top["sector"]
    out["top_sector_weight_pct"] = top["w"] * 100
    out["n_stocks"] = eq.groupby("amfi_code").size()
    out["stock_hhi"] = stock_w
    out["concentration"] = pd.cut(out["hhi"], [0, 0.15, 0.25, 1], labels=["Low", "Moderate", "High"])
    meta = fund.set_index("amfi_code")[["scheme_name", "sub_category", "plan"]]
    return meta.join(out, how="inner").reset_index().sort_values("hhi", ascending=False)


def simulate_paths(returns, code, years=5, n_paths=5000):
    """Bootstrap paths of growth per Rs 1: daily returns sampled with replacement from the last 3 years.

    Each fund gets its own random generator seeded with (SEED, amfi_code), so a fund's paths are
    the same whichever other funds are simulated (the notebook and the dashboard agree).
    Returns an (n_paths, years * 252) array of cumulative growth factors.
    """
    rng = np.random.default_rng([SEED, int(code)])
    hist = returns.dropna().iloc[-3 * TRADING_DAYS:].to_numpy()
    draws = rng.choice(hist, size=(n_paths, years * TRADING_DAYS), replace=True)
    return np.cumprod(1 + draws, axis=1)


def summarise_years(code, growth, start_value=100_000):
    """5th/50th/95th percentile value, chance of a loss and median CAGR at each year end."""
    rows = []
    for year in range(1, growth.shape[1] // TRADING_DAYS + 1):
        vals = start_value * growth[:, year * TRADING_DAYS - 1]
        p5, p50, p95 = np.percentile(vals, [5, 50, 95])
        rows.append({"amfi_code": code, "year": year, "p5_value_inr": p5, "median_value_inr": p50,
                     "p95_value_inr": p95, "prob_loss_pct": (vals < start_value).mean() * 100,
                     "median_cagr_pct": ((p50 / start_value) ** (1 / year) - 1) * 100})
    return rows


def summarise_bands(code, growth, step_days=21):
    """Percentile bands of the growth of Rs 1 every `step_days` trading days (about monthly)."""
    rows = [{"amfi_code": code, "trading_day": 0, "years": 0.0, "p5": 1.0, "p25": 1.0, "p50": 1.0,
             "p75": 1.0, "p95": 1.0, "prob_loss_pct": 0.0}]
    for day in range(step_days, growth.shape[1] + 1, step_days):
        vals = growth[:, day - 1]
        p5, p25, p50, p75, p95 = np.percentile(vals, [5, 25, 50, 75, 95])
        rows.append({"amfi_code": code, "trading_day": day, "years": day / TRADING_DAYS, "p5": p5, "p25": p25,
                     "p50": p50, "p75": p75, "p95": p95, "prob_loss_pct": (vals < 1).mean() * 100})
    return rows


def monte_carlo(rets, codes, years=5, n_paths=5000, start_value=100_000):
    """Year-end projection of Rs 1 lakh for each fund (see simulate_paths)."""
    rows = []
    for code in codes:
        rows += summarise_years(code, simulate_paths(rets[code], code, years, n_paths), start_value)
    return pd.DataFrame(rows)


def asset_stats(rets, codes, lookback_years=3):
    """Annualised mean return, volatility and Sharpe of each fund over the lookback window (Markowitz inputs)."""
    r = rets[codes].iloc[-lookback_years * TRADING_DAYS:].dropna()
    ret, vol = r.mean() * TRADING_DAYS, r.std() * np.sqrt(TRADING_DAYS)
    return pd.DataFrame({"amfi_code": codes, "return_pct": ret.values * 100, "volatility_pct": vol.values * 100,
                         "sharpe_ratio": ((ret - RISK_FREE) / vol).values})


def markowitz(rets, codes, n_random=5000, lookback_years=3):
    """Random long-only portfolios plus the max-Sharpe and min-volatility portfolios (SLSQP).

    Inputs are the annualised mean and covariance of daily returns over the last `lookback_years`.
    Returns (random portfolios, frontier, weights, summary, pairwise correlations).
    """
    r = rets[codes].iloc[-lookback_years * TRADING_DAYS:].dropna()
    mu = r.mean().to_numpy() * TRADING_DAYS
    cov = r.cov().to_numpy() * TRADING_DAYS
    k = len(codes)

    def stats(w):
        """Annualised return, volatility and Sharpe of a weight vector."""
        ret, vol = w @ mu, np.sqrt(w @ cov @ w)
        return ret, vol, (ret - RISK_FREE) / vol

    rng = np.random.default_rng(SEED)
    w_rand = rng.dirichlet(np.ones(k), n_random)
    rand = pd.DataFrame([stats(w) for w in w_rand], columns=["return_pct", "volatility_pct", "sharpe_ratio"])
    rand[["return_pct", "volatility_pct"]] *= 100

    bounds, cons = [(0, 1)] * k, {"type": "eq", "fun": lambda w: w.sum() - 1}
    w0 = np.ones(k) / k
    w_sharpe = minimize(lambda w: -stats(w)[2], w0, bounds=bounds, constraints=cons).x
    w_minvol = minimize(lambda w: stats(w)[1], w0, bounds=bounds, constraints=cons).x
    # Efficient frontier: minimum volatility for each target return.
    frontier = []
    for target in np.linspace(stats(w_minvol)[0], mu.max(), 30):
        c = [cons, {"type": "eq", "fun": lambda w, t=target: w @ mu - t}]
        w = minimize(lambda w: stats(w)[1], w0, bounds=bounds, constraints=c).x
        frontier.append({"return_pct": target * 100, "volatility_pct": stats(w)[1] * 100})
    opt = pd.DataFrame({"amfi_code": codes, "max_sharpe_weight_pct": w_sharpe * 100,
                        "min_vol_weight_pct": w_minvol * 100, "equal_weight_pct": w0 * 100})
    summary = pd.DataFrame([dict(zip(["portfolio", "return_pct", "volatility_pct", "sharpe_ratio"],
                                     [name, s[0] * 100, s[1] * 100, s[2]]))
                            for name, s in [("max_sharpe", stats(w_sharpe)), ("min_volatility", stats(w_minvol)),
                                            ("equal_weight", stats(w0))]])
    corr = r.corr().where(~np.eye(k, dtype=bool)).stack()
    return rand, pd.DataFrame(frontier), opt, summary, corr


def compute_all(write=True):
    """Run every Day 6 analysis and return {file name: DataFrame}."""
    fund, nav_wide, tx, hold, card = load()
    rets = nav_wide.pct_change().iloc[1:]

    var = var_cvar_report(fund, rets)

    roll_funds = pick_rolling_funds(card)
    roll = rolling_sharpe(rets[roll_funds["amfi_code"].tolist()]).dropna(how="all")

    cohorts, cohorts_q = cohort_tables(tx, fund)
    sipc = sip_continuity(tx)
    hhi = sector_hhi(hold, fund)

    mc_codes = card[card["sub_category"].isin(["Large Cap", "Mid Cap", "Small Cap"])] \
        .sort_values("overall_rank").groupby("sub_category").head(1)["amfi_code"].tolist()
    mc = monte_carlo(rets, mc_codes).merge(fund[["amfi_code", "scheme_name"]], on="amfi_code")

    # The same 5 equity funds as the rolling Sharpe. A liquid fund is left out: its near-zero
    # volatility would take almost all of the max-Sharpe weight.
    mk_codes = roll_funds["amfi_code"].tolist()
    rand, frontier, opt, summary, corr = markowitz(rets, mk_codes)
    opt = opt.merge(fund[["amfi_code", "scheme_name", "sub_category"]], on="amfi_code")

    outputs = {
        "var_cvar_report.csv": var,
        "rolling_sharpe.csv": roll.rename_axis("date").reset_index(),
        "cohort_analysis.csv": cohorts,
        "cohort_quarterly.csv": cohorts_q,
        "sip_continuity.csv": sipc,
        "sector_hhi.csv": hhi,
        "monte_carlo_projection.csv": mc,
        "efficient_frontier.csv": frontier,
        "random_portfolios.csv": rand,
        "optimal_portfolios.csv": opt,
        "portfolio_summary.csv": summary,
    }
    if write:
        OUT.mkdir(parents=True, exist_ok=True)
        for name, df in outputs.items():
            out = df.copy()
            for col in out.select_dtypes(include="datetime").columns:
                out[col] = out[col].dt.strftime("%Y-%m-%d")
            out.round(4).to_csv(OUT / name, index=False)
        print(f"Wrote {len(outputs)} files to {OUT.relative_to(ROOT)}/")
    outputs["_rolling_funds"] = roll_funds
    outputs["_pair_correlations"] = corr
    return outputs


if __name__ == "__main__":
    res = compute_all()
    v = res["var_cvar_report.csv"]
    print("\nHighest daily 95% VaR (worst 5):")
    print(v[["scheme_name", "var_95_daily_pct", "cvar_95_daily_pct"]].head(5).round(2).to_string(index=False))
    s = res["sip_continuity.csv"]
    print(f"\nSIP continuity: {len(s)} investors with {SIP_MIN_COUNT}+ SIPs, {s['at_risk'].sum()} at-risk")
