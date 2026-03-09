"""Gold Layer: Signal Generation.

Reads Silver Parquet data (OHLCV + Indicators) -> computes trading
signals (BUY/SELL/HOLD) -> writes to Gold Layer (PostgreSQL).

Usage:
    uv run python scripts/04_signal.py
    uv run python scripts/04_signal.py --symbols VNM FPT VCB
"""

import argparse
import logging
import sys
from pathlib import Path

import polars as pl

# Ensure project src is importable when running as a script
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from vquant.config import VN30_SYMBOLS, settings
from vquant.loaders.postgres_writer import upsert_to_postgres
from vquant.signals.strategy_v1 import generate_signals

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("04_signal")


def process_symbol(symbol: str) -> bool:
    """Read Silver data, generate signals, and write to Gold (PostgreSQL)."""
    silver_file = settings.silver_path / symbol / "data.parquet"

    if not silver_file.exists():
        logger.warning(f"[{symbol}] No Silver data found at {silver_file}.")
        return False

    try:
        # 1. Load Silver data
        df = pl.read_parquet(silver_file)
        if df.is_empty():
            logger.warning(f"[{symbol}] Empty Silver data.")
            return False

        # 2. Generate Signals
        signal_df = generate_signals(df)

        # 3. Filter to only Keep rows with actual BUY/SELL signals
        # (Optional: If we want to store HOLDs, remove this filter.
        # But for DB size, usually we only store actionable signals).
        actionable_df = signal_df.filter(pl.col("signal").is_in(["BUY", "SELL"]))

        if actionable_df.is_empty():
            logger.info(f"[{symbol}] No actionable BUY/SELL signals generated.")
            return True

        # Keep only the columns defined in TradeSignalSchema
        actionable_df = actionable_df.select(
            ["symbol", "date", "signal", "signal_strength", "reason"]
        )

        # 4. Write to PostgreSQL (Gold layer)
        upsert_to_postgres(
            df=actionable_df,
            table_name="trade_signals",
            connection_uri=settings.database_url,
        )
        logger.info(f"[{symbol}] Upserted {len(actionable_df)} signals to PostgreSQL.")
        return True

    except Exception as exc:
        logger.error(f"[{symbol}] Signal generation failed: {exc}", exc_info=True)
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate and load Gold signals.")
    parser.add_argument(
        "--symbols",
        nargs="+",
        default=VN30_SYMBOLS,
        help="Symbols to process (default: all VN30).",
    )
    args = parser.parse_args()

    symbols: list[str] = args.symbols
    logger.info(f"Starting signal generation for {len(symbols)} symbols …")

    results = {"success": [], "failed": []}

    for symbol in symbols:
        ok = process_symbol(symbol)
        if ok:
            results["success"].append(symbol)
        else:
            results["failed"].append(symbol)

    total = len(symbols)
    ok_count = len(results["success"])
    fail_count = len(results["failed"])

    logger.info(
        f"\n{'='*50}\n"
        f"Signal generation complete: {ok_count}/{total} succeeded.\n"
        + (f"Failed: {results['failed']}\n" if results["failed"] else "")
        + "=" * 50
    )

    if fail_count > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
