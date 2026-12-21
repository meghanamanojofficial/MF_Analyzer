-- Bluestock MF Capstone: SQLite schema (Day 2, Task 4)
-- Star schema: 2 dimensions (dim_fund, dim_date) and 9 fact tables.
-- Dates are stored as ISO text (YYYY-MM-DD), SQLite's standard date format.
-- Loaded by scripts/etl_pipeline.py into data/db/bluestock_mf.db.

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS fact_nav;
DROP TABLE IF EXISTS fact_transactions;
DROP TABLE IF EXISTS fact_performance;
DROP TABLE IF EXISTS fact_portfolio;
DROP TABLE IF EXISTS fact_benchmark;
DROP TABLE IF EXISTS fact_aum;
DROP TABLE IF EXISTS fact_sip_industry;
DROP TABLE IF EXISTS fact_category_inflows;
DROP TABLE IF EXISTS fact_folio_count;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_fund;

-- ---------------------------------------------------------------- dimensions

CREATE TABLE dim_fund (
    amfi_code           TEXT PRIMARY KEY,
    fund_house          TEXT NOT NULL,
    scheme_name         TEXT NOT NULL,
    category            TEXT NOT NULL CHECK (category IN ('Equity', 'Debt', 'Hybrid')),
    sub_category        TEXT NOT NULL,
    plan                TEXT NOT NULL CHECK (plan IN ('Regular', 'Direct')),
    launch_date         TEXT,
    benchmark           TEXT,
    expense_ratio_pct   REAL CHECK (expense_ratio_pct > 0),
    exit_load_pct       REAL,
    min_sip_amount      INTEGER,
    min_lumpsum_amount  INTEGER,
    fund_manager        TEXT,
    risk_category       TEXT,
    sebi_category_code  TEXT,
    expense_ratio_in_range  INTEGER          -- 1 if within 0.1%-2.5%
);

CREATE TABLE dim_date (
    date_id      INTEGER PRIMARY KEY,          -- YYYYMMDD
    date         TEXT NOT NULL UNIQUE,         -- YYYY-MM-DD
    year         INTEGER NOT NULL,
    quarter      INTEGER NOT NULL,
    month        INTEGER NOT NULL,
    month_name   TEXT NOT NULL,
    year_month   TEXT NOT NULL,                -- YYYY-MM
    day_of_week  TEXT NOT NULL,
    is_weekday   INTEGER NOT NULL CHECK (is_weekday IN (0, 1)),
    fiscal_year  TEXT NOT NULL                 -- Indian FY, e.g. FY2024-25
);

-- ---------------------------------------------------------------- facts

CREATE TABLE fact_nav (
    amfi_code     TEXT NOT NULL REFERENCES dim_fund (amfi_code),
    nav_date      TEXT NOT NULL REFERENCES dim_date (date),
    nav           REAL NOT NULL CHECK (nav > 0),
    daily_return  REAL,                        -- fraction, e.g. 0.0123 = 1.23%
    is_filled     INTEGER NOT NULL DEFAULT 0,  -- 1 if forward-filled for a holiday
    PRIMARY KEY (amfi_code, nav_date)
);

CREATE TABLE fact_transactions (
    tx_id               TEXT PRIMARY KEY,
    investor_id         TEXT NOT NULL,
    transaction_date    TEXT NOT NULL REFERENCES dim_date (date),
    amfi_code           TEXT NOT NULL REFERENCES dim_fund (amfi_code),
    transaction_type    TEXT NOT NULL CHECK (transaction_type IN ('SIP', 'Lumpsum', 'Redemption')),
    amount_inr          INTEGER NOT NULL CHECK (amount_inr > 0),
    state               TEXT,
    city                TEXT,
    city_tier           TEXT CHECK (city_tier IN ('T30', 'B30')),
    age_group           TEXT,
    gender              TEXT,
    annual_income_lakh  REAL,
    payment_mode        TEXT,
    kyc_status          TEXT CHECK (kyc_status IN ('Verified', 'Pending')),
    txn_month           TEXT
);

CREATE TABLE fact_performance (
    amfi_code               TEXT PRIMARY KEY REFERENCES dim_fund (amfi_code),
    scheme_name             TEXT,
    fund_house              TEXT,
    sub_category            TEXT,
    plan                    TEXT,
    return_1yr_pct          REAL,
    return_3yr_pct          REAL,
    return_5yr_pct          REAL,
    benchmark_3yr_pct       REAL,
    alpha                   REAL,
    beta                    REAL,
    sharpe_ratio            REAL,
    sortino_ratio           REAL,
    std_dev_ann_pct         REAL,
    max_drawdown_pct        REAL,
    aum_crore               REAL,
    expense_ratio_pct       REAL,
    morningstar_rating      INTEGER CHECK (morningstar_rating BETWEEN 1 AND 5),
    risk_grade              TEXT,
    is_negative_sharpe      INTEGER,
    expense_ratio_in_range  INTEGER,
    direct_below_regular    INTEGER
);

CREATE TABLE fact_portfolio (
    amfi_code          TEXT NOT NULL REFERENCES dim_fund (amfi_code),
    stock_symbol       TEXT NOT NULL,
    stock_name         TEXT,
    sector             TEXT,
    weight_pct         REAL CHECK (weight_pct BETWEEN 0 AND 100),
    market_value_cr    REAL,
    current_price_inr  REAL,
    portfolio_date     TEXT,
    PRIMARY KEY (amfi_code, stock_symbol)
);

CREATE TABLE fact_benchmark (
    index_name    TEXT NOT NULL,
    date          TEXT NOT NULL REFERENCES dim_date (date),
    close_value   REAL NOT NULL CHECK (close_value > 0),
    daily_return  REAL,
    PRIMARY KEY (index_name, date)
);

CREATE TABLE fact_aum (
    date            TEXT NOT NULL,
    fund_house      TEXT NOT NULL,
    aum_lakh_crore  REAL,
    aum_crore       REAL,
    num_schemes     INTEGER,
    year            INTEGER,
    quarter         INTEGER,
    PRIMARY KEY (date, fund_house)
);

CREATE TABLE fact_sip_industry (
    month                      TEXT PRIMARY KEY,   -- YYYY-MM
    month_start                TEXT NOT NULL,
    sip_inflow_crore           REAL,
    active_sip_accounts_crore  REAL,
    new_sip_accounts_lakh      REAL,
    sip_aum_lakh_crore         REAL,
    yoy_growth_pct             REAL
);

CREATE TABLE fact_category_inflows (
    month             TEXT NOT NULL,
    month_start       TEXT NOT NULL,
    category          TEXT NOT NULL,
    net_inflow_crore  REAL,
    PRIMARY KEY (month, category)
);

CREATE TABLE fact_folio_count (
    month                 TEXT PRIMARY KEY,
    month_start           TEXT NOT NULL,
    total_folios_crore    REAL,
    equity_folios_crore   REAL,
    debt_folios_crore     REAL,
    hybrid_folios_crore   REAL,
    others_folios_crore   REAL
);

-- ---------------------------------------------------------------- indexes

CREATE INDEX idx_nav_date            ON fact_nav (nav_date);
CREATE INDEX idx_tx_amfi_code        ON fact_transactions (amfi_code);
CREATE INDEX idx_tx_date             ON fact_transactions (transaction_date);
CREATE INDEX idx_tx_investor         ON fact_transactions (investor_id);
CREATE INDEX idx_tx_state            ON fact_transactions (state);
CREATE INDEX idx_benchmark_date      ON fact_benchmark (date);
CREATE INDEX idx_portfolio_sector    ON fact_portfolio (sector);
