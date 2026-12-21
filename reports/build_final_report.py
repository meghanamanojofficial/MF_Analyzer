"""Day 7: build reports/Final_Report.pdf with ReportLab.

Tables are read from the pipeline outputs (reports/performance/, reports/advanced/,
dashboard/data/) so the numbers always match the latest run; the charts are the
PNGs from the notebooks and the dashboard screenshots. Also draws the
architecture diagram (reports/figures/day7/architecture.png), which the
presentation reuses.

Run: python reports/build_final_report.py   (after python run_pipeline.py)
"""
from datetime import date
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyBboxPatch
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "reports" / "figures"
PERF = ROOT / "reports" / "performance"
ADV = ROOT / "reports" / "advanced"
DASH = ROOT / "dashboard"
OUT = ROOT / "reports" / "Final_Report.pdf"

BLUE, INK, INK_2, GRID = colors.HexColor("#257de0"), colors.HexColor("#191919"), colors.HexColor("#666666"), colors.HexColor("#ebebeb")
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
CONTENT_W = A4[0] - 4 * cm

# DejaVu Sans ships with matplotlib and has the rupee sign.
FONT_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DejaVu", str(FONT_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DejaVu-Italic", str(FONT_DIR / "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu-Italic")

base = getSampleStyleSheet()
S = {
    "title": ParagraphStyle("title", parent=base["Title"], fontName="DejaVu-Bold", fontSize=24, leading=30, textColor=INK),
    "sub": ParagraphStyle("sub", parent=base["Normal"], fontName="DejaVu", fontSize=12, leading=17, textColor=INK_2, alignment=TA_CENTER),
    "h1": ParagraphStyle("h1", parent=base["Heading1"], fontName="DejaVu-Bold", fontSize=16, leading=21, textColor=BLUE, spaceBefore=6, spaceAfter=8),
    "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="DejaVu-Bold", fontSize=12, leading=16, textColor=INK, spaceBefore=8, spaceAfter=4),
    "body": ParagraphStyle("body", parent=base["Normal"], fontName="DejaVu", fontSize=9.5, leading=14, textColor=INK, spaceAfter=5),
    "bullet": ParagraphStyle("bullet", parent=base["Normal"], fontName="DejaVu", fontSize=9.5, leading=14, textColor=INK, leftIndent=14, bulletIndent=4, spaceAfter=3),
    "caption": ParagraphStyle("caption", parent=base["Normal"], fontName="DejaVu-Italic", fontSize=8, leading=11, textColor=INK_2, spaceAfter=8),
    "cell": ParagraphStyle("cell", parent=base["Normal"], fontName="DejaVu", fontSize=7.5, leading=9.5, textColor=INK),
    "note": ParagraphStyle("note", parent=base["Normal"], fontName="DejaVu", fontSize=9, leading=13, textColor=INK,
                           backColor=colors.HexColor("#fff6e5"), borderColor=colors.HexColor("#f2a600"), borderWidth=0.8,
                           borderPadding=6, spaceBefore=4, spaceAfter=10),
}


def short(name):
    """Short scheme label, e.g. 'SBI Bluechip (Reg)'."""
    for long, tag in [(" - Regular Plan - Growth", " (Reg)"), (" - Direct Plan - Growth", " (Dir)"),
                      (" - Regular - Growth", " (Reg)"), (" - Direct - Growth", " (Dir)")]:
        name = name.replace(long, tag)
    return name.replace(" Fund", "")


def p(text, style="body"):
    return Paragraph(text, S[style])


def bullets(items):
    return [Paragraph(t, S["bullet"], bulletText="•") for t in items]


def figure(path, caption, width=CONTENT_W, max_height=11 * cm):
    """Image scaled to width (or max_height), with a caption underneath."""
    w, h = PILImage.open(path).size
    scale = min(width / w, max_height / h)
    return KeepTogether([Image(str(path), width=w * scale, height=h * scale), p(caption, "caption")])


