"""
API client module for fetching exchange rates from open.er-api.com.
Includes timeout handling and exponential backoff retry.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Dict, Any, Optional, Callable
from urllib.error import URLError, HTTPError
from urllib.request import Request, urlopen

logger = logging.getLogger(__name__)

API_URL_TEMPLATE = "https://open.er-api.com/v6/latest/{base}"
DEFAULT_TIMEOUT = 10.0
DEFAULT_MAX_RETRIES = 3
DEFAULT_BACKOFF_FACTOR = 1.5


def fetch_exchange_rates(
    base: str = "USD",
    max_retries: int = DEFAULT_MAX_RETRIES,
    backoff_factor: float = DEFAULT_BACKOFF_FACTOR,
    timeout: float = DEFAULT_TIMEOUT,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Dict[str, Any]:
    """
    Fetch the latest exchange rates for a given base currency from open.er-api.com.

    Args:
        base: The base currency code (e.g. 'USD').
        max_retries: Maximum number of request attempts.
        backoff_factor: Multiplier for exponential backoff between retries.
        timeout: HTTP socket timeout in seconds.
        sleep_fn: Sleep function (injectable for testing without real delays).

    Returns:
        A dictionary containing API response data including 'rates' and 'time_last_update_utc'.

    Raises:
        RuntimeError: When all retry attempts fail.
    """
    base_upper = base.strip().upper()
    url = API_URL_TEMPLATE.format(base=base_upper)
    headers = {
        "User-Agent": "DailyFxETL/1.0 (+https://github.com/daily-fx-etl)",
        "Accept": "application/json",
    }
    req = Request(url, headers=headers)

    last_error: Optional[Exception] = None

    for attempt in range(1, max_retries + 1):
        try:
            logger.info(
                "Fetching FX rates from %s (attempt %d/%d)...",
                url,
                attempt,
                max_retries,
            )
            with urlopen(req, timeout=timeout) as response:
                status_code = getattr(response, "status", 200)
                if status_code != 200:
                    raise HTTPError(
                        url,
                        status_code,
                        f"Non-200 HTTP status: {status_code}",
                        response.headers,
                        None,
                    )

                raw_bytes = response.read()
                data = json.loads(raw_bytes.decode("utf-8"))

                if data.get("result") != "success":
                    error_type = data.get("error-type", "Unknown API error")
                    raise ValueError(f"API returned failure result: {error_type}")

                if "rates" not in data or not isinstance(data["rates"], dict):
                    raise ValueError("API response missing 'rates' dictionary.")

                logger.info(
                    "Successfully fetched %d currency rates for base %s.",
                    len(data["rates"]),
                    base_upper,
                )
                return data

        except (URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
            last_error = exc
            logger.warning(
                "Attempt %d/%d failed with error: %s",
                attempt,
                max_retries,
                exc,
            )
            if attempt < max_retries:
                # Exponential backoff: backoff_factor^(attempt - 1)
                sleep_seconds = backoff_factor ** (attempt - 1)
                logger.info("Waiting %.2f seconds before retry...", sleep_seconds)
                sleep_fn(sleep_seconds)

    raise RuntimeError(
        f"Failed to fetch exchange rates for '{base_upper}' after {max_retries} attempts."
    ) from last_error
