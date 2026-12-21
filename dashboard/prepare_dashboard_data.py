"""Day 5: build the dashboard-ready tables used by Power BI and the Streamlit app.

Reads the cleaned data in data/processed/ and the Day 4 metrics in
reports/performance/, and writes flat, analysis-ready CSVs to dashboard/data/:

  fund_dim.csv            one row per scheme: master data + AUM, rating and risk grade (file 07)
  fund_scorecard.csv      computed Day 4 metrics per scheme (return, volatility, Sharpe, drawdown, score)
  nav_vs_benchmark.csv    daily NAV and the fund's own benchmark, both indexed to 100 at the first date
  industry_aum.csv        quarterly AUM per fund house, with market share
  sip_market.csv          monthly SIP inflow and accounts, with the Nifty 50 month-end close
  category_inflows.csv    monthly net inflow per category, with Indian fiscal year
  folio_count.csv         industry folios by asset class
  transactions.csv        investor transactions joined to fund names and categories
  kpi_summary.csv         the headline KPI values shown on the cards
  monte_carlo_bands.csv   Monte Carlo growth of Rs 1 per fund, percentile bands about monthly for 5 years
  monte_carlo_summary.csv year-end values of Rs 1 lakh per fund (same simulation as reports/advanced/)

Every table keeps units in its column names. Power BI can import the whole
folder (Get Data > Folder or Text/CSV), see dashboard/POWERBI_SPEC.md.

Run: python dashboard/prepare_dashboard_data.py
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
PERF = ROOT / "reports" / "performance"
OUT = ROOT / "dashboard" / "data"

sys.path.insert(0, str(ROOT / "scripts"))
from compute_metrics import BENCHMARK_MAP  # noqa: E402
import advanced_analytics  # noqa: E402


def short_name(name):
    """Shorten a scheme name for chart labels, e.g. 'SBI Bluechip (Reg)'."""
    for long, tag in [(" - Regular Plan - Growth", " (Reg)"), (" - Direct Plan - Growth", " (Dir)"),
                      (" - Regular - Growth", " (Reg)"), (" - Direct - Growth", " (Dir)")]:
        name = name.replace(long, tag)
    return name.replace(" Fund", "")


def fiscal_year(dates):
    """Indian fiscal year label: Apr 2024 - Mar 2025 -> 'FY25'."""
    year = dates.dt.year + (dates.dt.month >= 4).astype(int)
    return "FY" + (year % 100).astype(str).str.zfill(2)


def build_tables():
    """Return a dict of {file name: DataFrame} for every dashboard table."""
    fund = pd.read_csv(DATA / "clean_fund_master.csv", dtype={"amfi_code": str})
    perf = pd.read_csv(DATA / "clean_performance.csv", dtype={"amfi_code": str})
    nav = pd.read_csv(DATA / "clean_nav.csv", dtype={"amfi_code": str}, parse_dates=["date"])
    bench = pd.read_csv(DATA / "clean_benchmarks.csv", parse_dates=["date"])
    aum = pd.read_csv(DATA / "clean_aum.csv", parse_dates=["date"])
    sip = pd.read_csv(DATA / "clean_sip_inflows.csv", parse_dates=["month_start"])
    cat = pd.read_csv(DATA / "clean_category_inflows.csv", parse_dates=["month_start"])
    folio = pd.read_csv(DATA / "clean_folio_count.csv", parse_dates=["month_start"])
    tx = pd.read_csv(DATA / "clean_transactions.csv", dtype={"amfi_code": str}, parse_dates=["transaction_date"])
    card = pd.read_csv(PERF / "fund_scorecard.csv", dtype={"amfi_code": str})
    rets = pd.read_csv(PERF / "returns_computed.csv", dtype={"amfi_code": str})
    cagr = pd.read_csv(PERF / "cagr_report.csv", dtype={"amfi_code": str})

    # File 07 is used only for AUM, rating and risk grade (its return metrics
    # do not match the NAV history, see the Day 4 notebook).
    fund_dim = fund.merge(perf[["amfi_code", "aum_crore", "morningstar_rating", "risk_grade"]], on="amfi_code")
    fund_dim["short_name"] = fund_dim["scheme_name"].map(short_name)
    fund_dim["benchmark_index"] = fund_dim["benchmark"].map(BENCHMARK_MAP)

    scorecard = card.merge(rets[["amfi_code", "volatility_3yr_pct", "annualised_return_pct"]], on="amfi_code") \
                    .merge(cagr[["amfi_code", "cagr_1yr_pct", "cagr_since_start_pct"]], on="amfi_code") \
                    .merge(fund_dim[["amfi_code", "short_name", "aum_crore", "morningstar_rating", "risk_grade"]],
                           on="amfi_code")
    scorecard = scorecard.rename(columns={"return_3yr_pct": "cagr_3yr_pct", "score": "score_0_100"})

    # NAV vs own benchmark, both rebased to 100 on the first common date.
    bench_wide = bench.pivot(index="date", columns="index_name", values="close_value")
    parts = []
    for row in fund_dim.itertuples():
        f = nav.loc[nav["amfi_code"] == row.amfi_code, ["date", "nav"]].set_index("date")
        f["benchmark_close"] = bench_wide[row.benchmark_index].reindex(f.index).ffill()
        f = f.dropna()
        f["nav_indexed"] = f["nav"] / f["nav"].iloc[0] * 100
        f["benchmark_indexed"] = f["benchmark_close"] / f["benchmark_close"].iloc[0] * 100
        f["amfi_code"] = row.amfi_code
        f["benchmark_index"] = row.benchmark_index
        parts.append(f.reset_index())
    nav_bench = pd.concat(parts)[["amfi_code", "date", "nav", "nav_indexed", "benchmark_index",
                                  "benchmark_close", "benchmark_indexed"]]

    industry = aum.copy()
    industry["market_share_pct"] = industry["aum_lakh_crore"] / industry.groupby("date")["aum_lakh_crore"].transform("sum") * 100

    nifty = bench_wide["NIFTY50"].resample("MS").last()   # month-end close, keyed by month start
    sip_market = sip.merge(nifty.rename("nifty50_close").reset_index().rename(columns={"date": "month_start"}),
                           on="month_start", how="left")
    sip_market["sip_inflow_indexed"] = sip_market["sip_inflow_crore"] / sip_market["sip_inflow_crore"].iloc[0] * 100
    sip_market["nifty50_indexed"] = sip_market["nifty50_close"] / sip_market["nifty50_close"].iloc[0] * 100

    cat["fiscal_year"] = fiscal_year(cat["month_start"])

    tx = tx.merge(fund_dim[["amfi_code", "short_name", "fund_house", "category", "sub_category", "plan"]], on="amfi_code")
    tx["signed_amount_inr"] = tx["amount_inr"].where(tx["transaction_type"] != "Redemption", -tx["amount_inr"])

    last_aum = industry[industry["date"] == industry["date"].max()]
    dec24 = sip.loc[sip["month_start"] == "2024-12-01", "active_sip_accounts_crore"].iloc[0]
    last_sip = sip.iloc[-1]
    kpis = pd.DataFrame([
        {"kpi": "Total AUM (10 fund houses)", "value": last_aum["aum_lakh_crore"].sum(), "unit": "lakh crore INR",
         "as_of": last_aum["date"].max().date()},
        {"kpi": "Monthly SIP inflow", "value": last_sip["sip_inflow_crore"], "unit": "crore INR",
         "as_of": last_sip["month_start"].date()},
        {"kpi": "Industry folios", "value": folio["total_folios_crore"].iloc[-1], "unit": "crore",
         "as_of": folio["month_start"].iloc[-1].date()},
        {"kpi": "Schemes (10 fund houses)", "value": last_aum["num_schemes"].sum(), "unit": "schemes",
         "as_of": last_aum["date"].max().date()},
        {"kpi": "Active SIP accounts YoY growth", "value": round((last_sip["active_sip_accounts_crore"] / dec24 - 1) * 100, 2),
         "unit": "pct", "as_of": last_sip["month_start"].date()},
    ])

    # Monte Carlo for every fund: 5,000 bootstrap paths over 5 years (see advanced_analytics.simulate_paths).
    rets = nav.pivot(index="date", columns="amfi_code", values="nav").sort_index().pct_change().iloc[1:]
    bands, years = [], []
    for code in fund_dim["amfi_code"]:
        growth = advanced_analytics.simulate_paths(rets[code], code)
        bands += advanced_analytics.summarise_bands(code, growth)
        years += advanced_analytics.summarise_years(code, growth)
    mc_bands, mc_years = pd.DataFrame(bands), pd.DataFrame(years)

    return {
        "fund_dim.csv": fund_dim,
        "fund_scorecard.csv": scorecard,
        "nav_vs_benchmark.csv": nav_bench,
        "industry_aum.csv": industry,
        "sip_market.csv": sip_market,
        "category_inflows.csv": cat,
        "folio_count.csv": folio,
        "transactions.csv": tx,
        "kpi_summary.csv": kpis,
        "monte_carlo_bands.csv": mc_bands,
        "monte_carlo_summary.csv": mc_years,
    }


def main():
    """Build every table and write it to dashboard/data/."""
    OUT.mkdir(parents=True, exist_ok=True)
    tables = build_tables()
    for name, df in tables.items():
        out = df.copy()
        for col in out.select_dtypes(include="datetime").columns:
            out[col] = out[col].dt.strftime("%Y-%m-%d")
        out.round(6 if name.startswith("monte_carlo") else 4).to_csv(OUT / name, index=False)   # MC values scale with the amount
        print(f"{name:24s} {len(df):>6} rows")
    print(f"Wrote {len(tables)} files to {OUT.relative_to(ROOT)}/")


if __name__ == "__main__":
    main()
