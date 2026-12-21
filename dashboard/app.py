"""Day 5: Bluestock MF Analytics dashboard (Streamlit version of the 4 Power BI pages, plus Projections and Portfolio Optimiser).

Pages
  1. Industry Overview       KPI cards, industry AUM trend, AUM by fund house
  2. Fund Performance        return vs risk scatter, sortable scorecard, drill-through to NAV vs benchmark
  3. Investor Analytics      amount by state, transaction mix, avg SIP by age, monthly volume
  4. SIP & Market Trends     SIP inflow vs Nifty 50, category inflow heatmap, top categories FY25
  5. Projections             Monte Carlo fan chart for one fund and its sub-category peers (bonus)
  6. Portfolio Optimiser     Markowitz efficient frontier, optimal weights and correlations for chosen funds (bonus)

Every page has at least two slicers in the sidebar. The data comes from the
tables in dashboard/data/ (built by prepare_dashboard_data.py, which this app
runs itself if the folder is missing).

Run: streamlit run dashboard/app.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR.parent / "scripts"))
import advanced_analytics as aa  # noqa: E402
DATA = APP_DIR / "data"

SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
BLUES = ["#eaf2fc", "#b9d4f5", "#7fb0ec", "#428ae0", "#1f63b8", "#123f78"]
INK, INK_2, GRID = "#191919", "#666666", "#ebebeb"
CAVEAT = ("Simulated dataset: fund NAVs are uncorrelated with each other and with every benchmark, "
          "so beta and alpha are not meaningful. Fund metrics are computed from the NAV history (Day 4).")

px.defaults.color_discrete_sequence = SERIES

st.set_page_config(page_title="Bluestock MF Analytics", page_icon="📈", layout="wide")


# ---------- data ----------

@st.cache_data
def load():
    """Load every dashboard table, building them first if needed."""
    if not (DATA / "kpi_summary.csv").exists():
        sys.path.insert(0, str(APP_DIR))
        import prepare_dashboard_data
        prepare_dashboard_data.main()
    dates = {"nav_vs_benchmark.csv": ["date"], "industry_aum.csv": ["date"], "sip_market.csv": ["month_start"],
             "category_inflows.csv": ["month_start"], "folio_count.csv": ["month_start"],
             "transactions.csv": ["transaction_date"]}
    return {p.name: pd.read_csv(p, dtype={"amfi_code": str}, parse_dates=dates.get(p.name, False))
            for p in DATA.glob("*.csv")}


def style(fig, height=340):
    """Shared Plotly styling: white background, recessive grid, left-aligned title."""
    fig.update_layout(template="plotly_white", height=height, margin=dict(l=10, r=30, t=75, b=10),
                      font=dict(color=INK, size=12), title=dict(x=0, y=0.98, yanchor="top", font_size=14),
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, title=None),
                      colorway=SERIES)
    fig.update_traces(cliponaxis=False, selector=dict(type="bar"))
    fig.update_xaxes(showgrid=False, linecolor="#bbbbbb", title_font_color=INK_2)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, title_font_color=INK_2)
    return fig


def pad_x(fig, values, left=0.25, right=0.18):
    """Widen a horizontal bar chart's x-range so the outside labels fit."""
    lo, hi = min(values.min(), 0), max(values.max(), 0)
    span = hi - lo
    fig.update_xaxes(range=[lo - span * left if lo < 0 else 0, hi + span * right])
    return fig


def header(title, subtitle):
    """Page title block with the Bluestock label."""
    st.markdown(f"<div style='border-left:6px solid {SERIES[0]};padding-left:12px'>"
                f"<span style='color:{SERIES[0]};font-weight:700;letter-spacing:1px'>BLUESTOCK FINTECH · MF ANALYTICS</span>"
                f"<h2 style='margin:0'>{title}</h2><span style='color:{INK_2}'>{subtitle}</span></div>",
                unsafe_allow_html=True)
    st.write("")


def multiselect_all(label, options, key):
    """Sidebar multiselect where an empty selection means 'all'."""
    chosen = st.sidebar.multiselect(label, options, key=key, placeholder="All")
    return chosen or list(options)


# ---------- page 1 ----------

