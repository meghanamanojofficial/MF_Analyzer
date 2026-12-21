"""Bonus: scheduled live NAV update from mfapi.in (every weekday at 8 PM IST).

Each run fetches the latest NAV history for the 6 schemes in
live_nav_fetch.SCHEMES, checks the API scheme name, and merges the result into
data/raw/nav_<code>.csv (new dates are added; an existing file is never
replaced by a failed or mismatched fetch). It then writes
data/processed/live_nav_summary.csv (latest NAV, 1-day and 1-year change per
fund) and appends a line per scheme and run to logs/nav_update.log (cron's raw
output, including any traceback, goes to logs/cron_output.log).

These are real AMFI codes; they are kept separate from the simulated dataset
and never joined to it on amfi_code.

Usage
  python scripts/scheduled_nav_update.py                    # run one update now
  python scripts/scheduled_nav_update.py --with-pipeline    # update, then run run_pipeline.py
  python scripts/scheduled_nav_update.py --install-cron     # schedule weekdays 20:00 Asia/Kolkata
  python scripts/scheduled_nav_update.py --show-cron        # print the cron line without installing
  python scripts/scheduled_nav_update.py --remove-cron      # remove the schedule

The cron line uses the machine's local time, so --install-cron converts
20:00 IST to local time (both IST and most Gulf/Asian zones have no daylight
saving; re-install if the machine's time zone changes). Cron only runs while
the machine (on WSL: the WSL instance) is running.

Exit code: 0 if every scheme updated, 1 if any fetch failed or a name did not match.
"""
import argparse
import subprocess
import sys
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import live_nav_fetch  # noqa: E402

RAW_DIR = ROOT / "data" / "raw"
SUMMARY_PATH = ROOT / "data" / "processed" / "live_nav_summary.csv"
LOG_PATH = ROOT / "logs" / "nav_update.log"
CRON_OUTPUT_PATH = ROOT / "logs" / "cron_output.log"   # raw stdout/stderr of cron runs (tracebacks)
CRON_TAG = "# bluestock-mf-nav-update"
SCHEDULE_TIME, SCHEDULE_TZ = time(20, 0), "Asia/Kolkata"


def log(message):
    """Print a message and append it, timestamped, to logs/nav_update.log."""
    line = f"{datetime.now().astimezone():%Y-%m-%d %H:%M:%S %z} {message}"
    print(line)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a") as fh:
        fh.write(line + "\n")


def merge_nav(old, new):
    """Union of two NAV histories by date. Where both have a date, the newly fetched value wins."""
    if old is None:
        return new
    both = pd.concat([old, new], ignore_index=True)
    return both.drop_duplicates(subset="date", keep="last").sort_values("date").reset_index(drop=True)


def update_scheme(code, expected_name):
    """Fetch, validate and merge one scheme. Returns a summary dict, or None on failure."""
    result = live_nav_fetch.fetch_nav(code)
    if result is None:
        log(f"{code} FAILED: fetch error, existing file kept")
        return None
    scheme_name, new = result
    if expected_name.lower() not in scheme_name.lower():
        log(f"{code} FAILED: API name '{scheme_name}' does not match '{expected_name}', existing file kept")
        return None
    new = new.dropna(subset=["nav"])
    path = RAW_DIR / f"nav_{code}.csv"
    old = pd.read_csv(path, parse_dates=["date"], dtype={"scheme_code": str}) if path.exists() else None
    merged = merge_nav(old, new)
    added = len(merged) - (len(old) if old is not None else 0)
    out = merged.copy()
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out.to_csv(path, index=False)

    s = merged.set_index("date")["nav"]
    last_date, last_nav = s.index[-1], s.iloc[-1]
    year_ago = s.loc[:last_date - pd.DateOffset(years=1)]
    log(f"{code} OK: {added} new rows, latest {last_date:%Y-%m-%d} NAV {last_nav:.4f}")
    return {"scheme_code": code, "scheme_name": scheme_name, "latest_date": last_date.strftime("%Y-%m-%d"),
            "latest_nav": last_nav, "change_1d_pct": (last_nav / s.iloc[-2] - 1) * 100,
            "change_1yr_pct": (last_nav / year_ago.iloc[-1] - 1) * 100 if len(year_ago) else None,
            "rows": len(merged), "new_rows": added, "updated_at": datetime.now().astimezone().isoformat(timespec="seconds")}


def run_update(with_pipeline=False):
    """Update every scheme, write the summary, optionally run the pipeline. Returns an exit code."""
    log(f"Run started: {len(live_nav_fetch.SCHEMES)} schemes")
    rows = [r for code, (_, expected) in live_nav_fetch.SCHEMES.items()
            if (r := update_scheme(code, expected)) is not None]
    if rows:
        SUMMARY_PATH.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(rows).round(4).to_csv(SUMMARY_PATH, index=False)
    failed = len(live_nav_fetch.SCHEMES) - len(rows)
    log(f"Run finished: {len(rows)} updated, {failed} failed, {sum(r['new_rows'] for r in rows)} new NAV rows")
    if with_pipeline:
        code = subprocess.run([sys.executable, str(ROOT / "run_pipeline.py")], cwd=ROOT).returncode
        log(f"run_pipeline.py exit code {code}")
        failed += code != 0
    return 1 if failed else 0


def cron_line():
    """Weekday cron entry at 20:00 IST, converted to this machine's local time."""
    today = datetime.now().date()
    local = datetime.combine(today, SCHEDULE_TIME, ZoneInfo(SCHEDULE_TZ)).astimezone()
    python = Path(sys.executable)
    script = Path(__file__).resolve()
    return (f"{local.minute} {local.hour} * * 1-5 cd {ROOT} && {python} {script} "
            f">> {CRON_OUTPUT_PATH} 2>&1 {CRON_TAG}"), local


def read_crontab():
    """Current user crontab lines ([] if there is none)."""
    res = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    return res.stdout.splitlines() if res.returncode == 0 else []


def write_crontab(lines):
    """Replace the user crontab with these lines."""
    subprocess.run(["crontab", "-"], input="\n".join(lines) + "\n", text=True, check=True)


def main():
    """Command-line entry point."""
    parser = argparse.ArgumentParser(description="Scheduled live NAV update from mfapi.in.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--install-cron", action="store_true", help="schedule weekdays 20:00 IST in the user crontab")
    group.add_argument("--remove-cron", action="store_true", help="remove the schedule")
    group.add_argument("--show-cron", action="store_true", help="print the cron line only")
    parser.add_argument("--with-pipeline", action="store_true", help="run run_pipeline.py after the update")
    args = parser.parse_args()

    if args.show_cron or args.install_cron:
        line, local = cron_line()
        print(f"20:00 {SCHEDULE_TZ} = {local:%H:%M} local time ({local.tzname()}), Monday-Friday")
        print(line)
        if args.install_cron:
            write_crontab([l for l in read_crontab() if CRON_TAG not in l] + [line])
            print("Installed. Check with: crontab -l")
        return 0
    if args.remove_cron:
        kept = [l for l in read_crontab() if CRON_TAG not in l]
        write_crontab(kept) if kept else subprocess.run(["crontab", "-r"], capture_output=True)
        print("Schedule removed.")
        return 0
    return run_update(args.with_pipeline)


if __name__ == "__main__":
    sys.exit(main())