def table(rows, col_widths, header=True, align_right_from=1):
    """Styled table; numbers right-aligned from column `align_right_from`."""
    data = [[Paragraph(str(c), S["cell"]) if isinstance(c, str) and len(c) > 28 else c for c in r] for r in rows]
    if header:   # wrap header labels so long ones don't overlap
        data[0] = [Paragraph(f"<b>{c}</b>", ParagraphStyle("th", parent=S["cell"], textColor=colors.white)) for c in rows[0]]
    t = Table(data, colWidths=col_widths, repeatRows=1 if header else 0)
    style = [("FONT", (0, 0), (-1, -1), "DejaVu", 7.5), ("TEXTCOLOR", (0, 0), (-1, -1), INK),
             ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, GRID),
             ("ALIGN", (align_right_from, 1), (-1, -1), "RIGHT"), ("TOPPADDING", (0, 0), (-1, -1), 3),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        style += [("FONT", (0, 0), (-1, 0), "DejaVu-Bold", 7.5), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                  ("BACKGROUND", (0, 0), (-1, 0), BLUE), ("ALIGN", (align_right_from, 0), (-1, 0), "RIGHT")]
    t.setStyle(TableStyle(style))
    return t


def draw_architecture(path):
    """Pipeline diagram: sources -> ETL -> SQLite -> analytics -> outputs."""
    fig, ax = plt.subplots(figsize=(12, 4.6))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 4.6)
    ax.axis("off")
    cols = [
        ("Sources", ["10 provided CSVs\n(data/raw)", "mfapi.in live NAV\n(live_nav_fetch.py)"], "#eaf2fc"),
        ("ETL", ["clean_data.py\nvalidate + clean", "etl_pipeline.py\nload + verify"], "#eaf2fc"),
        ("Storage", ["data/processed\n10 clean CSVs", "SQLite star schema\n2 dims + 9 facts"], "#eaf2fc"),
        ("Analytics", ["EDA + SQL queries\n(Days 2-3)", "compute_metrics.py\nadvanced_analytics.py"], "#eaf2fc"),
        ("Outputs", ["Streamlit dashboard\n+ Power BI spec", "Flask API, report,\nslides, notebooks"], "#eaf2fc"),
    ]
    xs = [0.15, 2.55, 4.95, 7.35, 9.75]
    for (title, boxes, fill), x in zip(cols, xs):
        ax.text(x + 1.05, 4.3, title, ha="center", fontsize=12, fontweight="bold", color=SERIES[0])
        for j, label in enumerate(boxes):
            y = 2.45 - j * 1.75
            ax.add_patch(FancyBboxPatch((x, y), 2.1, 1.35, boxstyle="round,pad=0.04,rounding_size=0.12",
                                        fc=fill, ec=SERIES[0], lw=1.4))
            ax.text(x + 1.05, y + 0.68, label, ha="center", va="center", fontsize=9.5, color="#191919")
    for x in xs[:-1]:
        ax.annotate("", xy=(x + 2.4, 2.1), xytext=(x + 2.15, 2.1),
                    arrowprops=dict(arrowstyle="-|>", color="#666666", lw=1.6))
    ax.text(6, 0.08, "python run_pipeline.py rebuilds every step in order", ha="center", fontsize=9, color="#666666")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def on_page(canvas, doc):
    """Header line and page number on every page after the cover."""
    if doc.page == 1:
        return
    canvas.saveState()
    canvas.setFont("DejaVu", 7.5)
    canvas.setFillColor(INK_2)
    canvas.drawString(2 * cm, A4[1] - 1.2 * cm, "Bluestock Fintech · Mutual Fund Analytics Capstone · Final Report")
    canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"Page {doc.page}")
    canvas.setStrokeColor(BLUE)
    canvas.setLineWidth(1.2)
    canvas.line(2 * cm, A4[1] - 1.35 * cm, A4[0] - 2 * cm, A4[1] - 1.35 * cm)
    canvas.restoreState()