def industry_overview():
    """Page 1: KPI cards, industry AUM trend, AUM by fund house and folios."""
    d = load()
    aum, sip, folio = d["industry_aum.csv"], d["sip_market.csv"], d["folio_count.csv"]
    header("Industry Overview", "AUM, SIP flows and folios for the 10 fund houses in the dataset (Jan 2022 to Dec 2025)")

    houses = multiselect_all("Fund house", sorted(aum["fund_house"].unique()), "p1_house")
    years = sorted(aum["date"].dt.year.unique())
    y0, y1 = st.sidebar.select_slider("Year range", options=years, value=(years[0], years[-1]), key="p1_year")

    a = aum[aum["fund_house"].isin(houses) & aum["date"].dt.year.between(y0, y1)]
    s = sip[sip["month_start"].dt.year.between(y0, y1)]
    f = folio[folio["month_start"].dt.year.between(y0, y1)]
    last = a[a["date"] == a["date"].max()]
    first = a[a["date"] == a["date"].min()]

    c = st.columns(4)
    c[0].metric("Total AUM", f"₹{last['aum_lakh_crore'].sum():.2f} L Cr",
                f"{(last['aum_lakh_crore'].sum() / first['aum_lakh_crore'].sum() - 1) * 100:+.1f}% since {first['date'].max():%b %Y}",
                border=True)
    c[1].metric("Monthly SIP inflow", f"₹{s['sip_inflow_crore'].iloc[-1]:,.0f} Cr",
                f"{s['yoy_growth_pct'].iloc[-1]:+.1f}% YoY" if pd.notna(s['yoy_growth_pct'].iloc[-1]) else None, border=True)
    c[2].metric("Folios", f"{f['total_folios_crore'].iloc[-1]:.2f} Cr",
                f"{(f['total_folios_crore'].iloc[-1] / f['total_folios_crore'].iloc[0] - 1) * 100:+.1f}% in range", border=True)
    c[3].metric("Schemes", f"{last['num_schemes'].sum():,}", f"{len(houses)} fund houses", delta_color="off", delta_arrow="off", border=True)
    st.caption(f"Values as of {last['date'].max():%d %b %Y} (AUM, schemes) and {s['month_start'].iloc[-1]:%b %Y} "
               "(SIP, folios). The brief's ₹81 L Cr and 1,908 schemes are whole-industry figures; this dataset holds the top 10 AMCs.")

    left, right = st.columns([3, 2])
    trend = a.groupby("date", as_index=False)["aum_lakh_crore"].sum()
    fig = px.area(trend, x="date", y="aum_lakh_crore", markers=True, title="Industry AUM (₹ lakh crore)",
                  labels={"date": "", "aum_lakh_crore": "AUM (₹ L Cr)"})
    fig.update_traces(line_color=SERIES[0], fillcolor="rgba(37,125,224,0.12)")
    left.plotly_chart(style(fig), width="stretch")

    top = last.nlargest(10, "aum_lakh_crore").sort_values("aum_lakh_crore")
    fig = px.bar(top, x="aum_lakh_crore", y="fund_house", orientation="h", text="aum_lakh_crore",
                 title=f"AUM by fund house, {last['date'].max():%b %Y}", labels={"aum_lakh_crore": "AUM (₹ L Cr)", "fund_house": ""},
                 hover_data={"market_share_pct": ":.1f", "num_schemes": True})
    fig.update_traces(marker_color=SERIES[0], texttemplate="%{text:.2f}", textposition="outside")
    right.plotly_chart(pad_x(style(fig), top["aum_lakh_crore"]), width="stretch")

    fol = f.melt(id_vars="month_start", value_vars=["equity_folios_crore", "debt_folios_crore",
                                                    "hybrid_folios_crore", "others_folios_crore"],
                 var_name="asset_class", value_name="folios_crore")
    fol["asset_class"] = fol["asset_class"].str.replace("_folios_crore", "").str.title()
    fig = px.bar(fol, x="month_start", y="folios_crore", color="asset_class", title="Folios by asset class (crore)",
                 labels={"month_start": "", "folios_crore": "Folios (Cr)"})
    st.plotly_chart(style(fig, 300), width="stretch")


# ---------- page 2 ----------

