"""Parquet writer for the Bronze layer.

Handles saving and loading Polars DataFrames as Parquet files
partitioned by symbol for efficient querying.
"""

import logging
from pathlib import Path

import polars as pl
from vquant.config import settings

logger = logging.getLogger(__name__)


def write_bronze_parquet(
    df: pl.DataFrame, symbol: str, data_type: str = "ohlcv"
) -> Path:
    """
    Write DataFrame to Bronze layer as Parquet file.

    Args:
        df: Polars DataFrame to save
        symbol: Stock symbol for partitioning
        data_type: Type of data (e.g., 'ohlcv', 'fundamentals')

    Returns:
        Path to the saved Parquet file
    """
    if df.is_empty():
        logger.warning(
            f"Empty DataFrame for {symbol} ({data_type}), not writing to Bronze."
        )
        return Path()

    # Create symbol-specific partition
    symbol_dir = settings.bronze_path / data_type / symbol
    symbol_dir.mkdir(parents=True, exist_ok=True)

    # Save as a single dataset per symbol
    file_path = symbol_dir / "data.parquet"

    try:
        df.write_parquet(file_path, compression="zstd")
        logger.info(f"Successfully wrote {len(df)} rows to {file_path}")
        return file_path
    except Exception as e:
        logger.error(f"Failed to write parquet for {symbol}: {e}")
        return Path()


def read_bronze_parquet(symbol: str, data_type: str = "ohlcv") -> pl.DataFrame:
    """
    Read latest DataFrame from Bronze layer for a symbol.

    Args:
        symbol: Stock symbol
        data_type: Type of data

    Returns:
        Polars DataFrame
    """
    file_path = settings.bronze_path / data_type / symbol / "data.parquet"

    if not file_path.exists():
        logger.warning(f"No Bronze data found for {symbol} at {file_path}")
        return pl.DataFrame()

    try:
        return pl.read_parquet(file_path)
    except Exception as e:
        logger.error(f"Failed to read parquet for {symbol}: {e}")
        return pl.DataFrame()
