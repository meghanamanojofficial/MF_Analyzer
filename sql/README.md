# sql/

- `schema.sql`: the SQLite star schema. Dimensions `dim_fund` (40 schemes) and `dim_date` (calendar with Indian fiscal year); facts `fact_nav`, `fact_transactions`, `fact_performance`, `fact_portfolio`, `fact_benchmark`, `fact_aum`, `fact_sip_industry`, `fact_category_inflows`, `fact_folio_count`. Foreign keys and indexes included.
- `queries.sql`: 10 analytical queries (top funds by AUM, monthly average NAV, SIP YoY growth, transactions by state, low-cost funds, best fund per sub-category with a window function, AUM growth by fund house, transaction mix by city tier, sector allocation, funds beating their benchmark). Each starts with a `-- Q<n>: <title>` header.

`python scripts/etl_pipeline.py` builds `data/db/bluestock_mf.db` from the schema; `python scripts/run_queries.py` runs the queries and writes `reports/sql_query_results.md`.
