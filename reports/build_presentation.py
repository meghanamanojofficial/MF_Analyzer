"""Day 7: build reports/Presentation.pptx, the 12-slide deck, with python-pptx.

Slide order follows the brief: title, problem and objective, data sources,
architecture, EDA highlights (2), performance metrics (2), dashboard (2), key
findings, thank you. Charts are the PNGs from the notebooks, the dashboard
screenshots and the architecture diagram drawn by build_final_report.py.

Run: python reports/build_presentation.py   (after build_final_report.py)
"""
from pathlib import Path

import pandas as pd
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
FIG = ROOT / "reports" / "figures"
SHOTS = ROOT / "dashboard" / "screenshots"
OUT = ROOT / "reports" / "Presentation.pptx"

BLUE, INK, INK_2, LIGHT = RGBColor(0x25, 0x7D, 0xE0), RGBColor(0x19, 0x19, 0x19), RGBColor(0x66, 0x66, 0x66), RGBColor(0xEA, 0xF2, 0xFC)
AMBER = RGBColor(0xF2, 0xA6, 0x00)
W, H = Inches(13.333), Inches(7.5)


def add_text(slide, left, top, width, height, lines, size=16, color=INK, bold_first=False, bullet=False):
    """Text box with one paragraph per line. A line may be (text, size, bold, color)."""
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    for i, line in enumerate(lines):
        if isinstance(line, str):
            line = (line, size, bold_first and i == 0, color)
        text, sz, bold, col = line
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.text = ("• " if bullet else "") + text
        para.space_after = Pt(8)
        for run in para.runs:
            run.font.size, run.font.bold, run.font.color.rgb, run.font.name = Pt(sz), bold, col, "Calibri"
    return box


