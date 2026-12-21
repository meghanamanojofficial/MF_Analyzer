# Data Dictionary

Bluestock MF Capstone, Day 2, Task 7. Covers the 10 clean CSVs in `data/processed/` and the 11 tables in `data/db/bluestock_mf.db`. The schema is defined in `sql/schema.sql`. Everything is built by `python scripts/etl_pipeline.py`.

**Conventions**

- Dates are ISO text, `YYYY-MM-DD`. Months are `YYYY-MM`.
- `amfi_code` is always text, so codes keep their exact form.
- Units are in the column name: `_crore`, `_lakh_crore`, `_lakh`, `_inr`, `_pct`.
- Percent columns (`_pct`) hold percentages, e.g. `12.36` means 12.36%. `daily_return` columns hold fractions, e.g. `0.0123` means 1.23%.
- Flag columns (`is_*`, `*_in_range`, `direct_below_regular`) are `True`/`False` in the CSVs and `1`/`0` in SQLite.
- 1 crore = 10 million. 1 lakh crore = 100,000 crore.

## Overview

| Table | Clean CSV | Source file | Rows | Grain | Key |
|---|---|---|---|---|---|
| dim_fund | clean_fund_master.csv | 01_fund_master.csv | 40 | One scheme/plan | amfi_code |
| dim_date | (built in ETL) | none | 1,608 | One calendar day, 2022-01-03 to 2026-05-29 | date_id; date unique |
| fact_nav | clean_nav.csv | 02_nav_history.csv | 46,000 | Fund x business day | amfi_code, nav_date |
| fact_aum | clean_aum.csv | 03_aum_by_fund_house.csv | 90 | Fund house x snapshot date | date, fund_house |
| fact_sip_industry | clean_sip_inflows.csv | 04_monthly_sip_inflows.csv | 48 | Industry month | month |
| fact_category_inflows | clean_category_inflows.csv | 05_category_inflows.csv | 144 | Category x month (FY2024-25) | month, category |
| fact_folio_count | clean_folio_count.csv | 06_industry_folio_count.csv | 21 | Industry snapshot month | month |
| fact_performance | clean_performance.csv | 07_scheme_performance.csv | 40 | One scheme/plan | amfi_code |
| fact_transactions | clean_transactions.csv | 08_investor_transactions.csv | 32,778 | One transaction | tx_id |
| fact_portfolio | clean_holdings.csv | 09_portfolio_holdings.csv | 322 | Fund x stock (Dec 2025) | amfi_code, stock_symbol |
| fact_benchmark | clean_benchmarks.csv | 10_benchmark_indices.csv | 8,050 | Index x business day | index_name, date |

Foreign keys: `fact_nav`, `fact_transactions`, `fact_performance` and `fact_portfolio` reference `dim_fund.amfi_code`. `fact_nav.nav_date`, `fact_transactions.transaction_date` and `fact_benchmark.date` reference `dim_date.date`.

## dim_fund

Source: `01_fund_master.csv` (AMFI scheme master as given in the dataset).

| Column | Type | Description |
|---|---|---|
| amfi_code | TEXT, PK | 6-digit AMFI scheme code used across the dataset. Not always the real AMFI code for that scheme; see `reports/data_quality_day1.md` section 4 |
| fund_house | TEXT | AMC name, e.g. SBI Mutual Fund |
| scheme_name | TEXT | Scheme name, including plan and option |
| category | TEXT | Equity / Debt |
| sub_category | TEXT | Large Cap, Mid Cap, Small Cap, Flexi Cap, Large & Mid Cap, Value, ELSS, Index, Index/ETF, Liquid, Gilt, Short Duration |
| plan | TEXT | Regular / Direct |
| launch_date | TEXT (date) | Scheme launch date |
| benchmark | TEXT | Official benchmark index, e.g. NIFTY 100 TRI |
| expense_ratio_pct | REAL | Total expense ratio, % per year |
| exit_load_pct | REAL | Exit load, % (0 for liquid, gilt and index funds) |
| min_sip_amount | INTEGER | Minimum SIP instalment, Rs. |
| min_lumpsum_amount | INTEGER | Minimum lumpsum investment, Rs. |
| fund_manager | TEXT | Primary fund manager |
| risk_category | TEXT | SEBI riskometer level: Low / Moderate / Moderately High / High / Very High |
| sebi_category_code | TEXT | Internal category code (EC01 = Large Cap, EC03 = Small Cap, DC01 = Liquid, ...) |
| expense_ratio_in_range | flag | Added in cleaning. 1 if expense ratio is within 0.1%-2.5% (all 40 are) |

## dim_date

