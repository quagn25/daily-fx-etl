"""
Command Line Interface (CLI) for Daily FX ETL.
Provides subcommands: fetch, status, report.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import List, Optional

# Allow running as a direct script: python fx_etl/cli.py
if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fx_etl.service import (
    run_fetch_pipeline,
    compare_rates,
    get_status,
    DEFAULT_TARGET_CURRENCIES,
)

LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_FILE = LOG_DIR / "fx_etl.log"


def configure_logging(verbose: bool = False) -> None:
    """
    Configure logging to write to both stdout and logs/fx_etl.log.
    """
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    level = logging.DEBUG if verbose else logging.INFO

    formatter = logging.Formatter(
        fmt="[%(asctime)s] [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Avoid duplicate handlers on re-entry
    if not root_logger.handlers:
        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        root_logger.addHandler(console_handler)

        # File handler
        file_handler = logging.FileHandler(str(LOG_FILE), encoding="utf-8")
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)


def format_rate(rate: Optional[float]) -> str:
    """
    Format exchange rate appropriately based on magnitude.
    """
    if rate is None:
        return "N/A"
    if rate >= 100:
        return f"{rate:,.2f}"
    elif rate >= 1:
        return f"{rate:,.4f}"
    else:
        return f"{rate:,.4f}"


def format_delta(delta: Optional[float], rate: Optional[float]) -> str:
    """
    Format delta with explicit plus or minus sign.
    """
    if delta is None:
        return "N/A"
    if rate is not None and rate >= 100:
        if round(delta, 2) == 0.0:
            return "0.00"
        sign = "+" if delta > 0 else ""
        return f"{sign}{delta:,.2f}"
    else:
        if round(delta, 4) == 0.0:
            return "0.0000"
        sign = "+" if delta > 0 else ""
        return f"{sign}{delta:,.4f}"


def format_trend(trend: str, pct_change: Optional[float]) -> str:
    """
    Format percentage change with arrow icon.
    """
    if pct_change is None:
        return "N/A"
    if trend == "flat" or round(pct_change, 2) == 0.0:
        return "=  0.00%"
    sign = "+" if pct_change > 0 else ""
    if trend == "up":
        return f"▲ {sign}{pct_change:.2f}%"
    else:
        return f"▼ {sign}{pct_change:.2f}%"


def cmd_fetch(args: argparse.Namespace) -> int:
    """
    Handler for 'fetch' command.
    """
    targets = (
        [t.strip() for t in args.targets.split(",") if t.strip()]
        if args.targets
        else None
    )
    print(f"\n[ETL] Đang bắt đầu lấy tỷ giá ngoại tệ cho base '{args.base}'...")
    try:
        summary = run_fetch_pipeline(
            base=args.base,
            targets=targets,
            today_date=args.date,
        )
        print(f"\n[THÀNH CÔNG] Đã lưu {summary['count']} tỷ giá vào SQLite.")
        print(f"  - Ngày: {summary['date']}")
        print(f"  - Cập nhật lúc: {summary['fetched_at']}")
        for curr, val in summary["rates"].items():
            print(f"    * 1 {args.base} = {format_rate(val)} {curr}")
        return 0
    except Exception as exc:
        logging.error("Fetch pipeline failed: %s", exc, exc_info=args.verbose)
        print(f"\n[LỖI] Không thể lấy tỷ giá: {exc}")
        return 1


def cmd_status(args: argparse.Namespace) -> int:
    """
    Handler for 'status' command.
    """
    status = get_status(base=args.base, target_date=args.date)
    print("\n" + "=" * 65)
    print(f" KIỂM TRA TRẠNG THÁI DỮ LIỆU TỶ GIÁ (Base: {status['base']})")
    print("=" * 65)
    print(f"  - Ngày kiểm tra   : {status['date']}")
    if status["has_data"]:
        print(f"  - Đã có dữ liệu   : CÓ ({status['count']} ngoại tệ)")
        print(f"  - Thời điểm lấy   : {status['fetched_at']}")
        print("  - Chi tiết tỷ giá :")
        for curr, info in status["rates"].items():
            print(f"      {curr:<6} = {format_rate(info['rate'])}")
    else:
        print("  - Đã có dữ liệu   : CHƯA CÓ")
        print("  - Gợi ý           : Chạy lệnh 'python -m fx_etl.cli fetch' để lấy dữ liệu.")
    print("=" * 65 + "\n")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    """
    Handler for 'report' command.
    """
    targets = (
        [t.strip() for t in args.targets.split(",") if t.strip()]
        if args.targets
        else None
    )
    try:
        rep = compare_rates(
            base=args.base,
            targets=targets,
            days_ago=args.days,
            today_date=args.date,
        )
    except ValueError as exc:
        print(f"\n[THÔNG BÁO] {exc}\n")
        return 1

    print("\n" + "=" * 88)
    print(f" BÁO CÁO BIẾN ĐỘNG TỶ GIÁ NGOẠI TỆ (Base: {rep['base']})")
    past_note = (
        f"{rep['past_date']} (đúng {rep['days_requested']} ngày trước)"
        if rep["is_exact_days"]
        else f"{rep['past_date']} (ngày gần nhất có dữ liệu trước {rep['expected_past_date']})"
        if rep["past_date"]
        else "Không có dữ liệu quá khứ"
    )
    print(f" Hôm nay: {rep['today_date']}  |  Quá khứ: {past_note}")
    print("=" * 88)
    print(f"{'Mã NT':<8} {'Hôm nay':<18} {'Quá khứ':<18} {'Chênh lệch':<18} {'Biến động (%)':<15}")
    print("-" * 88)

    for item in rep["comparisons"]:
        curr = item["target"]
        today_s = format_rate(item["today_rate"])
        past_s = format_rate(item["past_rate"])
        delta_s = format_delta(item["delta"], item["today_rate"])
        trend_s = format_trend(item["trend"], item["pct_change"])
        print(f"{curr:<8} {today_s:<18} {past_s:<18} {delta_s:<18} {trend_s:<15}")

    print("=" * 88 + "\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """
    Build CLI argument parser.
    """
    parser = argparse.ArgumentParser(
        prog="daily-fx",
        description="Daily FX ETL Pipeline & Comparison Reporter",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true", help="Enable verbose debug logging"
    )

    subparsers = parser.add_subparsers(dest="command", help="Subcommand to execute")

    # Command: fetch
    p_fetch = subparsers.add_parser("fetch", help="Fetch and save FX rates to SQLite")
    p_fetch.add_argument("--base", default="USD", help="Base currency code (default: USD)")
    p_fetch.add_argument(
        "--targets",
        default="",
        help=f"Comma-separated list of target currencies (default: {','.join(DEFAULT_TARGET_CURRENCIES)})",
    )
    p_fetch.add_argument("--date", default=None, help="Override date (YYYY-MM-DD)")

    # Command: status
    p_status = subparsers.add_parser("status", help="Check if FX data exists for today")
    p_status.add_argument("--base", default="USD", help="Base currency code (default: USD)")
    p_status.add_argument("--date", default=None, help="Check specific date (YYYY-MM-DD)")

    # Command: report
    p_report = subparsers.add_parser("report", help="Compare FX rates between today and past")
    p_report.add_argument("--base", default="USD", help="Base currency code (default: USD)")
    p_report.add_argument(
        "--targets",
        default="",
        help="Comma-separated list of target currencies to include in report",
    )
    p_report.add_argument(
        "--days", type=int, default=7, help="Number of days ago to compare (default: 7)"
    )
    p_report.add_argument("--date", default=None, help="Override today's date (YYYY-MM-DD)")

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """
    CLI main entrypoint.
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    configure_logging(verbose=args.verbose)

    if not args.command:
        parser.print_help()
        return 0

    if args.command == "fetch":
        return cmd_fetch(args)
    elif args.command == "status":
        return cmd_status(args)
    elif args.command == "report":
        return cmd_report(args)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())