def base_slide(prs, title, subtitle=None, number=None):
    """Blank slide with the blue side bar, title, optional subtitle and slide number."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.45), Inches(0.45), Inches(0.09), Inches(0.75))
    bar.fill.solid()
    bar.fill.fore_color.rgb = BLUE
    bar.line.fill.background()
    add_text(slide, Inches(0.7), Inches(0.3), Inches(12), Inches(0.6), [(title, 28, True, INK)])
    if subtitle:
        add_text(slide, Inches(0.7), Inches(0.85), Inches(12), Inches(0.45), [(subtitle, 14, False, INK_2)])
    add_text(slide, Inches(0.7), Inches(7.0), Inches(9), Inches(0.35),
             [("Bluestock Fintech · Mutual Fund Analytics Capstone", 10, False, INK_2)])
    if number:
        add_text(slide, Inches(12.2), Inches(7.0), Inches(0.8), Inches(0.35), [(str(number), 10, False, INK_2)])
    return slide


def add_image(slide, path, left, top, max_w, max_h):
    """Picture scaled to fit inside max_w x max_h, centred in that box."""
    w, h = Image.open(path).size
    scale = min(max_w / w, max_h / h)
    pw, ph = int(w * scale), int(h * scale)
    slide.shapes.add_picture(str(path), Emu(left + (max_w - pw) // 2), Emu(top + (max_h - ph) // 2), Emu(pw), Emu(ph))


def kpi(slide, left, top, value, label, width=Inches(2.85)):
    """KPI card: light-blue rectangle with a big value and a label."""
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, Inches(1.25))
    card.fill.solid()
    card.fill.fore_color.rgb = LIGHT
    card.line.color.rgb = BLUE
    card.adjustments[0] = 0.08
    add_text(slide, left + Inches(0.15), top + Inches(0.1), width - Inches(0.3), Inches(1.1),
             [(value, 26, True, BLUE), (label, 12, False, INK_2)])


def build():
    """Assemble and save the 12 slides."""
    card = pd.read_csv(ROOT / "reports" / "performance" / "fund_scorecard.csv")
    var = pd.read_csv(ROOT / "reports" / "advanced" / "var_cvar_report.csv")
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H

    # 1 title
    s = prs.slides.add_slide(prs.slide_layouts[6])
    band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Inches(0.35))
    band.fill.solid(); band.fill.fore_color.rgb = BLUE; band.line.fill.background()
    add_text(s, Inches(0.9), Inches(2.2), Inches(11.5), Inches(3.5), [
        ("BLUESTOCK FINTECH · DATA ANALYST INTERNSHIP", 14, True, BLUE),
        ("Mutual Fund Analytics Platform", 44, True, INK),
        ("ETL · SQL · EDA · performance and risk analytics · dashboard · API", 20, False, INK_2),
        ("Capstone Project 1 · 40 schemes · Jan 2022 to May 2026", 14, False, INK_2)])

    # 2 problem and objective
    s = base_slide(prs, "Problem & objective", "Turn raw mutual fund data into decisions for investors and the business", 2)
    add_text(s, Inches(0.7), Inches(1.6), Inches(5.8), Inches(5), [
        ("The problem", 18, True, BLUE),
        "Fund, NAV, flow and investor data sit in 10 separate files with no common model.",
        "Investors compare funds on headline returns, not on risk-adjusted performance.",
        "The business needs to see industry trends, investor behaviour and churn risk in one place."], size=15)
    add_text(s, Inches(6.9), Inches(1.6), Inches(5.9), Inches(5), [
        ("Objectives", 18, True, BLUE),
        "Validated ETL into a SQLite star schema",
        "EDA of industry, fund and investor data",
        "Return and risk metrics with a composite scorecard",
        "4-page interactive dashboard",
        "VaR, cohorts, SIP continuity, sector concentration",
        "Fund recommender, API, report and deck"], size=15, bullet=False)

    # 3 data sources
    s = base_slide(prs, "Data sources", "10 provided datasets plus the live mfapi.in NAV API", 3)
    rows = [("Dataset", "Rows", "Coverage"), ("Fund master", "40", "40 schemes, 10 fund houses"),
            ("NAV history", "46,000", "Jan 2022 – May 2026"), ("AUM by fund house", "90", "Mar 2022 – Dec 2025"),
            ("Monthly SIP inflows", "48", "Jan 2022 – Dec 2025"), ("Category inflows", "144", "FY25"),
            ("Folio count", "21", "Jan 2022 – Dec 2025"), ("Scheme performance", "40", "snapshot"),
            ("Investor transactions", "32,778", "5,000 investors, Jan 2024 – May 2025"),
            ("Portfolio holdings", "322", "34 equity funds"), ("Benchmark indices", "8,050", "7 indices")]
    tbl = s.shapes.add_table(len(rows), 3, Inches(0.7), Inches(1.5), Inches(7.6), Inches(4.9)).table
    for c, wd in enumerate([3.0, 1.3, 3.3]):
        tbl.columns[c].width = Inches(wd)
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = tbl.cell(r, c)
            cell.text = val
            run = cell.text_frame.paragraphs[0].runs[0]
            run.font.size, run.font.bold = Pt(13), r == 0
            run.font.color.rgb = RGBColor(255, 255, 255) if r == 0 else INK
            cell.fill.solid()
            cell.fill.fore_color.rgb = BLUE if r == 0 else (LIGHT if r % 2 else RGBColor(255, 255, 255))
    add_text(s, Inches(8.7), Inches(1.5), Inches(4.2), Inches(5), [
        ("Quality checks", 18, True, BLUE),
        "Codes unique and consistent across files; 0 rows removed in cleaning",
        "5 of 6 scheme codes in the brief return other funds on mfapi.in; corrected and name-checked",
        ("Caveat: the data is simulated. Fund returns are uncorrelated with benchmarks, and file 07's metrics don't match the NAVs.", 14, True, AMBER)],
        size=14)

    # 4 architecture
    s = base_slide(prs, "Architecture", "One command, python run_pipeline.py, rebuilds everything in about 11 seconds", 4)
    add_image(s, FIG / "day7" / "architecture.png", Inches(0.6), Inches(1.5), Inches(12.1), Inches(4.2))
    add_text(s, Inches(0.7), Inches(5.9), Inches(12), Inches(1), [
        "Star schema: dim_fund + dim_date and 9 fact tables, foreign keys verified (0 violations) · 10 analytical SQL queries · Flask API with 7 JSON endpoints"],
        size=14, color=INK_2)

    # 5 EDA 1
    s = base_slide(prs, "EDA highlights: industry growth", "SIP inflows nearly tripled and participation doubled", 5)
    for i, (v, l) in enumerate([("₹31,002 Cr", "SIP inflow, Dec 2025 (+169%)"), ("26.12 Cr", "folios (2x since Jan 2022)"),
                                ("₹62.74 L Cr", "AUM, 10 fund houses (+108%)"), ("48%", "of FY25 net inflows to liquid funds")]):
        kpi(s, Inches(0.7 + i * 3.05), Inches(1.5), v, l)
    add_image(s, FIG / "day3" / "05_sip_inflow_trend.png", Inches(0.6), Inches(3.0), Inches(6.1), Inches(3.9))
    add_image(s, FIG / "day3" / "03_aum_growth_by_amc.png", Inches(6.8), Inches(3.0), Inches(6.0), Inches(3.9))

    # 6 EDA 2
    s = base_slide(prs, "EDA highlights: investors and portfolios", "Who invests, where the money goes, and a data caveat", 6)
    add_image(s, FIG / "day3" / "07_category_inflow_heatmap.png", Inches(0.6), Inches(1.5), Inches(6.3), Inches(5.3))
    add_text(s, Inches(7.2), Inches(1.6), Inches(5.6), Inches(5.3), [
        "Typical investor: 26-35 (41%), two-thirds male; T30 cities give 66% of transaction value",
        "SIPs are 60% of transactions; median SIP about ₹5,000 in every age group",
        "Banking, IT and Pharma hold about 45% of the average equity fund; banking is in 30 of 34 funds",
        "Sectoral/Thematic and Flexi Cap led equity inflows; Large Cap took only 2.7%",
        ("Indices fell 35% in 2024-25 while fund NAVs kept rising: returns are uncorrelated with benchmarks (|r| < 0.06)", 15, True, AMBER)],
        size=15, bullet=True)

    # 7 performance 1
    s = base_slide(prs, "Performance: fund scorecard", "Composite score = 30% 3Y return + 25% Sharpe + 20% alpha + 15% cost + 10% drawdown", 7)
    add_image(s, FIG / "day4" / "fund_scorecard.png", Inches(0.6), Inches(1.45), Inches(6.2), Inches(5.45))
    lines = [("Top 5 funds", 18, True, BLUE)]
    for r in card.head(5).itertuples():
        name = r.scheme_name.replace(" Fund", "").replace(" - Regular Plan - Growth", " (Reg)").replace(" - Direct Plan - Growth", " (Dir)") \
                            .replace(" - Regular - Growth", " (Reg)").replace(" - Direct - Growth", " (Dir)")
        lines.append((f"{r.overall_rank}. {name}: score {r.score:.1f}, 3Y CAGR {r.return_3yr_pct:.1f}%, Sharpe {r.sharpe_ratio:.2f}", 14, False, INK))
    lines += [("Large caps match mid-cap returns at lower volatility, so they lead on Sharpe.", 14, False, INK_2),
              ("11 of 40 funds returned less than the 6.5% risk-free rate.", 14, False, INK_2)]
    add_text(s, Inches(7.1), Inches(1.6), Inches(5.8), Inches(5.3), lines)

    # 8 performance 2
    s = base_slide(prs, "Performance: risk", "Drawdowns and tail risk concentrate in small caps", 8)
    add_image(s, FIG / "day4" / "worst_drawdown.png", Inches(0.6), Inches(1.5), Inches(6.1), Inches(4.3))
    add_image(s, FIG / "day6" / "var_cvar_by_fund.png", Inches(6.9), Inches(1.45), Inches(5.9), Inches(5.45))
    worst = var.iloc[0]
    add_text(s, Inches(0.7), Inches(5.9), Inches(6.0), Inches(1.1), [
        f"Worst drawdown -52.6% (SBI Small Cap Dir). Daily 95% VaR: small cap {var[var.sub_category == 'Small Cap'].var_95_daily_pct.mean():.2f}%, "
        f"large cap {var[var.sub_category == 'Large Cap'].var_95_daily_pct.mean():.2f}%, liquid {var[var.sub_category == 'Liquid'].var_95_daily_pct.mean():.2f}%. "
        f"Beta ≈ 0 for every fund, so alpha and beta are not used for decisions."], size=13, color=INK_2)

    # 9-10 dashboard
    s = base_slide(prs, "Dashboard: industry and fund performance", "Streamlit app · KPI cards · 2-4 slicers per page · drill-through to NAV vs benchmark", 9)
    add_image(s, SHOTS / "page1_industry_overview.png", Inches(0.5), Inches(1.45), Inches(6.1), Inches(5.45))
    add_image(s, SHOTS / "page2_fund_performance.png", Inches(6.75), Inches(1.45), Inches(6.1), Inches(5.45))
    s = base_slide(prs, "Dashboard: investors and SIP & market trends", "Plus Projections (Monte Carlo) and Portfolio Optimiser (Markowitz) pages · Power BI spec in dashboard/", 10)
    add_image(s, SHOTS / "page3_investor_analytics.png", Inches(0.5), Inches(1.45), Inches(6.1), Inches(5.45))
    add_image(s, SHOTS / "page4_sip_market_trends.png", Inches(6.75), Inches(1.45), Inches(6.1), Inches(5.45))

    # 11 key findings
    s = base_slide(prs, "Key findings & recommendations", None, 11)
    add_text(s, Inches(0.7), Inches(1.3), Inches(6.1), Inches(5.6), [
        ("Findings", 18, True, BLUE),
        "SIP-led growth: inflows +169%, folios doubled",
        "Large caps give the best risk-adjusted returns; small caps the deepest drawdowns",
        "Fund choice matters more than category: 3Y CAGR spans 0.5-32.6% within Large Cap",
        "31 of 34 equity funds are sector-concentrated (median HHI 0.20)",
        "97.8% of 6+ SIP investors show gaps > 35 days: SIP dates are not mandates in this data",
        "2024 cohort = 96% of investors; 2025 cohort has larger SIPs"], size=14)
    add_text(s, Inches(7.0), Inches(1.3), Inches(5.9), Inches(5.6), [
        ("Recommendations", 18, True, BLUE),
        "Moderate risk: Mirae Asset Large Cap, ICICI Pru Bluechip Dir, SBI Bluechip (Sharpe 1.43-1.61)",
        "High risk: Axis, HDFC, ICICI Pru Midcap (Sharpe 1.16-1.24) over small caps",
        "Low risk: ICICI Pru Liquid is the only Low-grade fund above the risk-free rate",
        "Track SIP continuity per mandate and grow B30 (a third of value)",
        "Swap in real AMFI NAVs before production use; the weekday 8 PM live NAV update is already scheduled"], size=14)

    # 12 thank you
    s = prs.slides.add_slide(prs.slide_layouts[6])
    band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Inches(0.35))
    band.fill.solid(); band.fill.fore_color.rgb = BLUE; band.line.fill.background()
    add_text(s, Inches(0.9), Inches(2.4), Inches(11.5), Inches(3.5), [
        ("Thank you", 48, True, INK), ("Questions?", 24, False, BLUE),
        ("Code, data, notebooks, dashboard and report: github.com/meghanamanojofficial/MF_Analyzer", 16, False, INK_2),
        ("Run: pip install -r requirements.txt · python run_pipeline.py · streamlit run dashboard/app.py", 14, False, INK_2)])

    prs.save(OUT)
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build()