def build():
    """Assemble and write the PDF."""
    card = pd.read_csv(PERF / "fund_scorecard.csv", dtype={"amfi_code": str})
    sharpe = pd.read_csv(PERF / "sharpe_values.csv", dtype={"amfi_code": str})
    mdd = pd.read_csv(PERF / "max_drawdown.csv", dtype={"amfi_code": str})
    var = pd.read_csv(ADV / "var_cvar_report.csv", dtype={"amfi_code": str})
    coh = pd.read_csv(ADV / "cohort_analysis.csv")
    sipc = pd.read_csv(ADV / "sip_continuity.csv")
    hhi = pd.read_csv(ADV / "sector_hhi.csv", dtype={"amfi_code": str})
    kpi = pd.read_csv(DASH / "data" / "kpi_summary.csv").set_index("kpi")["value"]
    arch = FIG / "day7" / "architecture.png"
    draw_architecture(arch)

    story = []
    # ---- cover
    story += [Spacer(1, 5 * cm), p("Mutual Fund Analytics Platform", "title"),
              p("Bluestock Fintech · Data Analyst Internship Capstone", "sub"), Spacer(1, 0.6 * cm),
              p("Final Report: ETL, SQL, EDA, performance and risk analytics, dashboard and API", "sub"),
              Spacer(1, 5 * cm),
              p(f"Repository: MF_Analyzer · Report generated {date.today():%d %B %Y}", "sub"),
              p("Data: Bluestock capstone dataset (simulated), 40 schemes, Jan 2022 to May 2026", "sub"),
              PageBreak()]

    # ---- contents
    story += [p("Contents", "h1")]
    toc = ["1. Executive summary", "2. Objectives and scope", "3. Data sources and quality", "4. ETL pipeline and database",
           "5. Exploratory data analysis", "6. Fund performance analysis", "7. Interactive dashboard",
           "8. Advanced analytics and risk", "9. Recommendations", "10. Limitations", "11. Reproducibility and deliverables"]
    story += bullets(toc) + [PageBreak()]

    # ---- 1 executive summary
    top = card.iloc[0]
    story += [p("1. Executive summary", "h1"),
              p("This project builds an end-to-end mutual fund analytics platform on the Bluestock capstone dataset: "
                "a validated ETL pipeline into a SQLite star schema, exploratory analysis, fund performance and risk metrics "
                "computed from 4.4 years of daily NAVs, a 4-page interactive dashboard, advanced risk and investor analytics, "
                "a rule-based fund recommender and a JSON API."),
              p("Key results", "h2")]
    story += bullets([
        f"<b>Industry growth.</b> The 10 fund houses in the dataset manage ₹{kpi['Total AUM (10 fund houses)']:.2f} lakh crore "
        f"(Dec 2025), up 108% from Mar 2022. Monthly SIP inflows reached a record ₹{kpi['Monthly SIP inflow']:,.0f} crore, "
        "up 169% since Jan 2022, and folios doubled to 26.12 crore.",
        f"<b>Best fund.</b> {short(top['scheme_name'])} leads the composite scorecard ({top['score']:.1f}/100) with a "
        f"{top['return_3yr_pct']:.1f}% 3-year CAGR, Sharpe {top['sharpe_ratio']:.2f} and a {top['max_drawdown_pct']:.1f}% max drawdown. "
        "Large caps deliver mid-cap-like returns at lower volatility, so they dominate on risk-adjusted terms.",
        "<b>Risk.</b> Small caps carry the deepest drawdowns (5 worst, down to -52.6%) and the highest daily 95% VaR "
        "(-2.54% on average, CVaR -3.17%). 11 of 40 funds earned less than the 6.5% risk-free rate over 3 years.",
        "<b>Investors.</b> The typical investor is 26-35 and in a top-30 city; SIPs are 60% of transactions. "
        "Portfolios are concentrated: 31 of 34 equity funds have a moderate or high sector HHI.",
        "<b>Recommender.</b> For a Moderate appetite the top Sharpe picks are three large caps (Sharpe 1.43-1.61); "
        "for High, three mid caps (1.16-1.24); for Low, only ICICI Pru Liquid beats the risk-free rate.",
    ])
    story += [p("<b>Data caveat.</b> The dataset is simulated. Fund NAV returns are uncorrelated with each other and with "
                "every benchmark (r ≈ 0), so beta ≈ 0 and regression alpha is not meaningful. The performance metrics in "
                "file 07 do not match the NAV history (only volatility does), so every fund metric in this report is "
                "computed from the NAVs. Findings describe this dataset, not the real Indian market.", "note"),
              PageBreak()]

    # ---- 2 objectives
    story += [p("2. Objectives and scope", "h1"),
              p("The brief sets eight objectives over a 7-day plan. The table maps each to what was delivered."),
              table([["Objective", "Delivered", "Where"],
                     ["Ingest and validate 10 datasets + live NAV API", "Yes", "scripts/data_ingestion.py, live_nav_fetch.py"],
                     ["Clean data and build a relational database", "Yes", "clean_data.py, etl_pipeline.py, sql/schema.sql"],
                     ["Analytical SQL", "10 queries", "sql/queries.sql, reports/sql_query_results.md"],
                     ["Exploratory analysis with charts and findings", "17 charts, 10 findings", "notebooks/03_eda_analysis.ipynb"],
                     ["Fund performance metrics and scorecard", "8 metric files", "compute_metrics.py, notebook 04"],
                     ["Interactive 4-page dashboard", "Streamlit app + Power BI spec", "dashboard/"],
                     ["Advanced risk and investor analytics", "VaR, cohorts, SIP, HHI, recommender", "advanced_analytics.py, notebook 05"],
                     ["Report, slides, documentation", "This report, 12 slides, READMEs", "reports/, README.md"]],
                    [6.3 * cm, 4 * cm, 6.7 * cm], align_right_from=9),
              Spacer(1, 0.3 * cm),
              p("Bonus items completed: the Streamlit app, a scheduled weekday 8 PM IST live NAV update from mfapi.in (scripts/scheduled_nav_update.py, installed as a cron job), a weekly HTML performance email sent over SMTP (scripts/weekly_email_report.py), a Monte Carlo projection, a Markowitz efficient frontier, and a "
                "Flask API with 7 JSON endpoints (asked for in the preboarding guide)."),
              p("Timeline", "h2"),
              table([["Day", "Focus", "Main outputs"],
                     ["1", "Setup + ingestion", "Quality report, live NAV fetch with corrected scheme codes"],
                     ["2", "Cleaning + database", "10 clean CSVs, SQLite star schema, 10 SQL queries"],
                     ["3", "EDA", "17 charts, 10 findings"],
                     ["4", "Performance analytics", "CAGR, Sharpe, Sortino, alpha/beta, drawdown, scorecard"],
                     ["5", "Dashboard", "Streamlit app, Power BI spec, Dashboard.pdf"],
                     ["6", "Advanced analytics", "VaR/CVaR, rolling Sharpe, cohorts, SIP continuity, HHI, recommender"],
                     ["7", "Final delivery", "Report, slides, API, run_pipeline.py, READMEs"]],
                    [1.2 * cm, 4.3 * cm, 11.5 * cm], align_right_from=9),
              PageBreak()]

    # ---- 3 data
    story += [p("3. Data sources and quality", "h1"),
              table([["File", "Contents", "Rows", "Coverage"],
                     ["01_fund_master", "40 schemes: fund house, category, plan, benchmark, expense ratio", "40", "static"],
                     ["02_nav_history", "Daily NAV per scheme", "46,000", "Jan 2022 to May 2026"],
                     ["03_aum_by_fund_house", "Quarterly AUM for 10 fund houses", "90", "Mar 2022 to Dec 2025"],
                     ["04_monthly_sip_inflows", "SIP inflow, accounts, SIP AUM", "48", "Jan 2022 to Dec 2025"],
                     ["05_category_inflows", "Net inflow by category", "144", "Apr 2024 to Mar 2025"],
                     ["06_industry_folio_count", "Folios by asset class", "21", "Jan 2022 to Dec 2025"],
                     ["07_scheme_performance", "Given returns, ratios, AUM, rating, risk grade", "40", "snapshot"],
                     ["08_investor_transactions", "SIP, lumpsum, redemption by 5,000 investors", "32,778", "Jan 2024 to May 2025"],
                     ["09_portfolio_holdings", "Top holdings and sectors of 34 equity funds", "322", "Dec 2025"],
                     ["10_benchmark_indices", "7 index series", "8,050", "Jan 2022 to May 2026"]],
                    [3.8 * cm, 7.4 * cm, 1.6 * cm, 4.2 * cm], align_right_from=2),
              Spacer(1, 0.3 * cm), p("Quality checks (Day 1-2)", "h2")]
    story += bullets([
        "All 40 scheme codes are unique 6-digit values and match across the NAV, performance and transaction files. "
        "Holdings cover the 34 equity funds; the 6 missing codes are the debt funds, as expected.",
        "Every fund has exactly 1,150 NAV rows on the same weekday calendar, with no nulls, non-positive NAVs or duplicates.",
        "Cleaning removed 0 rows in every file; it standardised types and text, recomputed SIP YoY growth, and added "
        "flags (expense ratio range, negative Sharpe, Direct below Regular) rather than deleting data.",
        "<b>Scheme codes in the brief are wrong on the live API.</b> 5 of the 6 mfapi.in codes return other schemes "
        "(for example a debt fund). The live fetcher uses corrected, name-checked codes. Because the dataset reuses "
        "the brief's codes, live data must never be joined to it on amfi_code.",
        "<b>File 07 is inconsistent with the NAVs.</b> Its 3-year returns correlate at 0.08 with returns computed from "
        "the NAVs and its Sharpe ratios at -0.31; only volatility matches. It is used only for AUM, rating and risk grade.",
    ])
    story += [PageBreak()]

    # ---- 4 ETL
    story += [p("4. ETL pipeline and database", "h1"),
              figure(arch, "Figure 1. Platform architecture. Every step is a script; run_pipeline.py runs them in order and stops at the first failure."),
              p("The pipeline is extract → transform → load → verify. <b>clean_data.py</b> reads each raw file with codes as "
                "text, strips text, parses dates, converts numbers, checks codes against the fund master, removes "
                "duplicates and invalid values, and logs every check to reports/cleaning_log_day2.md. "
                "<b>etl_pipeline.py</b> creates the database from sql/schema.sql, loads it with pandas and SQLAlchemy, "
                "and verifies row counts and foreign keys (0 violations)."),
              p("Star schema", "h2"),
              p("Two dimensions, <b>dim_fund</b> (40 schemes) and <b>dim_date</b> (calendar with Indian fiscal year), and "
                "nine fact tables: fact_nav, fact_transactions, fact_performance, fact_portfolio, fact_benchmark, fact_aum, "
                "fact_sip_industry, fact_category_inflows and fact_folio_count, with foreign keys to dim_fund and indexes "
                "on the join and date columns."),
              p("Analytical SQL", "h2"),
              p("Ten queries in sql/queries.sql cover top funds by AUM, monthly average NAV, SIP YoY growth by year, "
                "transactions by state, low-cost funds, the best fund per sub-category (window function), AUM growth by "
                "fund house, transaction mix by city tier, sector allocation and funds beating their benchmark. "
                "Results are in reports/sql_query_results.md."),
              PageBreak()]

    # ---- 5 EDA
    story += [p("5. Exploratory data analysis", "h1")]
    story += bullets([
        "<b>SIP inflows nearly tripled</b>, from ₹11,517 crore (Jan 2022) to ₹31,002 crore (Dec 2025), about 29% CAGR; "
        "calendar-year SIP rose 46% in 2024.",
        "<b>Participation doubled:</b> folios 13.26 → 26.12 crore and active SIP accounts 4.91 → 9.35 crore, with a larger "
        "average SIP per account (about ₹2,350 → ₹3,300).",
        "<b>SBI MF leads AUM</b> (₹12.50 lakh crore, about 20% of the top 10); Mirae Asset (+176%) and Nippon India (+159%) grew fastest.",
        "<b>Liquid funds took 48% of FY25 net inflows</b>; among equity categories Sectoral/Thematic (11%) and Flexi Cap (7%) led, Large Cap only 2.7%.",
        "<b>The indices fell 35% in 2024-25 while fund NAVs kept rising</b>, and fund returns are uncorrelated with each other "
        "and with their benchmarks (|r| < 0.06), the root of the data caveat.",
        "<b>The typical investor is 26-35</b> (41% of investors), two-thirds male; T30 cities give 66% of transaction value.",
        "<b>Banking (19%), IT (13%) and Pharma (12%)</b> make up about 45% of the average equity fund's holdings.",
    ])
    story += [figure(FIG / "day3" / "05_sip_inflow_trend.png", "Figure 2. Monthly SIP inflows, Jan 2022 to Dec 2025.", max_height=7.5 * cm),
              figure(FIG / "day3" / "03_aum_growth_by_amc.png", "Figure 3. AUM by fund house.", max_height=7.5 * cm),
              figure(FIG / "day3" / "07_category_inflow_heatmap.png", "Figure 4. Net inflows by category and month, FY25.", max_height=9 * cm),
              figure(FIG / "day3" / "17_fund_benchmark_correlation.png", "Figure 5. Correlation of each fund's daily returns with its benchmark: near zero for all funds.", max_height=9 * cm),
              PageBreak()]

    # ---- 6 performance
    story += [p("6. Fund performance analysis", "h1"),
              p("Metrics use 252 trading days a year and a 6.5% risk-free rate. Return, volatility, Sharpe, Sortino, alpha and "
                "beta use the trailing 3 years (29 May 2023 to 29 May 2026); max drawdown uses the full history. The NAV covers "
                "4.4 years, so the since-start CAGR replaces the 5-year CAGR. The composite score is a weighted average of "
                "percentile ranks: 3-year return 30%, Sharpe 25%, alpha 20%, expense ratio 15%, max drawdown 10%."),
              p("Top 10 funds by composite score", "h2")]
    rows = [["#", "Fund", "Sub-category", "3Y CAGR %", "Sharpe", "Max DD %", "Expense %", "Score"]]
    for r in card.head(10).itertuples():
        rows.append([r.overall_rank, short(r.scheme_name), r.sub_category, f"{r.return_3yr_pct:.1f}", f"{r.sharpe_ratio:.2f}",
                     f"{r.max_drawdown_pct:.1f}", f"{r.expense_ratio_pct:.2f}", f"{r.score:.1f}"])
    story += [table(rows, [0.7 * cm, 5.4 * cm, 2.6 * cm, 1.8 * cm, 1.5 * cm, 1.8 * cm, 1.7 * cm, 1.5 * cm], align_right_from=3),
              Spacer(1, 0.3 * cm)]
    neg = int((sharpe["sharpe_ratio"] < 0).sum())
    worst = mdd.iloc[0]
    story += bullets([
        f"<b>{neg} funds have a negative Sharpe ratio</b> (returned less than 6.5%): 5 of the 6 debt funds and 6 equity funds.",
        f"<b>Deepest drawdown:</b> {short(worst['scheme_name'])} at {worst['max_drawdown_pct']:.1f}%; the 5 worst are all small caps, "
        "whose drawdowns average -37% against -16% for large caps.",
        "<b>Fund choice matters more than category:</b> 3-year CAGR ranges from 0.5% to 32.6% within Large Cap and -11.3% to 25.9% within Small Cap.",
        "<b>Direct plans don't consistently beat Regular plans</b> in this data (for example SBI Bluechip Direct 15.6% vs Regular 29.2%), "
        "although they should by their lower cost. This is flagged as a data issue.",
        "<b>Benchmark-relative measures don't work on this data:</b> beta ≈ 0 and R² < 0.01 for every fund, so alpha equals "
        "each fund's own excess return, and tracking error is 19-24%.",
    ])
    story += [figure(FIG / "day4" / "fund_scorecard.png", "Figure 6. Composite fund scorecard.", max_height=10 * cm),
              figure(FIG / "day4" / "sharpe_by_fund.png", "Figure 7. 3-year Sharpe ratio by fund.", max_height=10 * cm),
              figure(FIG / "day4" / "benchmark_chart.png", "Figure 8. Top funds vs Nifty 50 and Nifty 100.", max_height=8 * cm),
              PageBreak()]

    # ---- 7 dashboard
    story += [p("7. Interactive dashboard", "h1"),
              p("Power BI and Tableau need Windows, so the dashboard was built as the brief's bonus Streamlit app "
                "(dashboard/app.py), with a page-by-page Power BI build spec (dashboard/POWERBI_SPEC.md: model, DAX "
                "measures, theme, visuals) and dashboard-ready CSVs for building the .pbix. Each page has KPI cards and "
                "2-4 slicers; clicking a row of the fund scorecard drills through to that fund's NAV against its benchmark."),
              p("The brief's dual-axis SIP vs Nifty 50 chart is replaced by both series indexed to 100 on one axis (with a "
                "toggle for two aligned panels), because with two independent y-axes the chosen ranges, not the data, decide "
                "how closely the lines appear to move together. A fifth page, Projections, shows the Day 6 Monte Carlo for any fund, investment amount and 1-5 year horizon, with its sub-category peers, and a sixth, Portfolio Optimiser, computes the Markowitz efficient frontier live for 2-8 chosen funds.")]
    for i, (f, cap) in enumerate([("page1_industry_overview", "Page 1, Industry Overview: KPI cards, AUM trend, AUM by fund house, folios."),
                                  ("page2_fund_performance", "Page 2, Fund Performance: return vs risk, Sharpe by sub-category, scorecard with drill-through."),
                                  ("page3_investor_analytics", "Page 3, Investor Analytics: amount by state, transaction mix, SIP by age, monthly volume."),
                                  ("page4_sip_market_trends", "Page 4, SIP & Market Trends: indexed SIP vs Nifty 50, category heatmap, top categories FY25.")]):
        story.append(figure(DASH / "screenshots" / f"{f}.png", f"Figure {9 + i}. {cap}", max_height=11.5 * cm))
    story.append(PageBreak())

    # ---- 8 advanced
    story += [p("8. Advanced analytics and risk", "h1"), p("Value at Risk and CVaR (95%, daily)", "h2"),
              p("Historical VaR is the 5th percentile of daily returns over the full history; CVaR is the mean of the returns "
                "at or below it. The table shows the 5 riskiest and the 3 safest funds.")]
    show = pd.concat([var.head(5), var.tail(3)])
    rows = [["Fund", "Sub-category", "VaR 95% %", "CVaR 95% %", "VaR loss on ₹1 lakh"]]
    for r in show.itertuples():
        rows.append([short(r.scheme_name), r.sub_category, f"{r.var_95_daily_pct:.2f}", f"{r.cvar_95_daily_pct:.2f}",
                     f"₹{r.var_95_loss_per_lakh_inr:,.0f}"])
    story += [table(rows, [6.2 * cm, 3 * cm, 2.4 * cm, 2.4 * cm, 3 * cm], align_right_from=2), Spacer(1, 0.2 * cm)]
    story += bullets(["Average VaR: small cap -2.54%, mid cap -1.86%, large cap -1.37%, gilt and short duration about -0.4%, liquid -0.03%.",
                      "CVaR is a median 1.27 times VaR, and historical and normal VaR differ by 0.01 pp: the simulated returns have thin tails."])
    story += [figure(FIG / "day6" / "rolling_sharpe_chart.png",
                     "Figure 13. Rolling 90-day Sharpe ratio for the top fund in 5 equity sub-categories. Each fund is below zero on 19-35% of days, "
                     "and the 5 series barely move together (mean correlation 0.07).", max_height=8 * cm)]
    c24, c25 = coh.iloc[0], coh.iloc[1]
    story += [p("Investor cohorts", "h2"),
              table([["Cohort (first txn year)", "Investors", "Avg SIP ₹", "Invested ₹ crore", "Per investor ₹ lakh", "Equity share %", "Top sub-category"],
                     *[[int(c.cohort_year), f"{int(c.investors):,}", f"{c.avg_sip_amount_inr:,.0f}", f"{c.total_invested_inr / 1e7:,.1f}",
                        f"{c.invested_per_investor_inr / 1e5:.2f}", f"{c.equity_share_of_invested_pct:.1f}", c.top_sub_category]
                       for c in (c24, c25)]],
                    [2.9 * cm, 2.0 * cm, 1.9 * cm, 2.4 * cm, 2.6 * cm, 2.2 * cm, 3 * cm]),
              p("The 2024 cohort is 96% of investors, partly because the transactions start in Jan 2024 and pre-existing investors "
                "land in it. The 2025 cohort invests less per head but with a larger average SIP. 55% of the 2024 Q1 cohort is still "
                "active in 2025 Q2.", "body"),
              p("SIP continuity", "h2"),
              p(f"{len(sipc):,} investors have 6 or more SIPs; {int(sipc['at_risk'].sum()):,} ({sipc['at_risk'].mean() * 100:.1f}%) have an "
                f"average gap above 35 days (median {sipc['avg_gap_days'].median():.1f} days) and are flagged at-risk. The rate is the same "
                "in every age group. This is a property of the simulated data: each SIP row is a one-off date in a random fund, not a monthly mandate."),
              figure(FIG / "day6" / "sip_gap_distribution.png", "Figure 14. Average gap between SIP transactions, investors with 6+ SIPs.", max_height=6.5 * cm),
              p("Sector concentration (HHI)", "h2"),
              p(f"HHI = Σ w² of sector weights. {int((hhi['concentration'] == 'Moderate').sum())} funds are moderately and "
                f"{int((hhi['concentration'] == 'High').sum())} highly concentrated; the median HHI is {hhi['hhi'].median():.3f} "
                f"(about {hhi['effective_sectors'].median():.1f} equal sectors). {short(hhi.iloc[0]['scheme_name'])} is the most concentrated "
                f"({hhi.iloc[0]['hhi']:.3f}, {hhi.iloc[0]['top_sector_weight_pct']:.0f}% in {hhi.iloc[0]['top_sector']}). Holdings of 8-12 stocks per fund overstate concentration."),
              figure(FIG / "day6" / "sector_hhi.png", "Figure 15. Sector HHI by equity fund.", max_height=10 * cm),
              p("Bonus: Monte Carlo and Markowitz", "h2"),
              p("A bootstrap Monte Carlo (5,000 paths, 5 years) puts the median value of ₹1 lakh at ₹3.4-4.7 lakh for three category "
                "leaders, which extrapolates the simulated 28-36% returns. The max-Sharpe mix of 5 equity funds projects a 25.9% return "
                "at 8.1% volatility against 14.4-25.7% for single funds, because the funds are uncorrelated (r between -0.03 and 0.04). "
                "Both are method demonstrations, not forecasts. The dashboard's Projections page runs the same per-fund simulation for all 40 funds, and its Portfolio Optimiser page recomputes the frontier for any 2-8 funds (its default reproduces these numbers)."),
              figure(FIG / "day6" / "efficient_frontier.png", "Figure 16. Efficient frontier for 5 equity funds.", max_height=7.5 * cm),
              PageBreak()]

    # ---- 9 recommendations
    story += [p("9. Recommendations", "h1"), p("For investors (on this dataset)", "h2")]
    story += bullets([
        "<b>Moderate risk:</b> large caps give the best risk-adjusted returns: Mirae Asset Large Cap, ICICI Pru Bluechip Direct and "
        "SBI Bluechip (Sharpe 1.43-1.61, max drawdown -11% to -15%).",
        "<b>High risk:</b> mid caps (Axis, HDFC and ICICI Pru Midcap; Sharpe 1.16-1.24) beat small caps on risk-adjusted terms; "
        "small caps added drawdowns of up to -52.6% without a matching return.",
        "<b>Low risk:</b> only ICICI Pru Liquid beat the 6.5% risk-free rate; compare debt funds with each other, not with equity.",
        "<b>Diversify across sectors:</b> banking appears in 30 of 34 equity funds, so several equity funds can still mean one concentrated bet.",
        "<b>Watch cost:</b> Direct plans charge 0.6-0.9 pp a year less than their Regular plans; in real markets that gap compounds into higher returns.",
    ])
    story += [p("For Bluestock (product and analytics)", "h2")]
    story += bullets([
        "Use the recommender and scorecard as a screening tool in the app, but replace the dataset with real AMFI NAV data "
        "(the live fetcher already works) before showing results to users.",
        "Track SIP continuity per investor and mandate, not across funds, and alert on missed instalments; the 35-day rule only works on mandate data.",
        "Grow B30 participation: B30 cities give a third of transaction value with similar ticket sizes.",
        "Keep NAVs current with the scheduled update (scripts/scheduled_nav_update.py, weekdays at 8 PM IST), and run it on a server rather than a laptop so it never misses a day.",
    ])

    # ---- 10 limitations
    story += [p("10. Limitations", "h1")]
    story += bullets([
        "<b>Simulated data.</b> Fund returns are uncorrelated with each other and with benchmarks, so beta, alpha, tracking error, "
        "rolling correlations and portfolio diversification are not realistic. Fund NAVs rise through a 35% index fall.",
        "<b>File 07 disagrees with the NAVs.</b> Its returns and ratios are not used; computed metrics are used throughout.",
        "<b>Short history.</b> 4.4 years of NAV, so no 5-year CAGR; metrics use a 3-year window.",
        "<b>Data ends at different dates:</b> AUM, SIP and folios to Dec 2025, transactions to May 2025, NAV to May 2026.",
        "<b>Scheme codes</b> are not real AMFI codes for several schemes, so the dataset cannot be joined to live API data.",
        "<b>Dashboard.</b> The Power BI .pbix must be built on Windows from the spec; the delivered dashboard is the Streamlit app.",
        "<b>Not investment advice.</b> The recommender ranks past Sharpe ratios only.",
    ])

    # ---- 11 reproducibility
    story += [p("11. Reproducibility and deliverables", "h1"),
              p("<font face='DejaVu-Bold'>pip install -r requirements.txt → python run_pipeline.py → streamlit run dashboard/app.py</font> "
                "rebuilds every CSV, the database and the dashboard data in about 11 seconds; python -m unittest discover tests "
                "runs the formula, recommender and API tests."),
              table([["Brief deliverable", "File(s)"],
                     ["D1 ETL pipeline script", "scripts/etl_pipeline.py, scripts/clean_data.py, run_pipeline.py"],
                     ["D2 SQLite database", "data/db/bluestock_mf.db (rebuilt; schema in sql/schema.sql)"],
                     ["D3 EDA notebook", "notebooks/03_eda_analysis.ipynb, reports/figures/day3/"],
                     ["D4 Performance metrics", "notebooks/04_performance_analytics.ipynb, reports/performance/*.csv"],
                     ["D5 Interactive dashboard", "dashboard/app.py, POWERBI_SPEC.md, Dashboard.pdf, screenshots/"],
                     ["D6 Advanced analytics", "notebooks/05_advanced_analytics.ipynb, reports/advanced/*.csv, scripts/recommender.py"],
                     ["D7 Final report + slides", "reports/Final_Report.pdf, reports/Presentation.pptx"],
                     ["Extra", "api/app.py (Flask API), scheduled_nav_update.py (8 PM NAV cron), weekly_email_report.py, tests/, per-folder READMEs"]],
                    [5 * cm, 12 * cm], align_right_from=9)]

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.9 * cm,
                            bottomMargin=1.8 * cm, title="Bluestock MF Analytics: Final Report",
                            author="Bluestock MF Capstone")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
