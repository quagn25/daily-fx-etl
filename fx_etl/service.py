"""
Service layer module orchestrating the FX ETL pipeline, rate comparisons, and status reporting.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional

from fx_etl.api import fetch_exchange_rates
from fx_etl.db import (
    init_db,
    save_rates,
    get_rates_for_date,
    has_rates_for_date,
    get_closest_prior_date,
    get_connection,
)

logger = logging.getLogger(__name__)

DEFAULT_TARGET_CURRENCIES = ["VND", "EUR", "JPY", "GBP"]


def run_fetch_pipeline(
    base: str = "USD",
    targets: Optional[List[str]] = None,
    today_date: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """
    Execute the ETL fetch pipeline:
    1. Initialize database if needed.
    2. Call the external FX rates API.
    3. Filter desired target currencies.
    4. Save to SQLite with idempotent upsert.

    Returns:
        Summary dict containing execution details.
    """
    base_upper = base.strip().upper()
    target_currencies = (
        [t.strip().upper() for t in targets]
        if targets
        else DEFAULT_TARGET_CURRENCIES
    )

    # 1. Init DB
    init_db(conn if conn else db_path)

    # 2. Fetch API data
    api_data = fetch_exchange_rates(base=base_upper)
    all_rates = api_data.get("rates", {})

    # Determine date
    rate_date = today_date or datetime.now().strftime("%Y-%m-%d")
    fetched_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 3. Filter targets
    filtered_rates: Dict[str, float] = {}
    for code in target_currencies:
        if code in all_rates:
            filtered_rates[code] = float(all_rates[code])
        else:
            logger.warning("Target currency '%s' not found in API response.", code)

    # 4. Idempotent save
    saved_count = save_rates(
        rates=filtered_rates,
        base_currency=base_upper,
        rate_date=rate_date,
        fetched_at=fetched_at,
        conn=conn,
        db_path=db_path,
    )

    return {
        "status": "success",
        "base": base_upper,
        "date": rate_date,
        "fetched_at": fetched_at,
        "count": saved_count,
        "rates": filtered_rates,
    }


def compare_rates(
    base: str = "USD",
    targets: Optional[List[str]] = None,
    days_ago: int = 7,
    today_date: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """
    Compare today's FX rates with rates from N days ago (default 7).
    If exactly N days ago has no data (e.g. weekend/holiday), automatically falls back
    to the closest prior available date.

    Returns:
        Structured dictionary with comparative metrics (delta, pct_change, trend).
    """
    init_db(conn if conn else db_path)

    base_upper = base.strip().upper()
    cur_date_str = today_date or datetime.now().strftime("%Y-%m-%d")
    cur_date = datetime.strptime(cur_date_str, "%Y-%m-%d").date()

    expected_past_date = cur_date - timedelta(days=days_ago)
    expected_past_str = expected_past_date.strftime("%Y-%m-%d")

    # Retrieve today's rates
    today_rates = get_rates_for_date(cur_date_str, base_currency=base_upper, conn=conn, db_path=db_path)
    if not today_rates:
        raise ValueError(
            f"No exchange rates found for base '{base_upper}' on today's date ({cur_date_str}). "
            "Please run 'fetch' first."
        )

    # Find past date (closest on or before expected_past_str)
    past_date_str = get_closest_prior_date(
        target_date=expected_past_str,
        base_currency=base_upper,
        conn=conn,
        db_path=db_path,
    )

    past_rates = (
        get_rates_for_date(past_date_str, base_currency=base_upper, conn=conn, db_path=db_path)
        if past_date_str
        else {}
    )

    # Determine currencies to report
    target_currencies = (
        [t.strip().upper() for t in targets]
        if targets
        else [c for c in DEFAULT_TARGET_CURRENCIES if c in today_rates]
    )
    if not target_currencies:
        target_currencies = sorted(list(today_rates.keys()))

    comparisons: List[Dict[str, Any]] = []
    for code in target_currencies:
        today_info = today_rates.get(code)
        if not today_info:
            continue

        today_val = today_info["rate"]
        past_info = past_rates.get(code) if past_rates else None

        if past_info is not None:
            past_val = past_info["rate"]
            delta = today_val - past_val
            pct_change = ((today_val - past_val) / past_val) * 100.0 if past_val != 0 else 0.0

            if round(pct_change, 2) == 0.0:
                trend = "flat"
            elif delta > 0:
                trend = "up"
            else:
                trend = "down"
        else:
            past_val = None
            delta = None
            pct_change = None
            trend = "unknown"

        comparisons.append({
            "target": code,
            "today_rate": today_val,
            "past_rate": past_val,
            "delta": delta,
            "pct_change": pct_change,
            "trend": trend,
        })

    return {
        "base": base_upper,
        "today_date": cur_date_str,
        "past_date": past_date_str,
        "days_requested": days_ago,
        "expected_past_date": expected_past_str,
        "is_exact_days": (past_date_str == expected_past_str),
        "comparisons": comparisons,
    }


def get_status(
    base: str = "USD",
    target_date: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[Path | str] = None,
) -> Dict[str, Any]:
    """
    Check if FX rates exist for a given date and return overview status.
    """
    init_db(conn if conn else db_path)

    base_upper = base.strip().upper()
    check_date = target_date or datetime.now().strftime("%Y-%m-%d")
    rates = get_rates_for_date(check_date, base_currency=base_upper, conn=conn, db_path=db_path)

    has_data = len(rates) > 0
    fetched_at = next(iter(rates.values()))["fetched_at"] if has_data else None

    return {
        "base": base_upper,
        "date": check_date,
        "has_data": has_data,
        "count": len(rates),
        "fetched_at": fetched_at,
        "rates": rates,
    }
