"""
Unit tests for fx_etl.service module: ETL orchestration, comparison analytics, and status checks.
"""

import sqlite3
import unittest
from datetime import date, timedelta
from unittest.mock import patch

from fx_etl.db import init_db, save_rates
from fx_etl.service import (
    run_fetch_pipeline,
    compare_rates,
    get_status,
    DEFAULT_TARGET_CURRENCIES,
)


class TestServiceLayer(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        init_db(self.conn)

    def tearDown(self):
        self.conn.close()

    @patch("fx_etl.service.fetch_exchange_rates")
    def test_run_fetch_pipeline(self, mock_fetch):
        mock_fetch.return_value = {
            "result": "success",
            "base_code": "USD",
            "time_last_update_utc": "Thu, 28 Nov 2026 00:02:30 +0000",
            "rates": {
                "VND": 25800.0,
                "EUR": 0.95,
                "JPY": 154.0,
                "GBP": 0.79,
                "AUD": 1.55,
            },
        }

        # Run fetch pipeline with custom targets (only VND and EUR)
        result = run_fetch_pipeline(
            base="USD",
            targets=["VND", "EUR"],
            today_date="2026-11-28",
            conn=self.conn,
        )

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["count"], 2)
        self.assertIn("VND", result["rates"])
        self.assertIn("EUR", result["rates"])
        self.assertNotIn("AUD", result["rates"])

        # Verify saved in DB
        status = get_status(base="USD", target_date="2026-11-28", conn=self.conn)
        self.assertTrue(status["has_data"])
        self.assertEqual(status["count"], 2)

    def test_compare_rates_exact_days(self):
        base = "USD"
        today = "2026-11-28"
        past = "2026-11-21"  # Exactly 7 days before

        # Seed past rates
        save_rates(
            rates={"VND": 25000.0, "EUR": 1.00, "JPY": 150.0},
            base_currency=base,
            rate_date=past,
            fetched_at=f"{past} 07:00:00",
            conn=self.conn,
        )
        # Seed today rates
        save_rates(
            rates={"VND": 25500.0, "EUR": 0.90, "JPY": 150.0},
            base_currency=base,
            rate_date=today,
            fetched_at=f"{today} 07:00:00",
            conn=self.conn,
        )

        report = compare_rates(
            base=base,
            targets=["VND", "EUR", "JPY"],
            days_ago=7,
            today_date=today,
            conn=self.conn,
        )

        self.assertEqual(report["today_date"], today)
        self.assertEqual(report["past_date"], past)
        self.assertTrue(report["is_exact_days"])

        comp_dict = {item["target"]: item for item in report["comparisons"]}

        # VND: 25500 vs 25000 -> delta +500, +2.0%
        self.assertEqual(comp_dict["VND"]["delta"], 500.0)
        self.assertAlmostEqual(comp_dict["VND"]["pct_change"], 2.0, places=2)
        self.assertEqual(comp_dict["VND"]["trend"], "up")

        # EUR: 0.90 vs 1.00 -> delta -0.10, -10.0%
        self.assertAlmostEqual(comp_dict["EUR"]["delta"], -0.10, places=4)
        self.assertAlmostEqual(comp_dict["EUR"]["pct_change"], -10.0, places=2)
        self.assertEqual(comp_dict["EUR"]["trend"], "down")

        # JPY: 150 vs 150 -> delta 0, 0.0%
        self.assertEqual(comp_dict["JPY"]["delta"], 0.0)
        self.assertAlmostEqual(comp_dict["JPY"]["pct_change"], 0.0, places=2)
        self.assertEqual(comp_dict["JPY"]["trend"], "flat")

    def test_compare_rates_fallback_weekend(self):
        base = "USD"
        today = "2026-11-28"
        # 7 days ago is 2026-11-21 (Saturday - empty). The closest available is 2026-11-20 (Friday).
        closest = "2026-11-20"

        save_rates(
            rates={"VND": 25000.0},
            base_currency=base,
            rate_date=closest,
            fetched_at=f"{closest} 07:00:00",
            conn=self.conn,
        )
        save_rates(
            rates={"VND": 25250.0},
            base_currency=base,
            rate_date=today,
            fetched_at=f"{today} 07:00:00",
            conn=self.conn,
        )

        report = compare_rates(
            base=base,
            targets=["VND"],
            days_ago=7,
            today_date=today,
            conn=self.conn,
        )

        self.assertEqual(report["past_date"], closest)
        self.assertFalse(report["is_exact_days"])  # Fallback was used
        self.assertEqual(len(report["comparisons"]), 1)
        self.assertEqual(report["comparisons"][0]["delta"], 250.0)

    def test_compare_rates_no_past_history(self):
        base = "USD"
        today = "2026-11-28"

        save_rates(
            rates={"VND": 25800.0},
            base_currency=base,
            rate_date=today,
            fetched_at=f"{today} 07:00:00",
            conn=self.conn,
        )

        report = compare_rates(
            base=base,
            targets=["VND"],
            days_ago=7,
            today_date=today,
            conn=self.conn,
        )

        self.assertIsNone(report["past_date"])
        self.assertEqual(len(report["comparisons"]), 1)
        self.assertIsNone(report["comparisons"][0]["past_rate"])
        self.assertIsNone(report["comparisons"][0]["delta"])
        self.assertIsNone(report["comparisons"][0]["pct_change"])


if __name__ == "__main__":
    unittest.main()
