"""Day 1: fetch live NAV history from mfapi.in for 6 large-cap Direct-Growth schemes.

Saves data/raw/nav_<code>.csv and checks that the scheme name returned by the
API matches the expected fund. These codes are real AMFI codes; never join
them to the provided dataset on amfi_code (see reports/data_quality_day1.md).

Run: python scripts/live_nav_fetch.py
"""
from pathlib import Path
import pandas as pd
import requests

RAW_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
BASE_URL = "https://api.mfapi.in/mf"

# Direct Plan - Growth codes, verified against https://api.mfapi.in/mf/search.
# The codes in the task brief (125497, 119551, 120503, 119092, 120841) point to
# other schemes on the live API. Most of these funds were renamed from
# "Bluechip"/"Top 100" to "Large Cap" under SEBI's naming rules.
# Value: (label, text the API scheme_name must contain)
SCHEMES = {
    "119018": ("HDFC Large Cap (formerly HDFC Top 100)", "HDFC Large Cap Fund - Direct Plan - Growth"),
    "119598": ("SBI Large Cap (formerly SBI Bluechip)", "SBI Large Cap Fund - Direct Plan - Growth"),
    "120586": ("ICICI Prudential Large Cap (formerly Bluechip)", "ICICI Prudential Large Cap Fund"),
    "118632": ("Nippon India Large Cap", "Nippon India Large Cap Fund - Direct Plan - Growth"),
    "120465": ("Axis Large Cap (formerly Axis Bluechip)", "Axis Large Cap Fund - Direct Plan - Growth"),
    "120152": ("Kotak Large Cap (formerly Kotak Bluechip)", "Kotak Large Cap Fund - Direct Plan - Growth"),
}


def fetch_nav(scheme_code, timeout=30):
    """Fetch one scheme's NAV history from mfapi.in. Returns (scheme_name, DataFrame) or None on failure."""
    url = f"{BASE_URL}/{scheme_code}"
    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as error:
        print(f"  [FAILED] {scheme_code}: {error}")
        return None

    records = payload.get("data", [])
    if not records:
        print(f"  [EMPTY] {scheme_code}: API returned no NAV rows")
        return None

    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    df["scheme_code"] = scheme_code
    df = df.sort_values("date").reset_index(drop=True)
    scheme_name = payload.get("meta", {}).get("scheme_name", "UNKNOWN")
    return scheme_name, df

def main():
    """Fetch every scheme in SCHEMES, check the API name, and save data/raw/nav_<code>.csv."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    mismatches = []
    for code, (label, expected_name) in SCHEMES.items():
        print(f"Fetching {code} ({label}) ...")
        result = fetch_nav(code)
        if result is None:
            continue
        scheme_name, df = result
        name_ok = expected_name.lower() in scheme_name.lower()
        if not name_ok:
            mismatches.append(code)
        out_path = RAW_DIR / f"nav_{code}.csv"
        df.to_csv(out_path, index=False)
        print(f"  API name : {scheme_name}")
        print(f"  match    : {'OK' if name_ok else 'MISMATCH - check the code'}")
        print(f"  rows     : {len(df)} ({df['date'].min().date()} -> {df['date'].max().date()})")
        print(f"  bad NAVs : {df['nav'].isna().sum()}")
        print(f"  saved    : {out_path.name}")
    if mismatches:
        print(f"\nWARNING: API names do not match labels for {', '.join(mismatches)}")
    else:
        print("\nAll API scheme names match their labels.")

if __name__ == "__main__":
    main()