Built by `etl_pipeline.py`. One row per calendar day, covering every date in NAV, benchmark and transaction data.

| Column | Type | Description |
|---|---|---|
| date_id | INTEGER, PK | Date as YYYYMMDD, e.g. 20240131 |
| date | TEXT, unique | YYYY-MM-DD. Join key for the fact tables |
| year | INTEGER | Calendar year |
| quarter | INTEGER | Calendar quarter, 1-4 |
| month | INTEGER | 1-12 |
| month_name | TEXT | Jan-Dec |
| year_month | TEXT | YYYY-MM |
| day_of_week | TEXT | Mon-Sun |
| is_weekday | INTEGER | 1 for Mon-Fri |
| fiscal_year | TEXT | Indian fiscal year (April-March), e.g. FY2024-25 |

## fact_nav

Source: `02_nav_history.csv`. Daily NAV for all 40 schemes, 2022-01-03 to 2026-05-29.

| Column | Type | Description |
|---|---|---|
| amfi_code | TEXT, FK | Scheme |
| nav_date | TEXT (date), FK | NAV date (business day). Called `date` in clean_nav.csv |
| nav | REAL | Net asset value per unit, Rs. Always > 0 |
| daily_return | REAL | Added in cleaning. nav_t / nav_t-1 - 1, as a fraction. Null on each fund's first day |
| is_filled | flag | Added in cleaning. 1 if the NAV was forward-filled for a missing business day (0 rows in the current data) |

## fact_aum

Source: `03_aum_by_fund_house.csv`. AUM for the 10 fund houses at 9 snapshot dates: Mar and Sep 2022-2024, then Dec 2024, Mar 2025 and Dec 2025.

| Column | Type | Description |
|---|---|---|
| date | TEXT (date) | Snapshot date (quarter end) |
| fund_house | TEXT | AMC name, same values as dim_fund.fund_house |
| aum_lakh_crore | REAL | Fund-house AUM, Rs. lakh crore |
| aum_crore | REAL | Same AUM in Rs. crore (= aum_lakh_crore x 100,000) |
| num_schemes | INTEGER | Number of schemes the AMC runs |
| year | INTEGER | Added in cleaning |
| quarter | INTEGER | Added in cleaning |

## fact_sip_industry

Source: `04_monthly_sip_inflows.csv`. Industry-wide SIP data from AMFI monthly notes, Jan 2022 to Dec 2025.

| Column | Type | Description |
|---|---|---|
| month | TEXT, PK | YYYY-MM |
| month_start | TEXT (date) | Added in cleaning. First day of the month |
| sip_inflow_crore | REAL | Monthly SIP inflow, Rs. crore |
| active_sip_accounts_crore | REAL | Contributing SIP accounts, crore |
| new_sip_accounts_lakh | REAL | New SIP registrations in the month, lakh |
| sip_aum_lakh_crore | REAL | SIP assets under management, Rs. lakh crore |
| yoy_growth_pct | REAL | SIP inflow growth vs the same month a year earlier, %. Null for 2022 (no prior year) |

## fact_category_inflows

Source: `05_category_inflows.csv`. Net inflows by fund category for FY2024-25 (Apr 2024 to Mar 2025).

| Column | Type | Description |
|---|---|---|
| month | TEXT | YYYY-MM |
| month_start | TEXT (date) | Added in cleaning |
| category | TEXT | 12 categories, including Hybrid and Sectoral/Thematic, which have no schemes in dim_fund |
| net_inflow_crore | REAL | Net inflow (purchases minus redemptions), Rs. crore |

## fact_folio_count

Source: `06_industry_folio_count.csv`. Industry folio counts at 21 irregular months, Jan 2022 to Dec 2025.

| Column | Type | Description |
|---|---|---|
| month | TEXT, PK | YYYY-MM |
| month_start | TEXT (date) | Added in cleaning |
| total_folios_crore | REAL | All MF folios, crore |
| equity_folios_crore | REAL | Equity scheme folios, crore |
| debt_folios_crore | REAL | Debt scheme folios, crore |
| hybrid_folios_crore | REAL | Hybrid scheme folios, crore |
| others_folios_crore | REAL | Folios in all other schemes, crore. The four parts add up to the total |

## fact_performance

Source: `07_scheme_performance.csv`. One row of performance and risk metrics per scheme, as given in the dataset. Day 4 recomputes these from NAV history.

