# Power BI build spec: `bluestock_mf_dashboard.pbix`

A page-by-page spec for building the Day 5 dashboard in Power BI Desktop (Windows). Every visual on the Streamlit app (`dashboard/app.py`) has a matching visual here, so the screenshots in `dashboard/screenshots/` show the intended layout.

> **Data caveat (put this on page 2 as a text box).** The dataset is simulated. Fund NAV returns are uncorrelated with each other and with every benchmark, so beta ≈ 0 and alpha is not meaningful. Fund metrics come from the NAV history (Day 4), not from file 07.

## 1. Load the data

1. Run `python dashboard/prepare_dashboard_data.py` (it is also run by `python run_pipeline.py`).
2. In Power BI: **Get Data > Text/CSV** and load each file from `dashboard/data/`. (Alternatively connect to `data/db/bluestock_mf.db` through the SQLite ODBC driver, but the CSVs are already shaped for the visuals.)
3. In Power Query set types: every `date`, `month_start` and `transaction_date` column to **Date**, `amfi_code` to **Text**, and every `_pct`, `_crore`, `_inr` column to **Decimal number**.

| Table | Grain | Used on |
|---|---|---|
| `fund_dim` | 1 row per scheme (40) | slicers, relationships |
| `fund_scorecard` | 1 row per scheme | page 2 |
| `nav_vs_benchmark` | scheme x trading day (46,000) | page 2 drill-through |
| `industry_aum` | fund house x quarter (90) | page 1 |
| `folio_count` | month (21) | page 1 |
| `sip_market` | month (48) | pages 1 and 4 |
| `category_inflows` | category x month (144) | page 4 |
| `transactions` | transaction (32,778) | page 3 |
| `kpi_summary` | KPI (5) | reference values for checking the cards |

## 2. Model

- `fund_dim[amfi_code]` 1 → * `fund_scorecard[amfi_code]`, `nav_vs_benchmark[amfi_code]`, `transactions[amfi_code]` (single direction).
- Add a **Date** table: `Date = CALENDAR(DATE(2022,1,1), DATE(2026,5,31))` with `Year = YEAR([Date])`, `Month = FORMAT([Date],"MMM yyyy")`, `MonthStart = DATE(YEAR([Date]),MONTH([Date]),1)`, `FiscalYear = "FY" & RIGHT(YEAR([Date]) + IF(MONTH([Date]) >= 4, 1, 0), 2)`. Mark it as the date table and relate it to `industry_aum[date]`, `sip_market[month_start]`, `folio_count[month_start]`, `category_inflows[month_start]` and `transactions[transaction_date]`.

## 3. Measures (DAX)

```DAX
Latest AUM Date = MAX ( industry_aum[date] )
Total AUM (L Cr) = CALCULATE ( SUM ( industry_aum[aum_lakh_crore] ), industry_aum[date] = [Latest AUM Date] )
Schemes = CALCULATE ( SUM ( industry_aum[num_schemes] ), industry_aum[date] = [Latest AUM Date] )
Latest SIP Inflow (Cr) = CALCULATE ( SUM ( sip_market[sip_inflow_crore] ), LASTDATE ( sip_market[month_start] ) )
Latest Folios (Cr) = CALCULATE ( SUM ( folio_count[total_folios_crore] ), LASTDATE ( folio_count[month_start] ) )
SIP Accounts (Cr) = CALCULATE ( SUM ( sip_market[active_sip_accounts_crore] ), LASTDATE ( sip_market[month_start] ) )
SIP Accounts YoY % =
    VAR cur = [SIP Accounts (Cr)]
    VAR prev = CALCULATE ( [SIP Accounts (Cr)], SAMEPERIODLASTYEAR ( 'Date'[Date] ) )
    RETURN DIVIDE ( cur - prev, prev ) * 100
Transactions = COUNTROWS ( transactions )
Investors = DISTINCTCOUNT ( transactions[investor_id] )
Gross Amount (Cr) = SUM ( transactions[amount_inr] ) / 1e7
Avg SIP Amount = CALCULATE ( AVERAGE ( transactions[amount_inr] ), transactions[transaction_type] = "SIP" )
Net Inflow (Cr) = SUM ( category_inflows[net_inflow_crore] )
Median 3Y CAGR = MEDIAN ( fund_scorecard[cagr_3yr_pct] )
Median Sharpe = MEDIAN ( fund_scorecard[sharpe_ratio] )
SIP Indexed = DIVIDE ( SUM ( sip_market[sip_inflow_crore] ), CALCULATE ( SUM ( sip_market[sip_inflow_crore] ), FIRSTDATE ( ALLSELECTED ( sip_market[month_start] ) ) ) ) * 100
Nifty Indexed = DIVIDE ( SUM ( sip_market[nifty50_close] ), CALCULATE ( SUM ( sip_market[nifty50_close] ), FIRSTDATE ( ALLSELECTED ( sip_market[month_start] ) ) ) ) * 100
```

Expected values with no slicers (check against `kpi_summary.csv`): Total AUM ₹62.74 L Cr, SIP inflow ₹31,002 Cr (Dec 2025), folios 26.12 Cr, schemes 1,522, SIP accounts YoY +10.0%. The brief quotes ₹81 L Cr and 1,908 schemes; those are whole-industry figures, while this dataset holds only the top 10 fund houses. Say so in a subtitle.

## 4. Theme

Import a JSON theme with `dataColors` in this fixed order: `#257de0 #f47230 #00b894 #f2a600 #ee7fac #008a17 #6a4ce2 #ec4647`. Background white, gridlines `#ebebeb`, text `#191919`, secondary text `#666666`. Add the Bluestock logo top-left on every page and a 6 px blue (`#257de0`) bar beside each page title.

