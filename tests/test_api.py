"""
Unit tests for fx_etl.api module: mock HTTP responses, retry handling, and error states.
"""

import io
import json
import unittest
from unittest.mock import patch, MagicMock
from urllib.error import URLError

from fx_etl.api import fetch_exchange_rates


class TestApiClient(unittest.TestCase):
    def setUp(self):
        self.mock_sleep = MagicMock()

    def test_fetch_exchange_rates_success(self):
        sample_payload = {
            "result": "success",
            "base_code": "USD",
            "time_last_update_utc": "Thu, 28 Nov 2026 00:02:30 +0000",
            "rates": {"VND": 25800.0, "EUR": 0.95, "JPY": 154.0},
        }
        mock_response = MagicMock()
        mock_response.status = 200
        mock_response.read.return_value = json.dumps(sample_payload).encode("utf-8")
        mock_response.__enter__.return_value = mock_response

        with patch("fx_etl.api.urlopen", return_value=mock_response) as mock_urlopen:
            data = fetch_exchange_rates(base="USD", sleep_fn=self.mock_sleep)

            self.assertEqual(data["result"], "success")
            self.assertEqual(data["rates"]["VND"], 25800.0)
            self.mock_sleep.assert_not_called()
            mock_urlopen.assert_called_once()

    def test_fetch_retry_then_success(self):
        sample_payload = {
            "result": "success",
            "base_code": "USD",
            "rates": {"VND": 25800.0},
        }
        mock_success = MagicMock()
        mock_success.status = 200
        mock_success.read.return_value = json.dumps(sample_payload).encode("utf-8")
        mock_success.__enter__.return_value = mock_success

        # First call fails with URLError, second call succeeds
        with patch(
            "fx_etl.api.urlopen",
            side_effect=[URLError("Connection refused"), mock_success],
        ) as mock_urlopen:
            data = fetch_exchange_rates(
                base="USD",
                max_retries=3,
                backoff_factor=2.0,
                sleep_fn=self.mock_sleep,
            )

            self.assertEqual(data["result"], "success")
            self.assertEqual(mock_urlopen.call_count, 2)
            self.assertEqual(self.mock_sleep.call_count, 1)
            # 2.0 ^ (1 - 1) = 1.0 second
            self.mock_sleep.assert_called_once_with(1.0)

    def test_fetch_max_retries_exceeded(self):
        with patch(
            "fx_etl.api.urlopen",
            side_effect=URLError("Network unreachable"),
        ) as mock_urlopen:
            with self.assertRaises(RuntimeError) as ctx:
                fetch_exchange_rates(
                    base="USD",
                    max_retries=3,
                    backoff_factor=1.5,
                    sleep_fn=self.mock_sleep,
                )

            self.assertIn("Failed to fetch exchange rates", str(ctx.exception))
            self.assertEqual(mock_urlopen.call_count, 3)
            # Sleep called twice: for attempt 1 and attempt 2
            self.assertEqual(self.mock_sleep.call_count, 2)

    def test_api_returns_error_result(self):
        error_payload = {
            "result": "error",
            "error-type": "unsupported-code",
        }
        mock_response = MagicMock()
        mock_response.status = 200
        mock_response.read.return_value = json.dumps(error_payload).encode("utf-8")
        mock_response.__enter__.return_value = mock_response

        with patch("fx_etl.api.urlopen", return_value=mock_response) as mock_urlopen:
            with self.assertRaises(RuntimeError) as ctx:
                fetch_exchange_rates(
                    base="INVALID",
                    max_retries=2,
                    sleep_fn=self.mock_sleep,
                )

            self.assertIn("Failed to fetch exchange rates", str(ctx.exception))
            self.assertEqual(mock_urlopen.call_count, 2)
            self.assertEqual(self.mock_sleep.call_count, 1)


if __name__ == "__main__":
    unittest.main()
