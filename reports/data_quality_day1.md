# Data Quality Report: Day 1

Bluestock MF Capstone, Day 1 (Project Setup + Data Ingestion). Checked on 19 Dec 2026 against the 10 provided CSVs in `data/raw/` and live NAV pulls from mfapi.in.

## Summary

| Check | Result |
|---|---|
| `amfi_code` unique in `01_fund_master` | Pass. 40 codes, no duplicates, all 6 digits |
| Master codes vs `02_nav_history` (both ways) | Pass. 40 / 40 match, no extra codes |
| `07_scheme_performance` vs master | Pass. 40 / 40 match, scheme names identical |
| `08_investor_transactions` vs master | Pass. 40 codes, all in master (includes 148567) |
| `09_portfolio_holdings` vs master | Pass. 34 codes, all in master. The 6 missing are the debt funds, which is expected |
| NAV rows per fund | Pass. Exactly 1,150 rows for every fund, 2022-01-03 to 2026-05-29 |
| NAV values | Pass. No nulls, no NAV <= 0, no duplicate (code, date) rows, no weekend dates |
| Task brief scheme codes on the live API | **Fail.** 5 of 6 codes return a different scheme |
| Provided dataset codes vs real AMFI codes | **Warning.** The dataset reuses the brief's codes, so it can't be joined to live API data on `amfi_code` |

## 1. Cross-file `amfi_code` validation

All files were read with `amfi_code` as text so codes compare exactly.

| File | Distinct codes | Not in master | Master codes missing from file |
|---|---|---|---|
| 02_nav_history | 40 | 0 | 0 |
| 07_scheme_performance | 40 | 0 | 0 |
| 08_investor_transactions | 40 | 0 | 0 |
| 09_portfolio_holdings | 34 | 0 | 6 |

**Holdings gap is expected.** The 6 codes missing from `09_portfolio_holdings` are exactly the 6 Debt schemes in the master (100025 HDFC Short Term Debt, 101208 ABSL Liquid, 118636 Nippon Gilt, 119120 SBI Magnum Gilt, 120507 ICICI Pru Liquid, 120844 Kotak Liquid). The brief says holdings cover equity funds only, and all 34 Equity schemes are present.

**Code 148567 is valid.** It is in the master as *Mirae Asset Large Cap Fund - Regular - Growth* (Mirae Asset MF, Equity / Large Cap). It has 810 transactions in file 08 (492 SIP, 186 Lumpsum, 132 Redemption; Rs. 8.70 crore total). No orphan transactions.

No null `amfi_code` values in any file.

## 2. NAV history per fund

- Every one of the 40 funds has **1,150 rows**, all with the same date range: 2022-01-03 to 2026-05-29.
- 1,150 distinct dates, all weekdays. Weekends are already excluded, so there are no weekend gaps to forward-fill. Market holidays that fall on weekdays may still be present as rows. To check on Day 2 when cleaning.
- 0 null NAVs, 0 NAVs <= 0, 0 duplicate (amfi_code, date) pairs.

## 3. Task brief scheme codes were wrong

Day 1 Tasks 4-5 give six mfapi.in codes to fetch. Only 118632 returns the scheme it is labelled as. The others return unrelated funds, including a debt fund and an IDCW option:

| Brief label | Brief code | What the live API returns for that code | Correct Direct-Growth code |
|---|---|---|---|
| HDFC Top 100 | 125497 | SBI Small Cap Fund - Direct Plan - Growth | **119018** HDFC Large Cap Fund - Direct Plan - Growth Option |
| SBI Bluechip | 119551 | Aditya Birla Sun Life Banking & PSU Debt Fund - Direct Plan - IDCW-Re-investment | **119598** SBI Large Cap Fund - Direct Plan - Growth |
| ICICI Bluechip | 120503 | Axis ELSS Tax Saver Fund - Direct Plan - Growth Option | **120586** ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund) - Direct Plan - Growth |
| Nippon Large Cap | 118632 | Nippon India Large Cap Fund - Direct Plan - Growth Option | **118632** (correct) |
| Axis Bluechip | 119092 | HDFC Money Market Fund - Direct Plan - Growth Option | **120465** Axis Large Cap Fund - Direct Plan - Growth Option |
| Kotak Bluechip | 120841 | Quant Mid Cap Fund - Direct Plan - Growth Option | **120152** Kotak Large Cap Fund - Direct Plan - Growth |