| Column | Type | Description |
|---|---|---|
| amfi_code | TEXT, PK, FK | Scheme |
| scheme_name | TEXT | Same as dim_fund |
| fund_house | TEXT | Same as dim_fund |
| sub_category | TEXT | Called `category` in the raw file. Renamed because it holds the sub-category |
| plan | TEXT | Regular / Direct |
| return_1yr_pct | REAL | 1-year absolute return, % |
| return_3yr_pct | REAL | 3-year CAGR, % |
| return_5yr_pct | REAL | 5-year CAGR, % |
| benchmark_3yr_pct | REAL | Benchmark 3-year CAGR, %. Not constant within one benchmark; see the Day 1 report |
| alpha | REAL | return_3yr_pct - benchmark_3yr_pct, percentage points |
| beta | REAL | Sensitivity to the benchmark (1.0 = moves with the market) |
| sharpe_ratio | REAL | (Return - risk-free rate) / volatility |
| sortino_ratio | REAL | (Return - risk-free rate) / downside volatility |
| std_dev_ann_pct | REAL | Annualised standard deviation of daily returns, % |
| max_drawdown_pct | REAL | Worst peak-to-trough fall, % (negative) |
| aum_crore | REAL | Scheme AUM, Rs. crore |
| expense_ratio_pct | REAL | % per year. Matches dim_fund for all rows |
| morningstar_rating | INTEGER | 1-5 stars (simulated) |
| risk_grade | TEXT | Matches dim_fund.risk_category for all rows |
| is_negative_sharpe | flag | Added in cleaning. 1 if Sharpe < 0 (none) |
| expense_ratio_in_range | flag | Added in cleaning. 1 if within 0.1%-2.5% |
| direct_below_regular | flag | Added in cleaning. 1 for a Direct plan whose 3-year return is below its Regular plan's. This is unexpected, because Direct plans cost less. 5 schemes |

## fact_transactions

Source: `08_investor_transactions.csv`. Simulated transactions for 5,000 investors, 2024-01-01 to 2025-05-30.

| Column | Type | Description |
|---|---|---|
| tx_id | TEXT, PK | Added in cleaning. TX000001..., ordered by date then investor |
| investor_id | TEXT | INV000001 to INV005000 |
| transaction_date | TEXT (date), FK | Transaction date |
| amfi_code | TEXT, FK | Scheme |
| transaction_type | TEXT | SIP / Lumpsum / Redemption (standardised) |
| amount_inr | INTEGER | Amount, Rs. Always > 0. SIP up to Rs. 60,000; lumpsum and redemption up to about Rs. 6 lakh |
| state | TEXT | 12 Indian states |
| city | TEXT | 24 cities |
| city_tier | TEXT | T30 (top 30 cities) / B30 (beyond top 30), per AMFI |
| age_group | TEXT | 18-25 / 26-35 / 36-45 / 46-55 / 56+ |
| gender | TEXT | Male / Female |
| annual_income_lakh | REAL | Investor's annual income, Rs. lakh |
| payment_mode | TEXT | UPI / Net Banking / Mandate / Cheque |
| kyc_status | TEXT | Verified / Pending |
| txn_month | TEXT | Added in cleaning. YYYY-MM |

Demographic fields (state to annual_income_lakh) are constant for each investor.

## fact_portfolio

Source: `09_portfolio_holdings.csv`. Top holdings for the 34 equity schemes as of 2025-12-31. Debt schemes have no holdings.

| Column | Type | Description |
|---|---|---|
| amfi_code | TEXT, FK | Scheme |
| stock_symbol | TEXT | NSE symbol |
| stock_name | TEXT | Company name |
| sector | TEXT | 14 sectors, e.g. Banking, IT, Pharma |
| weight_pct | REAL | Weight in the fund, %. A fund's listed holdings add up to 100%, so these are top holdings rescaled, not the full portfolio |
| market_value_cr | REAL | Value of the position, Rs. crore |
| current_price_inr | REAL | Stock price, Rs. |
| portfolio_date | TEXT (date) | Disclosure date (2025-12-31) |

## fact_benchmark

Source: `10_benchmark_indices.csv`. Daily closes for 7 indices, 2022-01-03 to 2026-05-29.

| Column | Type | Description |
|---|---|---|
| index_name | TEXT | NIFTY50, NIFTY100, NIFTY500, NIFTY_MIDCAP150, BSE_SMALLCAP, CRISIL_LIQUID, CRISIL_GILT |
| date | TEXT (date), FK | Business day |
| close_value | REAL | Index closing level |
| daily_return | REAL | Added in cleaning. close_t / close_t-1 - 1, as a fraction |

**Benchmark mapping.** dim_fund.benchmark uses full names (e.g. "NIFTY 100 TRI"). Some have no matching series here: NIFTY Large Midcap 250, NIFTY Midcap 50 and CRISIL Short Term Bond. Day 4 maps each fund to the closest available index.
