"""
Database management module for SQLite: schema definition, idempotent storage, and querying.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# Default path to database file in project root / data / fx_rates.db
DEFAULT_DB_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_DB_PATH = DEFAULT_DB_DIR / "fx_rates.db"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS fx_rates (
    rate_date TEXT NOT NULL,          -- Date in 'YYYY-MM-DD'
    base_currency TEXT NOT NULL,      -- e.g. 'USD'
    target_currency TEXT NOT NULL,    -- e.g. 'VND', 'EUR'
    rate REAL NOT NULL,               -- 1 base = rate target
    fetched_at TEXT NOT NULL,         -- 'YYYY-MM-DD HH:MM:SS'
    PRIMARY KEY (rate_date, base_currency, target_currency)
);

CREATE INDEX IF NOT EXISTS idx_fx_date_currency 
ON fx_rates (base_currency, target_currency, rate_date);
"""

UPSERT_SQL = """
INSERT INTO fx_rates (rate_date, base_currency, target_currency, rate, fetched_at)
VALUES (?, ?, ?, ?, ?)
ON CONFLICT(rate_date, base_currency, target_currency) 
DO UPDATE SET 
    rate = excluded.rate,
    fetched_at = excluded.fetched_at;
"""


def get_connection(db_path: Optional[Path | str] = None) -> sqlite3.Connection:
    """
    Get a connection to the SQLite database.
    Ensures the parent directory exists if using a file path.
    """
    path = db_path or DEFAULT_DB_PATH
    if isinstance(path, (str, Path)) and str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn_or_path: Optional[sqlite3.Connection | Path | str] = None) -> None:
    """
    Initialize SQLite tables and indexes if they do not exist.
    """
    is_external_conn = isinstance(conn_or_path, sqlite3.Connection)
    conn = conn_or_path if is_external_conn else get_connection(conn_or_path)

    try:
        with conn:
            conn.executescript(SCHEMA_SQL)
        logger.debug("Database initialized successfully.")
    finally:
        if not is_external_conn:
            conn.close()


def save_rates(
    rates: Dict[str, float],
    base_currency: str,
    rate_date: str,
    fetched_at: str,
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[Path | str] = None,
) -> int:
    """
    Idempotently insert or update exchange rates for a given date.
    Returns the count of rates saved/updated.
    """
    is_external_conn = conn is not None
    active_conn = conn or get_connection(db_path)

    records = [
        (
            rate_date,
            base_currency.upper(),
            target.upper(),
            float(rate),
            fetched_at,
        )
        for target, rate in rates.items()
    ]

    try:
        with active_conn:
            active_conn.executemany(UPSERT_SQL, records)
        logger.info(
            "Saved %d rates for base %s on %s (idempotent upsert).",
            len(records),
            base_currency,
            rate_date,
        )
        return len(records)
    finally:
        if not is_external_conn:
            active_conn.close()


def get_rates_for_date(
    rate_date: str,
    base_currency: str = "USD",
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[Path | str] = None,
) -> Dict[str, Dict[str, Any]]:
    """
    Retrieve all rates for a specific date and base currency.
    Returns a dict mapping target_currency -> {'rate': float, 'fetched_at': str}.
    """
    is_external_conn = conn is not None
    active_conn = conn or get_connection(db_path)
    if active_conn.row_factory is None:
        active_conn.row_factory = sqlite3.Row

    query = """
    SELECT target_currency, rate, fetched_at 
    FROM fx_rates
    WHERE rate_date = ? AND base_currency = ?
    """
    try:
        cursor = active_conn.execute(query, (rate_date, base_currency.upper()))
        result = {}
        for row in cursor.fetchall():
            result[row["target_currency"]] = {
                "rate": row["rate"],
                "fetched_at": row["fetched_at"],
            }
        return result
    finally:
        if not is_external_conn:
            active_conn.close()


def has_rates_for_date(
    rate_date: str,
    base_currency: str = "USD",
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[Path | str] = None,
) -> bool:
    """
    Check if at least one rate exists for a given date and base currency.
    """
    is_external_conn = conn is not None
    active_conn = conn or get_connection(db_path)

    query = """
    SELECT 1 FROM fx_rates 
    WHERE rate_date = ? AND base_currency = ? 
    LIMIT 1
    """
    try:
        cursor = active_conn.execute(query, (rate_date, base_currency.upper()))
        return cursor.fetchone() is not None
    finally:
        if not is_external_conn:
            active_conn.close()


def get_closest_prior_date(
    target_date: str,
    base_currency: str = "USD",
    conn: Optional[sqlite3.Connection] = None,
    db_path: Optional[Path | str] = None,
) -> Optional[str]:
    """
    Find the closest date with data on or before target_date.
    Useful when target_date is a weekend or holiday.
    """
    is_external_conn = conn is not None
    active_conn = conn or get_connection(db_path)
    if active_conn.row_factory is None:
        active_conn.row_factory = sqlite3.Row

    query = """
    SELECT rate_date FROM fx_rates 
    WHERE rate_date <= ? AND base_currency = ?
    ORDER BY rate_date DESC 
    LIMIT 1
    """
    try:
        cursor = active_conn.execute(query, (target_date, base_currency.upper()))
        row = cursor.fetchone()
        return row["rate_date"] if row else None
    finally:
        if not is_external_conn:
            active_conn.close()