How the correct codes were found: searched `https://api.mfapi.in/mf/search?q=...` for each fund. Most of these funds were renamed from "Bluechip" / "Top 100" to "Large Cap", which is why searching the old names finds nothing. Then fetched `https://api.mfapi.in/mf/{code}` and checked `meta.fund_house`, `meta.scheme_name` and `meta.scheme_category` (all "Large Cap Fund").

`scripts/live_nav_fetch.py` now uses the corrected codes and checks the API's scheme name against the expected name on every run. Re-run result: all 6 match, about 3,435-3,446 daily NAVs each (Jan 2013 to 18 Dec 2026), 0 bad NAVs. The wrong `nav_*.csv` files were deleted. `data/raw/` now holds `nav_118632`, `nav_119018`, `nav_119598`, `nav_120152`, `nav_120465` and `nav_120586`.

## 4. The provided dataset uses the brief's codes too

`01_fund_master.csv` uses the same codes as the brief, e.g. 119551 = "SBI Bluechip Fund - Regular Plan - Growth" and 125497 = "HDFC Top 100 Fund - Direct Plan - Growth". The codes are **consistent inside the provided files** (section 1), so joins between files 01-09 are fine. But they are not real AMFI codes for those schemes:

- **Code collision:** 119598 is *SBI Small Cap Fund - Regular Plan - Growth* in the master but *SBI Large Cap Fund - Direct Plan - Growth* on the live API. Joining the live files to the dataset on `amfi_code` would silently pair different funds. The other corrected codes (119018, 120586, 120465, 120152) are not in the master.
- **NAV values don't track the live series.** For 118632, the one code that is the same fund in both, the dataset NAV vs the live NAV ratio drifts from 0.79 (Jan 2022) to 0.90 (Mar 2024) to 1.12 (May 2026). A Regular vs Direct plan gap would be a small, steady difference, not a drift like this. So the dataset NAVs look simulated around real starting levels rather than copied from AMFI. That fits the brief's own wording ("anchored to real AMFI NAV values").

**Decision for Day 2:** treat the provided CSVs as one self-contained dataset keyed on their own `amfi_code`. Keep the live mfapi.in pulls separate, keyed on `scheme_code`, and don't merge the two on code. If live data is used later (e.g. to compare against benchmarks), map it by scheme name, not by code.

## 5. Other observations (for Day 2 cleaning)

- `01_fund_master`: `sub_category` has both "Index" (UTI Nifty 50 Index Fund) and "Index/ETF" (Nippon India ETF Nifty 50 BeES). Consider merging or keeping them deliberately.
- `01_fund_master.risk_category` and `07_scheme_performance.risk_grade` agree for all 40 schemes. File 07's `category` equals the master's `sub_category` for all 40.
- `08_investor_transactions`: dates 2024-01-01 to 2025-05-30. `transaction_type` is already clean (SIP / Lumpsum / Redemption). `kyc_status` is Verified / Pending.
- Plans: 32 Regular, 8 Direct. Only SBI, HDFC, ICICI, Nippon and Axis have a Direct plan in the master.
- `07_scheme_performance.benchmark_3yr_pct` is not constant within a benchmark. Funds with the same benchmark should share one 3-year benchmark return, but every benchmark group has several values (e.g. 14 different values for NIFTY 100 TRI, from 9.52 to 14.06). Alpha computed as `return_3yr_pct - benchmark_3yr_pct` will therefore be inconsistent across funds. To decide on Day 2: recompute benchmark returns from `10_benchmark_indices` or use the column as given and state the caveat.
- Direct plans should return more than the Regular plan of the same fund, because their expense ratio is lower. In file 07 the Direct 3-year return is *below* Regular for 4 of the 6 fund pairs: SBI Bluechip (11.30 vs 12.36), HDFC Top 100 (13.38 vs 14.84), HDFC Mid-Cap (15.29 vs 16.58) and Nippon Large Cap (12.33 vs 14.00). Only ICICI (14.41 vs 11.54) and Axis (12.14 vs 11.84) are in the expected order. This is consistent with simulated data (section 4). Flag it in any Direct vs Regular comparison.

## 6. Files in `data/raw/`

`data/raw/` holds 16 CSVs: the 10 provided files (`01_` to `10_`, read-only) and 6 live `nav_<scheme_code>.csv` files from `live_nav_fetch.py`. The brief mentions 15 files in total, but Tasks 4-5 list 6 scheme codes, which gives 16. `data_ingestion.py` loads only the `[0-9][0-9]_*.csv` files, so the live files don't affect the provided-dataset summary.
