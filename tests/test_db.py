"""
Tests for fx_etl.db module, focusing on schema creation, idempotency, and queries.
"""

import sqlite3
import unittest
from fx_etl.db import (
    init_db,
    save_rates,
    get_rates_for_date,
    has_rates_for_date,
    get_closest_prior_date,
)


class TestDatabaseLayer(unittest.TestCase):
    def setUp(self):
        # Use an in-memory SQLite database for fast and isolated tests
        self.conn = sqlite3.connect(":memory:")
        init_db(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_init_db_creates_table_and_index(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='fx_rates';")
        self.assertIsNotNone(cursor.fetchone())

        cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='idx_fx_date_currency';")
        self.assertIsNotNone(cursor.fetchone())

    def test_save_rates_idempotency(self):
        """
        Verify that saving rates multiple times for the same date and currencies
        does NOT duplicate rows (idempotency), but updates the rate and fetched_at.
        """
        rate_date = "2026-11-28"
        base = "USD"
        initial_rates = {"VND": 25800.0, "EUR": 0.95}

        # First run: save 2 rates
        count_inserted = save_rates(
            rates=initial_rates,
            base_currency=base,
            rate_date=rate_date,
            fetched_at="2026-11-28 07:00:00",
            conn=self.conn,
        )
        self.assertEqual(count_inserted, 2)

        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM fx_rates WHERE rate_date = ?", (rate_date,))
        self.assertEqual(cursor.fetchone()[0], 2)

        # Second run on the same day with updated rate and timestamp
        updated_rates = {"VND": 25850.0, "EUR": 0.95}
        count_updated = save_rates(
            rates=updated_rates,
            base_currency=base,
            rate_date=rate_date,
            fetched_at="2026-11-28 12:00:00",
            conn=self.conn,
        )
        self.assertEqual(count_updated, 2)

        # Ensure total records is STILL 2, NOT 4!
        cursor.execute("SELECT COUNT(*) FROM fx_rates WHERE rate_date = ?", (rate_date,))
        self.assertEqual(cursor.fetchone()[0], 2)

        # Check that VND rate and timestamp got updated
        rates = get_rates_for_date(rate_date, base_currency=base, conn=self.conn)
        self.assertEqual(rates["VND"]["rate"], 25850.0)
        self.assertEqual(rates["VND"]["fetched_at"], "2026-11-28 12:00:00")

    def test_has_rates_for_date(self):
        rate_date = "2026-11-28"
        self.assertFalse(has_rates_for_date(rate_date, base_currency="USD", conn=self.conn))

        save_rates(
            rates={"VND": 25800.0},
            base_currency="USD",
            rate_date=rate_date,
            fetched_at="2026-11-28 07:00:00",
            conn=self.conn,
        )
        self.assertTrue(has_rates_for_date(rate_date, base_currency="USD", conn=self.conn))

    def test_get_closest_prior_date(self):
        base = "USD"
        # Seed dates: 2026-11-20 and 2026-11-28
        save_rates(
            rates={"VND": 25700.0},
            base_currency=base,
            rate_date="2026-11-20",
            fetched_at="2026-11-20 07:00:00",
            conn=self.conn,
        )
        save_rates(
            rates={"VND": 25850.0},
            base_currency=base,
            rate_date="2026-11-28",
            fetched_at="2026-11-28 07:00:00",
            conn=self.conn,
        )

        # If asking for 2026-11-21 (Saturday with no data), closest prior date is 2026-11-20
        prior_date = get_closest_prior_date("2026-11-21", base_currency=base, conn=self.conn)
        self.assertEqual(prior_date, "2026-11-20")

        # If asking for 2026-11-20 exactly, returns 2026-11-20
        exact_date = get_closest_prior_date("2026-11-20", base_currency=base, conn=self.conn)
        self.assertEqual(exact_date, "2026-11-20")

        # If asking for a date before any data (e.g. 2026-11-01), returns None
        none_date = get_closest_prior_date("2026-11-01", base_currency=base, conn=self.conn)
        self.assertIsNone(none_date)


if __name__ == "__main__":
    unittest.main()