def fund_performance():
    """Page 2: return vs risk, Sharpe by sub-category, scorecard and NAV drill-through."""
    d = load()
    card, navb = d["fund_scorecard.csv"], d["nav_vs_benchmark.csv"]
    header("Fund Performance", "Computed 3-year metrics for the 40 schemes (window 29 May 2023 to 29 May 2026)")

    house = multiselect_all("Fund house", sorted(card["fund_house"].unique()), "p2_house")
    cats = multiselect_all("Category", sorted(card["category"].unique()), "p2_cat")
    subs = multiselect_all("Sub-category", sorted(card.loc[card["category"].isin(cats), "sub_category"].unique()), "p2_sub")
    plans = st.sidebar.segmented_control("Plan", ["Regular", "Direct"], selection_mode="multi",
                                         default=["Regular", "Direct"], key="p2_plan") or ["Regular", "Direct"]

    c = card[card["fund_house"].isin(house) & card["category"].isin(cats) & card["sub_category"].isin(subs)
             & card["plan"].isin(plans)].sort_values("overall_rank")
    if c.empty:
        st.warning("No funds match the slicers.")
        return

    k = st.columns(4)
    best = c.iloc[0]
    k[0].metric("Funds selected", len(c), border=True)
    k[1].metric("Median 3Y CAGR", f"{c['cagr_3yr_pct'].median():.1f}%", border=True)
    k[2].metric("Median Sharpe", f"{c['sharpe_ratio'].median():.2f}", border=True)
    k[3].metric("Top score", f"{best['score_0_100']:.1f}", best["short_name"], delta_color="off", delta_arrow="off", border=True)

    left, right = st.columns([3, 2])
    fig = px.scatter(c, x="cagr_3yr_pct", y="volatility_3yr_pct", size="aum_crore", color="category",
                     color_discrete_sequence=SERIES[:3], hover_name="short_name", size_max=40,
                     hover_data={"sharpe_ratio": ":.2f", "aum_crore": ":,", "category": False},
                     title="Return vs risk (bubble size = AUM ₹ Cr)",
                     labels={"cagr_3yr_pct": "3-year CAGR (%)", "volatility_3yr_pct": "Volatility, annualised (%)"},
                     category_orders={"category": ["Equity", "Debt", "Hybrid"]})
    left.plotly_chart(style(fig, 380), width="stretch")

    by_sub = c.groupby("sub_category", as_index=False)["sharpe_ratio"].median().sort_values("sharpe_ratio")
    fig = px.bar(by_sub, x="sharpe_ratio", y="sub_category", orientation="h", title="Median Sharpe by sub-category",
                 labels={"sharpe_ratio": "Sharpe (Rf 6.5%)", "sub_category": ""}, text="sharpe_ratio")
    fig.update_traces(marker_color=[SERIES[0] if v >= 0 else SERIES[7] for v in by_sub["sharpe_ratio"]],
                      texttemplate="%{text:.2f}", textposition="outside")
    right.plotly_chart(pad_x(style(fig, 380), by_sub["sharpe_ratio"]), width="stretch")

    st.markdown("**Fund scorecard**: click a row to drill through to its NAV vs benchmark chart.")
    cols = {"overall_rank": "Rank", "short_name": "Fund", "sub_category": "Sub-category", "plan": "Plan",
            "cagr_3yr_pct": "3Y CAGR %", "volatility_3yr_pct": "Volatility %", "sharpe_ratio": "Sharpe",
            "max_drawdown_pct": "Max DD %", "expense_ratio_pct": "Expense %", "aum_crore": "AUM ₹ Cr",
            "risk_grade": "Risk grade", "score_0_100": "Score"}
    table = c[list(cols)].rename(columns=cols).reset_index(drop=True)
    event = st.dataframe(table, hide_index=True, width="stretch", height=300,
                         on_select="rerun", selection_mode="single-row",
                         column_config={"Score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f"),
                                        "3Y CAGR %": st.column_config.NumberColumn(format="%.1f"),
                                        "Volatility %": st.column_config.NumberColumn(format="%.1f"),
                                        "Sharpe": st.column_config.NumberColumn(format="%.2f"),
                                        "Max DD %": st.column_config.NumberColumn(format="%.1f")})
    rows = event.selection.rows if event and event.selection else []
    pick = c.iloc[rows[0]] if rows else best

    sel = navb[navb["amfi_code"] == pick["amfi_code"]]
    fig = go.Figure()
    fig.add_scatter(x=sel["date"], y=sel["nav_indexed"], name=pick["short_name"], line_color=SERIES[0])
    fig.add_scatter(x=sel["date"], y=sel["benchmark_indexed"], name=sel["benchmark_index"].iloc[0], line_color="#9a9a9a")
    fig.update_layout(title=f"Drill-through: {pick['short_name']} vs {sel['benchmark_index'].iloc[0]} (indexed, Jan 2022 = 100)",
                      yaxis_title="Index (start = 100)")
    st.plotly_chart(style(fig, 360), width="stretch")
    st.caption(CAVEAT)


# ---------- page 3 ----------