## 5. Pages

### Page 1: Industry Overview
| Visual | Fields | Notes |
|---|---|---|
| 4 KPI cards | Total AUM (L Cr), Latest SIP Inflow (Cr), Latest Folios (Cr), Schemes | Format ₹ with 2 decimals |
| Line / area chart | `Date[Date]` (axis), Total AUM by quarter = `SUM(industry_aum[aum_lakh_crore])` | Jan 2022 to Dec 2025 |
| Bar chart (horizontal) | `industry_aum[fund_house]`, `SUM(aum_lakh_crore)` | Top N filter = 10, latest quarter, data labels on |
| Stacked column | `folio_count[month_start]`, equity/debt/hybrid/others folios | |
| **Slicers** | `industry_aum[fund_house]` (dropdown, multi), `Date[Year]` (between) | |

### Page 2: Fund Performance
| Visual | Fields | Notes |
|---|---|---|
| 4 KPI cards | count of funds, Median 3Y CAGR, Median Sharpe, max `score_0_100` | |
| Scatter | X `cagr_3yr_pct`, Y `volatility_3yr_pct`, Size `aum_crore`, Legend `category`, Details `short_name` | max 3 colours |
| Bar | `sub_category`, median `sharpe_ratio` | conditional colour: red if < 0 |
| Table | rank, `short_name`, `sub_category`, `plan`, 3Y CAGR, volatility, Sharpe, max DD, expense, AUM, risk grade, score | sortable; data bars on score |
| **Slicers** | `fund_dim[fund_house]`, `fund_dim[category]`, `fund_dim[sub_category]`, `fund_dim[plan]` | |
| **Drill-through page "Fund NAV"** | Line: `nav_vs_benchmark[date]`, `nav_indexed` and `benchmark_indexed`; drill-through field `fund_dim[short_name]` | Right-click a table row > Drill through > Fund NAV. Add the back button. |
| Tooltip page | small card with expense ratio, max drawdown, risk grade, Morningstar rating | set as tooltip on the scatter |

### Page 3: Investor Analytics
| Visual | Fields | Notes |
|---|---|---|
| 4 KPI cards | Investors, Transactions, Gross Amount (Cr), Avg SIP Amount | |
| Bar (or filled map) | `transactions[state]`, Gross Amount (Cr) | a filled map needs the Indian state names, which match as-is |
| Donut | `transaction_type`, Transactions | SIP blue, Lumpsum orange, Redemption red |
| Column | `age_group`, Avg SIP Amount | |
| Line | `transactions[txn_month]`, Transactions, legend `transaction_type` | |
| **Slicers** | `state`, `age_group`, `city_tier` (buttons), `transaction_type` | |

### Page 4: SIP & Market Trends
| Visual | Fields | Notes |
|---|---|---|
| 4 KPI cards | Latest SIP Inflow, SIP growth over selected range, SIP Accounts with YoY %, Nifty 50 change | |
| SIP vs Nifty 50 | Column `SIP Indexed` + line `Nifty Indexed` on **one** axis (start = 100) | see note below |
| Matrix heatmap | rows `category`, columns `month`, values Net Inflow (Cr), background colour scale white → `#123f78` | |
| Bar | `category`, Net Inflow (Cr), filter `Date[FiscalYear] = "FY25"`, Top N = 5 | |
| **Slicers** | `Date[Year]` (between), `category_inflows[category]` | |

**Why no dual axis.** The brief asks for SIP inflow (bars) and Nifty 50 (line) on two y-axes. With two independent axes, the chosen axis ranges, not the data, decide how closely the two series appear to move together. Indexing both to 100 at the first selected month puts them on one honest scale. If a reviewer insists on the brief's version, use the "Line and clustered column" visual with the secondary axis, and state both axis ranges in the subtitle.

### Page 5 (optional): Projections
Monte Carlo results from Day 6, for all 40 funds. Import `monte_carlo_bands.csv` (growth of ₹1 about every month for 5 years: `p5`, `p25`, `p50`, `p75`, `p95`, `prob_loss_pct`) and `monte_carlo_summary.csv` (year-end values of ₹1 lakh), both related to `fund_dim` on `amfi_code`.

| Visual | Fields | Notes |
|---|---|---|
| What-if parameter | `Investment` (1,000 to 1,00,00,000, default 1,00,000) | `Value p50 = SUM(monte_carlo_bands[p50]) * Investment[Investment Value]`, same for p5/p25/p75/p95 |
| Area/line chart | X `years`; Y the five scaled percentiles | shade p5-p95 and p25-p75, median as a line |
| 4 KPI cards | median, p5 and p95 at the horizon; `prob_loss_pct` | filter `years` = horizon |
| Dot plot / bar | `short_name`, `median_value_inr` for the selected sub-category, year = horizon | highlight the selected fund |
| **Slicers** | `fund_dim[sub_category]`, `fund_dim[short_name]` (single select), horizon `years` (1-5) | |

### Page 6 (optional): Portfolio Optimiser
Power BI can't run the optimiser, so show the Day 6 results for the default 5 funds from `reports/advanced/`: `random_portfolios.csv` (grey scatter, volatility vs return), `efficient_frontier.csv` (line), `portfolio_summary.csv` (two highlighted points and a table) and `optimal_portfolios.csv` (weights bar chart, with a slicer on portfolio type). For a live frontier on user-chosen funds, use a Python visual that calls `advanced_analytics.markowitz`, or point users to the Streamlit page.

## 6. Export

File > Export > PDF for `Dashboard.pdf`, and File > Export > PowerPoint or a screen capture for one PNG per page. Save as `dashboard/bluestock_mf_dashboard.pbix`.
