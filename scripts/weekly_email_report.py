"""Bonus: automated weekly performance report, sent as an HTML email.

Builds an email-safe HTML summary (inline styles, tables, one inline chart) of:
  1. the live large-cap funds from mfapi.in (data/raw/nav_<code>.csv): latest NAV
     and 1-week, 1-month and 1-year change, with a 3-month indexed chart
  2. the capstone scorecard top 5, the riskiest funds by daily VaR, and the
     recommender's top pick per risk appetite (simulated dataset, labelled as such)
  3. the status of the past week's scheduled NAV updates (logs/nav_update.log)

It always saves the HTML to reports/email/weekly_report_<date>.html, then sends
it by SMTP unless --dry-run is given. SMTP settings come from environment
variables or a git-ignored .env file in the repo root (see .env.example):

  SMTP_HOST, SMTP_PORT (587 = STARTTLS, 465 = SSL), SMTP_USER, SMTP_PASSWORD,
  EMAIL_FROM, EMAIL_TO (comma-separated)

Usage
  python scripts/weekly_email_report.py --dry-run        # build and save the HTML only
  python scripts/weekly_email_report.py                  # build, save and send
  python scripts/weekly_email_report.py --install-cron   # every Friday 21:00 IST (after the 8 PM NAV update)
  python scripts/weekly_email_report.py --show-cron | --remove-cron

Each run appends a line to logs/email_report.log.
Exit code: 0 on success, 1 if sending failed or SMTP is not configured.
"""
import argparse
import base64
import io
import os
import smtplib
import ssl
import sys
from datetime import datetime, time, timedelta
from email.message import EmailMessage
from email.utils import make_msgid
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import live_nav_fetch  # noqa: E402
import recommender  # noqa: E402
from scheduled_nav_update import read_crontab, write_crontab  # noqa: E402

RAW_DIR = ROOT / "data" / "raw"
PERF = ROOT / "reports" / "performance"
ADV = ROOT / "reports" / "advanced"
OUT_DIR = ROOT / "reports" / "email"
NAV_LOG = ROOT / "logs" / "nav_update.log"
LOG_PATH = ROOT / "logs" / "email_report.log"
CRON_OUTPUT_PATH = ROOT / "logs" / "cron_output.log"
CRON_TAG = "# bluestock-mf-weekly-email"
SCHEDULE_DAY, SCHEDULE_TIME, SCHEDULE_TZ = 4, time(21, 0), "Asia/Kolkata"   # Friday (Mon = 0)
REQUIRED = ["SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "EMAIL_FROM", "EMAIL_TO"]

BLUE, INK, INK_2, GRID, GREEN, RED = "#257de0", "#191919", "#666666", "#ebebeb", "#008a17", "#ec4647"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]


def log(message):
    """Print a message and append it, timestamped, to logs/email_report.log."""
    line = f"{datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z} {message}"
    print(line)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a") as fh:
        fh.write(line + "\n")


def load_env(path=ROOT / ".env"):
    """Read KEY=VALUE lines from .env into os.environ (existing variables win)."""
    if not path.exists():
        return
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def short(name):
    """Short scheme label for tables."""
    for long, tag in [(" - Regular Plan - Growth", " (Reg)"), (" - Direct Plan - Growth Option", " (Dir)"),
                      (" - Direct Plan - Growth", " (Dir)"), (" - Regular - Growth", " (Reg)"),
                      (" - Direct - Growth", " (Dir)"), (" (erstwhile Bluechip Fund)", "")]:
        name = name.replace(long, tag)
    return name.replace(" Fund", "")


# ---------- data ----------

def change_pct(s, days):
    """% change from the last NAV on or before (latest date - days) to the latest NAV."""
    past = s.loc[:s.index[-1] - pd.Timedelta(days=days)]
    return (s.iloc[-1] / past.iloc[-1] - 1) * 100 if len(past) else None


def live_nav_table():
    """Latest NAV and 1W / 1M / 1Y change for each live scheme, plus the NAV series."""
    rows, series = [], {}
    for code, (label, _) in live_nav_fetch.SCHEMES.items():
        path = RAW_DIR / f"nav_{code}.csv"
        if not path.exists():
            continue
        s = pd.read_csv(path, parse_dates=["date"]).dropna(subset=["nav"]).set_index("date")["nav"].sort_index()
        series[label] = s
        rows.append({"fund": label, "latest_date": s.index[-1], "nav": s.iloc[-1], "chg_1w_pct": change_pct(s, 7),
                     "chg_1m_pct": change_pct(s, 30), "chg_1y_pct": change_pct(s, 365)})
    table = pd.DataFrame(rows).sort_values("chg_1w_pct", ascending=False) if rows else pd.DataFrame()
    return table, series


