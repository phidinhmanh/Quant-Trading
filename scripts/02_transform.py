"""Transform pipeline runner (Silver layer).

Reads Bronze Parquet → applies cleaning + indicators + volume alpha
+ price action → writes Silver Parquet.

If Bronze data is missing for a symbol, generates realistic mock data
so the transform layer can be developed independently from Ticket 2.

Usage:
    uv run python scripts/02_transform.py
    uv run python scripts/02_transform.py --symbols VNM FPT VCB
"""

import argparse
import logging
import sys
from datetime import date, timedelta
from pathlib import Path

import polars as pl

# Ensure project src is importable when running as a script
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from vquant.config import VN30_SYMBOLS, settings
from vquant.loaders.parquet_writer import read_bronze_parquet
from vquant.transformers import (
    add_indicators,
    add_price_action,
    add_volume_alpha,
    clean_ohlcv,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("02_transform")


# ─── Mock Data ───────────────────────────────────────────────────────────────


def _generate_mock_ohlcv(symbol: str, days: int = 252 * 2) -> pl.DataFrame:
    """Generate 2 years of realistic mock OHLCV for a symbol.

    Used when Bronze Parquet is not available (Ticket 2 not yet run).
    Prices follow a random walk with Vietnamese market characteristics.
    """
    import random

    random.seed(hash(symbol) % 2**32)

    base_price = random.uniform(15_000, 90_000)  # VND range
    base_volume = random.randint(500_000, 5_000_000)

    today = date.today()
    start = today - timedelta(days=days)

    rows = []
    price = base_price

    for i in range(days):
        d = start + timedelta(days=i)
        if d.weekday() >= 5:  # Skip weekends
            continue

        change = random.gauss(0.0005, 0.015)  # ~0.05% daily drift, 1.5% vol
        price = max(price * (1 + change), 1_000)

        spread = price * random.uniform(0.005, 0.02)
        open_ = price * random.uniform(0.995, 1.005)
        high = max(open_, price) + random.uniform(0, spread)
        low = min(open_, price) - random.uniform(0, spread)
        volume = int(base_volume * random.lognormvariate(0, 0.5))

        rows.append(
            {
                "date": d,
                "open": round(open_, 2),
                "high": round(high, 2),
                "low": round(low, 2),
                "close": round(price, 2),
                "volume": volume,
                "symbol": symbol,
            }
        )

    df = pl.DataFrame(rows).with_columns(pl.col("date").cast(pl.Date))
    logger.info(f"[{symbol}] Generated {len(df)} rows of mock OHLCV data.")
    return df


# ─── Silver Writer ────────────────────────────────────────────────────────────


def write_silver_parquet(df: pl.DataFrame, symbol: str) -> Path:
    """Write transformed DataFrame to Silver layer."""
    if df.is_empty():
        logger.warning(f"[{symbol}] Empty silver DataFrame, skipping write.")
        return Path()

    symbol_dir = settings.silver_path / symbol
    symbol_dir.mkdir(parents=True, exist_ok=True)
    file_path = symbol_dir / "data.parquet"

    df.write_parquet(file_path, compression="zstd")
    logger.info(f"[{symbol}] Silver data written → {file_path} ({len(df)} rows)")
    return file_path


# ─── Per-Symbol Transform ─────────────────────────────────────────────────────


def transform_symbol(symbol: str) -> bool:
    """Run the full transform pipeline for a single symbol.

    Returns:
        True on success, False on failure.
    """
    logger.info(f"[{symbol}] Starting transform …")

    # 1. Load Bronze data (or generate mock if missing)
    raw_df = read_bronze_parquet(symbol, data_type="ohlcv")

    if raw_df.is_empty():
        logger.warning(
            f"[{symbol}] No Bronze data found. "
            "Using mock data (run scripts/01_extract.py to populate Bronze)."
        )
        raw_df = _generate_mock_ohlcv(symbol)

    # 2. Normalize column names (Bronze uses 'time'/'ticker' from vnstock)
    rename_map = {}
    if "time" in raw_df.columns and "date" not in raw_df.columns:
        rename_map["time"] = "date"
    if "ticker" in raw_df.columns and "symbol" not in raw_df.columns:
        rename_map["ticker"] = "symbol"
    if rename_map:
        raw_df = raw_df.rename(rename_map)

    if "symbol" not in raw_df.columns:
        raw_df = raw_df.with_columns(pl.lit(symbol).alias("symbol"))

    try:
        # 3. Clean: remove zero prices + dividend adjustment
        df = clean_ohlcv(raw_df, symbol=symbol)

        # 4. Indicators: RSI, MACD, Bollinger
        df = add_indicators(df)

        # 5. Volume Alpha: spike detection + shark signal
        df = add_volume_alpha(df)

        # 6. Price Action: Marubozu / Doji patterns
        df = add_price_action(df)

        # 7. Write Silver
        write_silver_parquet(df, symbol)
        return True

    except Exception as exc:
        logger.error(f"[{symbol}] Transform failed: {exc}", exc_info=True)
        return False


# ─── Main ─────────────────────────────────────────────────────────────────────


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Transform Bronze OHLCV → Silver with indicators."
    )
    parser.add_argument(
        "--symbols",
        nargs="+",
        default=VN30_SYMBOLS,
        help="Symbols to transform (default: all VN30).",
    )
    args = parser.parse_args()

    symbols: list[str] = args.symbols
    logger.info(f"Starting transform for {len(symbols)} symbols …")

    results = {"success": [], "failed": []}

    for symbol in symbols:
        ok = transform_symbol(symbol)
        if ok:
            results["success"].append(symbol)
        else:
            results["failed"].append(symbol)

    total = len(symbols)
    ok_count = len(results["success"])
    fail_count = len(results["failed"])

    logger.info(
        f"\n{'='*50}\n"
        f"Transform complete: {ok_count}/{total} succeeded.\n"
        + (f"Failed: {results['failed']}\n" if results["failed"] else "")
        + "=" * 50
    )

    if fail_count > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