def investor_analytics():
    """Page 3: amounts by state, transaction mix, SIP by age and monthly volume."""
    d = load()
    tx = d["transactions.csv"]
    header("Investor Analytics", f"{len(tx):,} transactions by {tx['investor_id'].nunique():,} investors, Jan 2024 to May 2025")

    states = multiselect_all("State", sorted(tx["state"].unique()), "p3_state")
    ages = multiselect_all("Age group", sorted(tx["age_group"].unique()), "p3_age")
    tiers = st.sidebar.segmented_control("City tier", ["T30", "B30"], selection_mode="multi",
                                         default=["T30", "B30"], key="p3_tier") or ["T30", "B30"]
    types = multiselect_all("Transaction type", ["SIP", "Lumpsum", "Redemption"], "p3_type")

    t = tx[tx["state"].isin(states) & tx["age_group"].isin(ages) & tx["city_tier"].isin(tiers)
           & tx["transaction_type"].isin(types)]
    if t.empty:
        st.warning("No transactions match the slicers.")
        return

    k = st.columns(4)
    k[0].metric("Investors", f"{t['investor_id'].nunique():,}", border=True)
    k[1].metric("Transactions", f"{len(t):,}", border=True)
    k[2].metric("Gross amount", f"₹{t['amount_inr'].sum() / 1e7:,.1f} Cr", border=True)
    sips = t[t["transaction_type"] == "SIP"]
    k[3].metric("Avg SIP amount", f"₹{sips['amount_inr'].mean():,.0f}" if len(sips) else "n/a", border=True)

    left, right = st.columns([3, 2])
    by_state = t.groupby("state", as_index=False)["amount_inr"].sum().sort_values("amount_inr")
    by_state["amount_crore"] = by_state["amount_inr"] / 1e7
    fig = px.bar(by_state, x="amount_crore", y="state", orientation="h", text="amount_crore",
                 title="Transaction amount by state (₹ crore)", labels={"amount_crore": "₹ Cr", "state": ""})
    fig.update_traces(marker_color=SERIES[0], texttemplate="%{text:.1f}", textposition="outside")
    left.plotly_chart(pad_x(style(fig, 380), by_state["amount_crore"]), width="stretch")

    mix = t["transaction_type"].value_counts().reindex(["SIP", "Lumpsum", "Redemption"]).dropna().reset_index()
    fig = px.pie(mix, names="transaction_type", values="count", hole=0.55, title="Transaction mix (count)",
                 color="transaction_type", color_discrete_map={"SIP": SERIES[0], "Lumpsum": SERIES[1], "Redemption": SERIES[7]})
    fig.update_traces(textinfo="label+percent", sort=False)
    right.plotly_chart(style(fig, 380).update_layout(showlegend=False), width="stretch")

    left, right = st.columns(2)
    if len(sips):
        age = sips.groupby("age_group", as_index=False)["amount_inr"].mean()
        fig = px.bar(age, x="age_group", y="amount_inr", text="amount_inr", title="Average SIP amount by age group (₹)",
                     labels={"age_group": "", "amount_inr": "Avg SIP (₹)"})
        fig.update_traces(marker_color=SERIES[0], texttemplate="₹%{text:,.0f}", textposition="outside")
        left.plotly_chart(style(fig), width="stretch")
    monthly = t.groupby(["txn_month", "transaction_type"], as_index=False).size()
    fig = px.line(monthly, x="txn_month", y="size", color="transaction_type", markers=True,
                  title="Monthly transaction volume (count)", labels={"txn_month": "", "size": "Transactions"},
                  color_discrete_map={"SIP": SERIES[0], "Lumpsum": SERIES[1], "Redemption": SERIES[7]})
    right.plotly_chart(style(fig), width="stretch")
    st.caption("Transactions run from Jan 2024 to May 2025. Each investor has one state, age group and city tier, "
               "so the demographic slicers filter whole investors.")


# ---------- page 4 ----------