def nav_update_status(since):
    """Count OK and failed scheduled NAV runs in logs/nav_update.log since a date."""
    if not NAV_LOG.exists():
        return {"runs": 0, "failed_runs": 0, "last_run": None}
    runs, failed, last = 0, 0, None
    for line in NAV_LOG.read_text().splitlines():
        try:
            stamp = datetime.strptime(line[:25], "%Y-%m-%d %H:%M:%S %z")
        except ValueError:
            continue
        if stamp < since or "Run finished" not in line:
            continue
        runs += 1
        last = stamp
        if " 0 failed" not in line:
            failed += 1
    return {"runs": runs, "failed_runs": failed, "last_run": last}


def nav_chart_png(series, months=3):
    """PNG bytes of the live NAVs over the last few months, each indexed to 100."""
    fig, ax = plt.subplots(figsize=(7.2, 3.2), dpi=120)
    for i, (label, s) in enumerate(series.items()):
        s = s.loc[s.index[-1] - pd.DateOffset(months=months):]
        idx = s / s.iloc[0] * 100
        ax.plot(idx.index, idx, color=SERIES[i], lw=1.6, label=label.split(" (")[0].replace(" Large Cap", ""))
    ax.axhline(100, color=INK_2, lw=0.8)
    for side in ["top", "right"]:
        ax.spines[side].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#bbbbbb")
    ax.tick_params(colors=INK_2, labelsize=8)
    ax.grid(axis="y", color=GRID)
    ax.set_title(f"Live large-cap NAVs, last {months} months (start = 100)", loc="left", fontsize=10,
                 fontweight="bold", color=INK)
    ax.xaxis.set_major_locator(matplotlib.dates.MonthLocator())
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%b %Y"))
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=6, frameon=False, fontsize=7.5,
              handlelength=1.2, columnspacing=1.0)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


# ---------- HTML ----------

def pct_cell(v):
    """Coloured, signed % cell; blank for missing values."""
    if v is None or pd.isna(v):
        return f'<td style="padding:6px 8px;text-align:right;color:{INK_2}">n/a</td>'
    color = GREEN if v > 0 else RED if v < 0 else INK
    return f'<td style="padding:6px 8px;text-align:right;color:{color}">{v:+.2f}%</td>'


def html_table(headers, rows, right_from=1):
    """Email-safe table: inline styles only. Cells already formatted as <td> are passed through."""
    th = "".join(f'<th style="padding:6px 8px;text-align:{"right" if i >= right_from else "left"};'
                 f'background:{BLUE};color:#ffffff;font-weight:600">{escape(h)}</th>' for i, h in enumerate(headers))
    body = ""
    for r in rows:
        cells = "".join(c if str(c).startswith("<td") else
                        f'<td style="padding:6px 8px;text-align:{"right" if i >= right_from else "left"}">{escape(str(c))}</td>'
                        for i, c in enumerate(r))
        body += f'<tr style="border-bottom:1px solid {GRID}">{cells}</tr>'
    return (f'<table cellspacing="0" cellpadding="0" style="border-collapse:collapse;width:100%;font-size:13px">'
            f"<tr>{th}</tr>{body}</table>")


def section(title, inner):
    return (f'<h2 style="font-size:16px;color:{BLUE};margin:26px 0 8px">{escape(title)}</h2>{inner}')


