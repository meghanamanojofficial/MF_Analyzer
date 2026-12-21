# tests/

`test_smoke.py` checks the key formulas (CAGR on trading days, max drawdown, VaR/CVaR, HHI), the recommender, the live-NAV merge, the weekly email (message structure and SMTP calls, mocked) and every API endpoint. It uses only `unittest`.

```bash
python run_pipeline.py
python -m unittest discover tests
```