def sip_market_trends():
    """Page 4: SIP inflow vs Nifty 50, category inflow heatmap and top categories in FY25."""
    d = load()
    sip, cat = d["sip_market.csv"], d["category_inflows.csv"]
    header("SIP & Market Trends", "Monthly SIP inflows against the Nifty 50, and category flows for FY25 (Apr 2024 to Mar 2025)")

    years = sorted(sip["month_start"].dt.year.unique())
    y0, y1 = st.sidebar.select_slider("Year range (SIP chart)", options=years, value=(years[0], years[-1]), key="p4_year")
    cats = multiselect_all("Category (heatmap)", sorted(cat["category"].unique()), "p4_cat")
    view = st.sidebar.radio("SIP vs Nifty view", ["Indexed (start = 100)", "Two aligned panels"], key="p4_view")

    s = sip[sip["month_start"].dt.year.between(y0, y1)].copy()
    dec = sip.set_index("month_start")["active_sip_accounts_crore"]
    k = st.columns(4)
    k[0].metric("SIP inflow, latest month", f"₹{s['sip_inflow_crore'].iloc[-1]:,.0f} Cr", border=True)
    k[1].metric("SIP inflow growth in range", f"{(s['sip_inflow_crore'].iloc[-1] / s['sip_inflow_crore'].iloc[0] - 1) * 100:+.1f}%",
                border=True)
    k[2].metric("Active SIP accounts", f"{dec.iloc[-1]:.2f} Cr",
                f"{(dec.iloc[-1] / dec.loc['2024-12-01'] - 1) * 100:+.1f}% YoY (Dec 2025)", border=True)
    k[3].metric("Nifty 50 in range", f"{(s['nifty50_close'].iloc[-1] / s['nifty50_close'].iloc[0] - 1) * 100:+.1f}%", border=True)

    if view.startswith("Indexed"):
        s["sip_idx"] = s["sip_inflow_crore"] / s["sip_inflow_crore"].iloc[0] * 100
        s["nifty_idx"] = s["nifty50_close"] / s["nifty50_close"].iloc[0] * 100
        fig = go.Figure()
        fig.add_bar(x=s["month_start"], y=s["sip_idx"], name="SIP inflow", marker_color="rgba(37,125,224,0.55)")
        fig.add_scatter(x=s["month_start"], y=s["nifty_idx"], name="Nifty 50 (month-end)", line_color=SERIES[1])
        fig.update_layout(title=f"SIP inflow vs Nifty 50, indexed to {s['month_start'].iloc[0]:%b %Y} = 100", yaxis_title="Index")
        st.plotly_chart(style(fig, 360), width="stretch")
    else:
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08,
                            subplot_titles=("SIP inflow (₹ crore)", "Nifty 50 month-end close"))
        fig.add_bar(x=s["month_start"], y=s["sip_inflow_crore"], marker_color=SERIES[0], name="SIP inflow", row=1, col=1)
        fig.add_scatter(x=s["month_start"], y=s["nifty50_close"], line_color=SERIES[1], name="Nifty 50", row=2, col=1)
        st.plotly_chart(style(fig, 420).update_layout(showlegend=False), width="stretch")
    st.caption("The brief asks for a dual-axis chart. It is replaced here by an indexed chart (or two aligned panels) "
               "because two independent y-axes let the axis ranges, not the data, decide how closely the lines appear to move together.")

    c = cat[cat["category"].isin(cats)]
    left, right = st.columns([3, 2])
    heat = c.pivot(index="category", columns="month", values="net_inflow_crore")
    heat = heat.loc[heat.sum(axis=1).sort_values(ascending=False).index]
    if heat.min().min() >= 0:   # all inflows: sequential blue ramp
        scale, zmin, zmax = BLUES, 0, heat.max().max()
    else:                         # some outflows: blue-red diverging with a grey midpoint
        lim = heat.abs().max().max()
        scale, zmin, zmax = [[0, SERIES[7]], [0.5, "#f2f2f2"], [1, SERIES[0]]], -lim, lim
    fig = px.imshow(heat, color_continuous_scale=scale, zmin=zmin, zmax=zmax, aspect="auto", text_auto=",.0f",
                    title="Net inflow by category and month (₹ crore)", labels={"color": "₹ Cr", "x": "", "y": ""})
    left.plotly_chart(style(fig, 420), width="stretch")

    fy = c[c["fiscal_year"] == "FY25"].groupby("category", as_index=False)["net_inflow_crore"].sum()
    top5 = fy.nlargest(5, "net_inflow_crore").sort_values("net_inflow_crore")
    fig = px.bar(top5, x="net_inflow_crore", y="category", orientation="h", text="net_inflow_crore",
                 title="Top 5 categories by net inflow, FY25 (₹ crore)", labels={"net_inflow_crore": "₹ Cr", "category": ""})
    fig.update_traces(marker_color=SERIES[0], texttemplate="%{text:,.0f}", textposition="outside")
    right.plotly_chart(pad_x(style(fig, 420), top5["net_inflow_crore"]), width="stretch")


# ---------- page 5 ----------