def build_report(now=None):
    """Return (subject, html_with_cid_placeholder, plain_text, chart_png)."""
    now = now or datetime.now().astimezone()
    live, series = live_nav_table()
    card = pd.read_csv(PERF / "fund_scorecard.csv")
    var = pd.read_csv(ADV / "var_cvar_report.csv")
    status = nav_update_status(now - timedelta(days=7))
    chart = nav_chart_png(series) if series else None

    parts = [f'<p style="color:{INK_2};margin:0 0 4px">Week ending {now:%A %d %B %Y}</p>']

    if not live.empty:
        latest = live["latest_date"].max()
        rows = [[short(r.fund), f"{r.nav:,.2f}", pct_cell(r.chg_1w_pct), pct_cell(r.chg_1m_pct), pct_cell(r.chg_1y_pct)]
                for r in live.itertuples()]
        best = live.iloc[0]
        parts.append(section("1. Live large-cap funds (mfapi.in)",
                             f'<p style="margin:0 0 8px">Latest NAV date: <b>{latest:%d %b %Y}</b>. Strongest this week: '
                             f"<b>{escape(best.fund)}</b> ({best.chg_1w_pct:+.2f}%).</p>"
                             + html_table(["Fund", "NAV ₹", "1 week", "1 month", "1 year"], rows)
                             + ('<p style="margin:12px 0 0"><img src="cid:NAVCHART" alt="Live NAV chart" '
                                'style="width:100%;max-width:640px"></p>' if chart else "")))

    top = card.head(5)
    rows = [[int(r.overall_rank), short(r.scheme_name), r.sub_category, f"{r.return_3yr_pct:.1f}%",
             f"{r.sharpe_ratio:.2f}", f"{r.score:.1f}"] for r in top.itertuples()]
    parts.append(section("2. Capstone scorecard: top 5 funds",
                         html_table(["#", "Fund", "Sub-category", "3Y CAGR", "Sharpe", "Score"], rows, right_from=3)))

    rows = [[short(r.scheme_name), r.sub_category, f"{r.var_95_daily_pct:.2f}%", f"{r.cvar_95_daily_pct:.2f}%",
             f"₹{r.var_95_loss_per_lakh_inr:,.0f}"] for r in var.head(3).itertuples()]
    parts.append(section("3. Highest tail risk (daily 95% VaR)",
                         html_table(["Fund", "Sub-category", "VaR", "CVaR", "VaR loss on ₹1 lakh"], rows, right_from=2)))

    universe = recommender.load_universe()
    rows = []
    for risk in recommender.RISK_MAP:
        pick = recommender.recommend(risk, top_n=1, universe=universe).iloc[0]
        rows.append([risk, short(pick.scheme_name), f"{pick.sharpe_ratio:.2f}", f"{pick.cagr_3yr_pct:.1f}%"])
    parts.append(section("4. Recommender: top pick per risk appetite",
                         html_table(["Risk appetite", "Fund", "Sharpe", "3Y CAGR"], rows, right_from=2)))

    last = f"{status['last_run']:%a %d %b %H:%M}" if status["last_run"] else "none"
    if status["runs"] == 0:
        verdict = f'<b style="color:{RED}">no runs found</b> (is the machine on at the scheduled time?)'
    else:
        verdict = (f'<b>{status["runs"]}</b> runs, <b style="color:{RED if status["failed_runs"] else GREEN}">'
                   f'{status["failed_runs"]} with failures</b>. Last run: {last}')
    parts.append(section("5. Pipeline status",
                         f'<p style="margin:0">Live NAV updates (logs/nav_update.log) in the last 7 days: {verdict}.</p>'))

    parts.append(f'<p style="margin:26px 0 0;padding:10px;background:#fff6e5;border-left:4px solid #f2a600;'
                 f'font-size:12px;color:{INK}">Sections 2-4 use the Bluestock capstone dataset, which is simulated; '
                 "its metrics are computed from the NAV history (3-year window to 29 May 2026). Section 1 is live "
                 "market data for different scheme codes and is not joined to it. Not investment advice.</p>")

    html = (f'<!DOCTYPE html><html><body style="margin:0;background:#f4f7fb">'
            f'<table width="100%" cellspacing="0" cellpadding="0"><tr><td align="center" style="padding:20px">'
            f'<table width="680" cellspacing="0" cellpadding="0" style="max-width:680px;background:#ffffff;'
            f'font-family:Segoe UI,Helvetica,Arial,sans-serif;color:{INK}"><tr><td style="padding:24px 28px">'
            f'<div style="border-left:6px solid {BLUE};padding-left:12px">'
            f'<div style="color:{BLUE};font-weight:700;font-size:12px;letter-spacing:1px">BLUESTOCK FINTECH · MF ANALYTICS</div>'
            f'<div style="font-size:22px;font-weight:700">Weekly performance report</div></div>'
            + "".join(parts) +
            "</td></tr></table></td></tr></table></body></html>")

    subject = f"Bluestock MF weekly report: week ending {now:%d %b %Y}"
    text = [subject, ""]
    if not live.empty:
        text += ["Live large-cap funds (1 week / 1 month / 1 year):"]
        text += [f"  {short(r.fund)}: NAV {r.nav:,.2f}  {r.chg_1w_pct:+.2f}% / {r.chg_1m_pct:+.2f}% / {r.chg_1y_pct:+.2f}%"
                 for r in live.itertuples()]
    text += ["", "Scorecard top 5 (simulated dataset):"]
    text += [f"  {int(r.overall_rank)}. {short(r.scheme_name)}: score {r.score:.1f}, Sharpe {r.sharpe_ratio:.2f}"
             for r in top.itertuples()]
    text += ["", f"Scheduled NAV updates in the last 7 days: {status['runs']} runs, {status['failed_runs']} with failures.",
             "", "Not investment advice."]
    return subject, html, "\n".join(text), chart


