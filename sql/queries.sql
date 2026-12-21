-- Bluestock MF Capstone: 10 analytical queries (Day 2, Task 6)
-- Database: data/db/bluestock_mf.db (built by scripts/etl_pipeline.py)
-- Run all with results: python scripts/run_queries.py  -> reports/sql_query_results.md
-- Each query starts with a "-- Q<n>: <title>" line; run_queries.py splits on it.

-- Q1: Top 5 funds by AUM
SELECT p.scheme_name,
       f.fund_house,
       p.sub_category,
       p.aum_crore
FROM fact_performance p
JOIN dim_fund f ON f.amfi_code = p.amfi_code
ORDER BY p.aum_crore DESC
LIMIT 5;

-- Q2: Average NAV per month (all 40 funds, last 12 months of data)
SELECT d.year_month,
       ROUND(AVG(n.nav), 2)   AS avg_nav,
       COUNT(DISTINCT n.amfi_code) AS funds,
       COUNT(*)               AS nav_rows
FROM fact_nav n
JOIN dim_date d ON d.date = n.nav_date
GROUP BY d.year_month
ORDER BY d.year_month DESC
LIMIT 12;

-- Q3: SIP inflow YoY growth by calendar year
WITH yearly AS (
    SELECT SUBSTR(month, 1, 4) AS year,
           SUM(sip_inflow_crore) AS total_sip_crore,
           COUNT(*) AS months
    FROM fact_sip_industry
    GROUP BY year
)
SELECT year,
       months,
       total_sip_crore,
       LAG(total_sip_crore) OVER (ORDER BY year) AS prev_year_crore,
       ROUND(100.0 * (total_sip_crore - LAG(total_sip_crore) OVER (ORDER BY year))
             / LAG(total_sip_crore) OVER (ORDER BY year), 2) AS yoy_growth_pct
FROM yearly
ORDER BY year;

-- Q4: Transactions by state
SELECT state,
       COUNT(*) AS transactions,
       COUNT(DISTINCT investor_id) AS investors,
       ROUND(SUM(amount_inr) / 1e7, 2) AS total_amount_crore,
       ROUND(AVG(CASE WHEN transaction_type = 'SIP' THEN amount_inr END), 0) AS avg_sip_inr
FROM fact_transactions
GROUP BY state
ORDER BY total_amount_crore DESC;

-- Q5: Funds with expense ratio below 1%
SELECT amfi_code,
       scheme_name,
       plan,
       sub_category,
       expense_ratio_pct
FROM dim_fund
WHERE expense_ratio_pct < 1.0
ORDER BY expense_ratio_pct;

-- Q6: Best fund per sub-category by 3-year return (window function)
WITH ranked AS (
    SELECT sub_category,
           scheme_name,
           return_3yr_pct,
           sharpe_ratio,
           RANK() OVER (PARTITION BY sub_category ORDER BY return_3yr_pct DESC) AS rnk,
           COUNT(*) OVER (PARTITION BY sub_category) AS funds_in_category
    FROM fact_performance
)
SELECT sub_category, funds_in_category, scheme_name, return_3yr_pct, sharpe_ratio
FROM ranked
WHERE rnk = 1
ORDER BY return_3yr_pct DESC;

-- Q7: Fund house AUM growth, first vs latest snapshot
WITH bounds AS (
    SELECT MIN(date) AS first_date, MAX(date) AS last_date FROM fact_aum
)
SELECT a1.fund_house,
       a1.aum_lakh_crore AS aum_mar2022_lakh_cr,
       a2.aum_lakh_crore AS aum_dec2025_lakh_cr,
       ROUND(100.0 * (a2.aum_lakh_crore - a1.aum_lakh_crore) / a1.aum_lakh_crore, 1) AS growth_pct,
       ROUND(100.0 * (POWER(a2.aum_lakh_crore / a1.aum_lakh_crore,
             1.0 / ((JULIANDAY(b.last_date) - JULIANDAY(b.first_date)) / 365.25)) - 1), 1) AS cagr_pct
FROM fact_aum a1
JOIN bounds b ON a1.date = b.first_date
JOIN fact_aum a2 ON a2.fund_house = a1.fund_house AND a2.date = b.last_date
ORDER BY aum_dec2025_lakh_cr DESC;

-- Q8: Transaction mix by type and city tier
SELECT city_tier,
       transaction_type,
       COUNT(*) AS transactions,
       ROUND(SUM(amount_inr) / 1e7, 2) AS amount_crore,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY city_tier), 1) AS pct_of_tier_txns
FROM fact_transactions
GROUP BY city_tier, transaction_type
ORDER BY city_tier, transactions DESC;

-- Q9: Sector allocation across all equity fund holdings
SELECT sector,
       COUNT(DISTINCT amfi_code) AS funds_holding,
       COUNT(*) AS positions,
       ROUND(SUM(weight_pct) / (SELECT COUNT(DISTINCT amfi_code) FROM fact_portfolio), 2) AS avg_weight_pct
FROM fact_portfolio
GROUP BY sector
ORDER BY avg_weight_pct DESC;

-- Q10: Funds that beat their benchmark by more than 1.5 pp over 3 years, with risk
SELECT p.scheme_name,
       f.benchmark,
       p.return_3yr_pct,
       p.benchmark_3yr_pct,
       p.alpha,
       p.std_dev_ann_pct,
       p.risk_grade
FROM fact_performance p
JOIN dim_fund f ON f.amfi_code = p.amfi_code
WHERE p.alpha > 1.5
ORDER BY p.alpha DESC;
