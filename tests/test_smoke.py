"""Smoke tests for the metric formulas, the recommender and the Flask API.

Uses only the standard library (unittest). Needs the outputs of
`python run_pipeline.py`.

Run: python -m unittest discover tests
"""
import sys
import os
import unittest
from unittest import mock
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "api"))

import advanced_analytics as aa  # noqa: E402
import compute_metrics as cm  # noqa: E402
import recommender  # noqa: E402
import scheduled_nav_update as snu  # noqa: E402
import weekly_email_report as wer  # noqa: E402
from app import app  # noqa: E402


class TestFormulas(unittest.TestCase):
    def test_cagr_counts_trading_days(self):
        """A NAV growing 0.2% every trading day has a 1-year CAGR of 1.002^252 - 1."""
        idx = pd.bdate_range("2020-01-01", periods=300)
        prices = pd.Series(10 * 1.002 ** np.arange(300), index=idx)
        value, _ = cm.cagr(prices, 1)
        self.assertAlmostEqual(value, 1.002 ** 252 - 1, places=10)

    def test_max_drawdown(self):
        """Peak 100, trough 50 -> -50%."""
        s = pd.Series([80, 100, 70, 50, 90, 110], index=pd.bdate_range("2021-01-01", periods=6))
        self.assertAlmostEqual(cm.max_drawdown(s)["max_drawdown_pct"], -50.0)

    def test_var_and_cvar(self):
        """VaR is the 5th percentile and CVaR the mean of the returns at or below it."""
        r = pd.Series(np.arange(-50, 50) / 1000)        # -5.0% .. +4.9%
        var = aa.historical_var(r)
        self.assertAlmostEqual(var, np.percentile(r, 5))
        self.assertAlmostEqual(aa.historical_cvar(r), r[r <= var].mean())
        self.assertLess(aa.historical_cvar(r), var)

    def test_hhi_equal_weights(self):
        """4 sectors at 25% each -> HHI 0.25."""
        hold = pd.DataFrame({"amfi_code": ["1"] * 4, "sector": list("ABCD"), "weight_pct": [25.0] * 4})
        fund = pd.DataFrame({"amfi_code": ["1"], "scheme_name": ["X"], "category": ["Equity"],
                             "sub_category": ["Large Cap"], "plan": ["Direct"]})
        self.assertAlmostEqual(aa.sector_hhi(hold, fund)["hhi"].iloc[0], 0.25)


class TestNavMerge(unittest.TestCase):
    def test_merge_adds_new_dates_and_prefers_fresh_values(self):
        old = pd.DataFrame({"date": pd.to_datetime(["2026-01-01", "2026-01-02"]), "nav": [10.0, 11.0]})
        new = pd.DataFrame({"date": pd.to_datetime(["2026-01-02", "2026-01-05"]), "nav": [11.5, 12.0]})
        merged = snu.merge_nav(old, new)
        self.assertEqual(len(merged), 3)
        self.assertEqual(merged.loc[merged["date"] == "2026-01-02", "nav"].item(), 11.5)
        self.assertTrue(merged["date"].is_monotonic_increasing)

    def test_merge_without_existing_file(self):
        new = pd.DataFrame({"date": pd.to_datetime(["2026-01-05"]), "nav": [12.0]})
        self.assertIs(snu.merge_nav(None, new), new)


class TestWeeklyEmail(unittest.TestCase):
    def setUp(self):
        self.subject, self.html, self.text, self.chart = wer.build_report()

    def test_report_content(self):
        self.assertIn("Weekly performance report", self.html)
        self.assertIn("cid:NAVCHART", self.html)
        self.assertIn("Not investment advice", self.text)

    def test_message_has_text_html_and_inline_chart(self):
        msg = wer.build_message(self.subject, self.html, self.text, self.chart, "a@example.com", ["b@example.com"])
        types = [part.get_content_type() for part in msg.walk()]
        self.assertIn("text/plain", types)
        self.assertIn("text/html", types)
        self.assertIn("image/png", types)
        html = msg.get_body(("html",)).get_content()
        self.assertNotIn("cid:NAVCHART", html)

    def test_send_uses_starttls_and_login(self):
        env = {"SMTP_HOST": "smtp.example.com", "SMTP_PORT": "587", "SMTP_USER": "u", "SMTP_PASSWORD": "p"}
        msg = wer.build_message(self.subject, self.html, self.text, self.chart, "a@example.com", ["b@example.com"])
        with mock.patch.dict(os.environ, env), mock.patch("smtplib.SMTP") as smtp:
            wer.send(msg)
        server = smtp.return_value.__enter__.return_value
        server.starttls.assert_called_once()
        server.login.assert_called_once_with("u", "p")
        server.send_message.assert_called_once_with(msg)


class TestRecommender(unittest.TestCase):
    def test_grades_and_order(self):
        for risk, grades in recommender.RISK_MAP.items():
            picks = recommender.recommend(risk)
            self.assertEqual(len(picks), 3)
            self.assertTrue(picks["risk_grade"].isin(grades).all())
            self.assertTrue(picks["sharpe_ratio"].is_monotonic_decreasing)

    def test_bad_appetite(self):
        with self.assertRaises(ValueError):
            recommender.recommend("Aggressive")


class TestAPI(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def test_endpoints(self):
        self.assertEqual(self.client.get("/api/health").status_code, 200)
        funds = self.client.get("/api/funds?category=Equity").get_json()
        self.assertEqual(funds["count"], 34)
        code = funds["funds"][0]["amfi_code"]
        self.assertIn("risk", self.client.get(f"/api/funds/{code}").get_json())
        nav = self.client.get(f"/api/funds/{code}/nav?start=2026-01-01")
        self.assertEqual(nav.status_code, 200)
        rec = self.client.get("/api/recommend?risk=high").get_json()
        self.assertEqual(len(rec["recommendations"]), 3)

    def test_errors(self):
        self.assertEqual(self.client.get("/api/funds/000000").status_code, 404)
        self.assertEqual(self.client.get("/api/recommend?risk=x").status_code, 400)
        self.assertEqual(self.client.get("/api/funds/119551/nav?start=bad").status_code, 400)


if __name__ == "__main__":
    unittest.main()