def build_message(subject, html, text, chart, sender, recipients):
    """MIME message: plain text + HTML alternative, with the chart as an inline (cid) image."""
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, sender, ", ".join(recipients)
    msg.set_content(text)
    cid = make_msgid(domain="bluestock.local")
    msg.add_alternative(html.replace("cid:NAVCHART", f"cid:{cid[1:-1]}"), subtype="html")
    if chart:
        msg.get_payload()[1].add_related(chart, maintype="image", subtype="png", cid=cid)
    return msg


def save_preview(subject, html, chart, now):
    """Save the HTML (chart embedded as a data URI so it opens in a browser) and return the path."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if chart:
        html = html.replace("cid:NAVCHART", "data:image/png;base64," + base64.b64encode(chart).decode())
    path = OUT_DIR / f"weekly_report_{now:%Y-%m-%d}.html"
    path.write_text(html.replace("<body", f"<head><title>{escape(subject)}</title></head><body", 1))
    return path


def send(msg):
    """Send through the configured SMTP server (SSL on port 465, otherwise STARTTLS)."""
    host, port = os.environ["SMTP_HOST"], int(os.environ.get("SMTP_PORT", "587"))
    context = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=context, timeout=30) as smtp:
            smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=30) as smtp:
            smtp.starttls(context=context)
            smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            smtp.send_message(msg)


def run(dry_run=False):
    """Build, save and (unless dry_run) send the report. Returns an exit code."""
    now = datetime.now().astimezone()
    subject, html, text, chart = build_report(now)
    path = save_preview(subject, html, chart, now)
    log(f"Report built: {path.relative_to(ROOT)}")
    if dry_run:
        log("Dry run: not sent")
        return 0
    load_env()
    missing = [k for k in REQUIRED if not os.environ.get(k)]
    if missing:
        log(f"NOT SENT: SMTP not configured, missing {', '.join(missing)} (see .env.example)")
        return 1
    recipients = [r.strip() for r in os.environ["EMAIL_TO"].split(",") if r.strip()]
    try:
        send(build_message(subject, html, text, chart, os.environ["EMAIL_FROM"], recipients))
    except (smtplib.SMTPException, OSError) as error:
        log(f"NOT SENT: {type(error).__name__}: {error}")
        return 1
    log(f"Sent to {len(recipients)} recipient(s)")
    return 0


def cron_line():
    """Weekly cron entry for Friday 21:00 IST, converted to this machine's local day and time."""
    today = datetime.now(ZoneInfo(SCHEDULE_TZ)).date()
    friday = today + timedelta(days=(SCHEDULE_DAY - today.weekday()) % 7)
    local = datetime.combine(friday, SCHEDULE_TIME, ZoneInfo(SCHEDULE_TZ)).astimezone()
    cron_dow = (local.weekday() + 1) % 7          # cron: Sunday = 0
    return (f"{local.minute} {local.hour} * * {cron_dow} cd {ROOT} && {Path(sys.executable)} "
            f"{Path(__file__).resolve()} >> {CRON_OUTPUT_PATH} 2>&1 {CRON_TAG}"), local


def main():
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description="Weekly HTML email performance report.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry-run", action="store_true", help="build and save the HTML, don't send")
    group.add_argument("--install-cron", action="store_true", help="schedule every Friday 21:00 IST")
    group.add_argument("--remove-cron", action="store_true", help="remove the schedule")
    group.add_argument("--show-cron", action="store_true", help="print the cron line only")
    args = parser.parse_args()
    if args.show_cron or args.install_cron:
        line, local = cron_line()
        print(f"Friday 21:00 {SCHEDULE_TZ} = {local:%A %H:%M} local time ({local.tzname()})")
        print(line)
        if args.install_cron:
            write_crontab([l for l in read_crontab() if CRON_TAG not in l] + [line])
            print("Installed. Check with: crontab -l")
        return 0
    if args.remove_cron:
        write_crontab([l for l in read_crontab() if CRON_TAG not in l])
        print("Schedule removed.")
        return 0
    return run(dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
