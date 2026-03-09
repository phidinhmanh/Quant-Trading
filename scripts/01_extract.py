"""Extraction runner script.

Executes the full extraction process for all VN30 symbols,
fetching OHLCV and fundamental data, and saving them to the Bronze layer.
"""

import sys
import logging
from pathlib import Path

# Add src to Python path when running as script
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from vquant.config import settings, VN30_SYMBOLS
from vquant.extractors.stock_history import extract_ohlcv
from vquant.extractors.fundamentals import extract_fundamentals
from vquant.loaders.parquet_writer import write_bronze_parquet

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("extract_runner")


def main():
    """Run full extraction pipeline."""
    logger.info(f"Starting extraction for {len(VN30_SYMBOLS)} VN30 symbols")

    success_count = 0

    for i, symbol in enumerate(VN30_SYMBOLS, 1):
        logger.info(f"[{i}/{len(VN30_SYMBOLS)}] Processing {symbol}...")

        # 1. Extract OHLCV
        logger.info(f"  - Extracting OHLCV data")
        df_ohlcv = extract_ohlcv(symbol)

        if not df_ohlcv.is_empty():
            write_bronze_parquet(df_ohlcv, symbol, data_type="ohlcv")

        # 2. Extract Fundamentals
        logger.info(f"  - Extracting Fundamentals data")
        df_funds = extract_fundamentals(symbol)

        if not df_funds.is_empty():
            write_bronze_parquet(df_funds, symbol, data_type="fundamentals")

        if not df_ohlcv.is_empty():
            success_count += 1

    logger.info(
        f"Extraction completed. {success_count}/{len(VN30_SYMBOLS)} symbols successful."
    )

    if success_count < len(VN30_SYMBOLS) * 0.8:
        logger.warning(
            "Many extractions failed. Check vnstock API status or rate limits."
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