def projections():
    """Page 5: Monte Carlo projection of an investment in one fund, with a peer comparison."""
    d = load()
    card, bands, summary = d["fund_scorecard.csv"], d["monte_carlo_bands.csv"], d["monte_carlo_summary.csv"]
    header("Projections", "Monte Carlo: 5,000 bootstrap paths per fund, built from its last 3 years of daily returns")

    subs = sorted(card["sub_category"].unique())
    sub = st.sidebar.selectbox("Sub-category", subs, index=subs.index("Large Cap"), key="p5_sub")
    peers = card[card["sub_category"] == sub].sort_values("overall_rank")
    names = dict(zip(peers["short_name"], peers["amfi_code"]))
    fund_name = st.sidebar.selectbox("Fund", list(names), key="p5_fund")
    amount = st.sidebar.number_input("Investment (₹)", min_value=1_000, max_value=10_000_000, value=100_000,
                                     step=10_000, key="p5_amount")
    horizon = st.sidebar.select_slider("Horizon (years)", options=[1, 2, 3, 4, 5], value=5, key="p5_years")
    code = names[fund_name]

    b = bands[(bands["amfi_code"] == code) & (bands["years"] <= horizon + 1e-9)].copy()
    for col in ["p5", "p25", "p50", "p75", "p95"]:
        b[col] *= amount
    end = b.iloc[-1]
    cagr = ((end["p50"] / amount) ** (1 / horizon) - 1) * 100

    k = st.columns(4)
    k[0].metric(f"Median value after {horizon} yr", f"₹{end['p50']:,.0f}", f"{(end['p50'] / amount - 1) * 100:+.0f}%",
                border=True)
    k[1].metric("Likely range (5th-95th pct)", f"₹{end['p5'] / 1e5:,.1f}L – ₹{end['p95'] / 1e5:,.1f}L", border=True)
    k[2].metric("Chance of a loss", f"{end['prob_loss_pct']:.1f}%", border=True)
    k[3].metric("Median CAGR", f"{cagr:.1f}%", border=True)

    x = b["years"]
    fig = go.Figure()
    fig.add_scatter(x=x, y=b["p95"], line=dict(width=0), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=x, y=b["p5"], fill="tonexty", fillcolor="rgba(37,125,224,0.12)", line=dict(width=0),
                    name="5th-95th percentile")
    fig.add_scatter(x=x, y=b["p75"], line=dict(width=0), showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=x, y=b["p25"], fill="tonexty", fillcolor="rgba(37,125,224,0.30)", line=dict(width=0),
                    name="25th-75th percentile")
    fig.add_scatter(x=x, y=b["p50"], line=dict(color=SERIES[0], width=2.5), name="Median")
    fig.add_hline(y=amount, line=dict(color=INK_2, dash="dot", width=1),
                  annotation_text=f"Invested ₹{amount:,.0f}", annotation_position="bottom right")
    for col, label in [("p95", "95th"), ("p50", "median"), ("p5", "5th")]:
        fig.add_annotation(x=end["years"], y=end[col], text=f" {label}: ₹{end[col]:,.0f}", showarrow=False,
                           xanchor="left", font=dict(size=11, color=SERIES[0] if col == "p50" else INK_2))
    fig.update_layout(title=f"{fund_name}: projected value of ₹{amount:,.0f}", xaxis_title="Years",
                      yaxis_title="Value (₹)", hovermode="x unified")
    fig.update_xaxes(range=[0, horizon * 1.22], dtick=1)
    left, right = st.columns([3, 2])
    left.plotly_chart(style(fig, 420), width="stretch")

    peer = summary[(summary["year"] == horizon) & summary["amfi_code"].isin(peers["amfi_code"])] \
        .merge(peers[["amfi_code", "short_name"]], on="amfi_code").sort_values("median_value_inr")
    scale = amount / 100_000
    fig = go.Figure()
    fig.add_scatter(x=peer["median_value_inr"] * scale, y=peer["short_name"], mode="markers",
                    marker=dict(size=10, color=[SERIES[1] if c == code else SERIES[0] for c in peer["amfi_code"]]),
                    error_x=dict(type="data", symmetric=False, color="#9a9a9a", thickness=1.2,
                                 array=(peer["p95_value_inr"] - peer["median_value_inr"]) * scale,
                                 arrayminus=(peer["median_value_inr"] - peer["p5_value_inr"]) * scale),
                    customdata=peer[["prob_loss_pct", "median_cagr_pct"]],
                    hovertemplate="%{y}<br>median ₹%{x:,.0f}<br>loss chance %{customdata[0]:.1f}%"
                                  "<br>median CAGR %{customdata[1]:.1f}%<extra></extra>", showlegend=False)
    fig.add_vline(x=amount, line=dict(color=INK_2, dash="dot", width=1))
    fig.update_layout(title=f"{sub} peers after {horizon} yr: median and 5th-95th range",
                      xaxis_title="Value (₹)", height=420)
    right.plotly_chart(style(fig, max(300, 60 + 34 * len(peer))), width="stretch")

    past = peers.loc[peers["amfi_code"] == code, "cagr_3yr_pct"].iloc[0]
    st.warning(f"**Read the spread, not the level.** The projection replays this fund's last 3 years, when the "
               f"simulated NAV compounded at {past:.1f}% a year, and assumes days are independent. 12 of the 40 funds in this "
               "dataset returned 25-35% a year, far above any realistic long-run equity return, so treat the "
               "projected values as a method demonstration. Not investment advice.")


# ---------- page 6 ----------

@st.cache_data
def daily_returns():
    """Daily returns of every fund (date x amfi_code), from the NAV table."""
    navb = load()["nav_vs_benchmark.csv"]
    return navb.pivot(index="date", columns="amfi_code", values="nav").sort_index().pct_change().iloc[1:]


@st.cache_data
def frontier(codes, years):
    """Markowitz results for a tuple of fund codes (same function as Day 6)."""
    rets = daily_returns()
    rand, front, weights, summary, _ = aa.markowitz(rets, list(codes), lookback_years=years)
    corr = rets[list(codes)].iloc[-years * aa.TRADING_DAYS:].corr()
    return rand, front, weights, summary, aa.asset_stats(rets, list(codes), years), corr


def portfolio():
    """Page 6: Markowitz efficient frontier, optimal weights and correlations for chosen funds."""
    card = load()["fund_scorecard.csv"]
    header("Portfolio Optimiser", "Markowitz efficient frontier, long-only, from daily returns (risk-free rate 6.5%)")

    label = {r.amfi_code: f"{r.short_name} · {r.sub_category}" for r in card.itertuples()}
    default = aa.pick_rolling_funds(card)["amfi_code"].tolist()   # the Day 6 set
    codes = st.sidebar.multiselect("Funds (2-8)", list(card.sort_values("overall_rank")["amfi_code"]), default=default,
                                   format_func=label.get, max_selections=8, key="p6_funds")
    years = st.sidebar.select_slider("Lookback (years)", options=[1, 2, 3], value=3, key="p6_years")
    show = st.sidebar.radio("Weights to show", ["Max Sharpe", "Min volatility", "Equal weight"], key="p6_show")
    if len(codes) < 2:
        st.warning("Select at least 2 funds.")
        return

    rand, front, weights, summary, single, corr = frontier(tuple(codes), years)
    names = card.set_index("amfi_code")["short_name"]
    summ = summary.set_index("portfolio")
    ms, mv = summ.loc["max_sharpe"], summ.loc["min_volatility"]
    pairs = corr.where(~pd.DataFrame(np.eye(len(codes), dtype=bool), corr.index, corr.columns)).stack()
    avg_corr = round(pairs.mean(), 2) + 0.0   # + 0.0 turns -0.0 into 0.0
    note = dict(delta_color="off", delta_arrow="off", border=True)

    k = st.columns(4)
    k[0].metric("Max-Sharpe portfolio", f"{ms['return_pct']:.1f}% / {ms['volatility_pct']:.1f}%",
                f"Sharpe {ms['sharpe_ratio']:.2f}", **note)
    k[1].metric("Min-volatility portfolio", f"{mv['volatility_pct']:.1f}% vol", f"{mv['return_pct']:.1f}% return", **note)
    k[2].metric("Best single fund Sharpe", f"{single['sharpe_ratio'].max():.2f}",
                names[single.loc[single['sharpe_ratio'].idxmax(), 'amfi_code']], **note)
    k[3].metric("Average pairwise correlation", f"{avg_corr:.2f}", "real equity funds: often > 0.8", **note)
    st.caption(f"All figures use the last {years * aa.TRADING_DAYS} trading days ({years} × 252). The scorecard's Sharpe "
               "uses a calendar 3-year window, so single-fund Sharpe ratios here differ slightly from page 2.")

    left, right = st.columns([3, 2])
    fig = go.Figure()
    fig.add_scatter(x=rand["volatility_pct"], y=rand["return_pct"], mode="markers", name="Random portfolios",
                    marker=dict(size=3, color="#c8c8c8"), hoverinfo="skip")
    fig.add_scatter(x=front["volatility_pct"], y=front["return_pct"], mode="lines", name="Efficient frontier",
                    line=dict(color=SERIES[0], width=3))
    fig.add_scatter(x=single["volatility_pct"], y=single["return_pct"], mode="markers+text", name="Single funds",
                    text=[names[c] for c in single["amfi_code"]], textposition="middle right",
                    textfont=dict(size=10, color=INK_2), marker=dict(size=8, color=INK_2, symbol="diamond"))
    for row, name, color in [(ms, "Max Sharpe", SERIES[1]), (mv, "Min volatility", SERIES[2])]:
        fig.add_scatter(x=[row["volatility_pct"]], y=[row["return_pct"]], mode="markers", name=name,
                        marker=dict(size=14, color=color, line=dict(color="white", width=1.5)))
    fig.update_layout(title=f"Efficient frontier, {len(codes)} funds, last {years} year{'s' if years > 1 else ''}",
                      xaxis_title="Volatility, annualised (%)", yaxis_title="Expected return, annualised (%)")
    fig.update_xaxes(range=[0, max(single["volatility_pct"].max(), rand["volatility_pct"].max()) * 1.35])
    left.plotly_chart(style(fig, 440), width="stretch")

    col = {"Max Sharpe": "max_sharpe_weight_pct", "Min volatility": "min_vol_weight_pct",
           "Equal weight": "equal_weight_pct"}[show]
    w = weights.assign(fund=[names[c] for c in weights["amfi_code"]]).sort_values(col)
    fig = px.bar(w, x=col, y="fund", orientation="h", text=col, title=f"{show} weights (%)",
                 labels={col: "Weight (%)", "fund": ""})
    fig.update_traces(marker_color={"Max Sharpe": SERIES[1], "Min volatility": SERIES[2]}.get(show, SERIES[0]),
                      texttemplate="%{text:.1f}%", textposition="outside")
    right.plotly_chart(pad_x(style(fig, 440), w[col], left=0, right=0.25), width="stretch")

    left, right = st.columns([1, 1])
    c = corr.rename(index=names, columns=names)
    fig = go.Figure(go.Heatmap(z=c.values, x=list(c.columns), y=list(c.index), zmin=-1, zmax=1,
                               colorscale=[[0, SERIES[7]], [0.5, "#f2f2f2"], [1, SERIES[0]]],
                               text=c.values, texttemplate="%{text:.2f}", colorbar=dict(title="r", len=0.8)))
    fig.update_layout(title="Daily-return correlation (1 = move together, 0 = unrelated)")
    fig.update_xaxes(tickangle=-30, showgrid=False)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    left.plotly_chart(style(fig, 120 + 60 * len(codes)), width="stretch")
    table = summary.assign(portfolio=summary["portfolio"].map(
        {"max_sharpe": "Max Sharpe", "min_volatility": "Min volatility", "equal_weight": "Equal weight"}))
    right.markdown("**Portfolios compared**")
    right.dataframe(table.rename(columns={"portfolio": "Portfolio", "return_pct": "Return %", "volatility_pct": "Volatility %",
                                          "sharpe_ratio": "Sharpe"}), hide_index=True, width="stretch",
                    column_config={c: st.column_config.NumberColumn(format="%.2f")
                                   for c in ["Return %", "Volatility %", "Sharpe"]})
    right.warning("**Why diversification looks so strong.** The simulated funds' daily returns are almost "
                  f"uncorrelated (average {avg_corr:.2f} here), so combining them cuts volatility far more than real "
                  "equity funds, which typically move together, would allow. Expected returns are past averages. "
                  "Treat the frontier as a method demonstration, not an allocation. Not investment advice.")


pages = [
    st.Page(industry_overview, title="Industry Overview", icon=":material/account_balance:", url_path="industry", default=True),
    st.Page(fund_performance, title="Fund Performance", icon=":material/query_stats:", url_path="performance"),
    st.Page(investor_analytics, title="Investor Analytics", icon=":material/groups:", url_path="investors"),
    st.Page(sip_market_trends, title="SIP & Market Trends", icon=":material/trending_up:", url_path="sip-market"),
    st.Page(projections, title="Projections", icon=":material/insights:", url_path="projections"),
    st.Page(portfolio, title="Portfolio Optimiser", icon=":material/donut_small:", url_path="portfolio"),
]
st.sidebar.markdown(f"<span style='color:{SERIES[0]};font-weight:700;font-size:18px'>Bluestock MF Analytics</span>",
                    unsafe_allow_html=True)
st.navigation(pages).run()
st.sidebar.caption("Data: Bluestock capstone dataset (simulated). Built with Streamlit + Plotly.")
