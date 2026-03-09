"""Load runner script.

Executes the database loading process for the Silver layer data into PostgreSQL.
Mocks the Transform layer data (Ticket 3) if genuine Silver parquet files are absent.
"""

import sys
import logging
from pathlib import Path

# Add src to Python path when running as script
sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

import polars as pl
from vquant.config import settings, VN30_SYMBOLS
from vquant.loaders.postgres_writer import init_db, upsert_to_postgres


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("load_runner")


def mock_transform_data(symbol: str) -> pl.DataFrame:
    """
    Mock data generator since Transform Layer (Ticket 3) is WIP by another dev.
    Reads from Bronze layer (OHLCV) and adds mock indicators.
    """
    bronze_file = settings.bronze_path / symbol / "ohlcv.parquet"
    if not bronze_file.exists():
        logger.warning(
            f"Bronze file not found for {symbol} at {bronze_file}, generating synthetic mock data."
        )
        # Generate fully synthetic mock data
        from datetime import date, timedelta
        import random

        base_date = date.today() - timedelta(days=10)
        dummy_data = []
        for d in range(10):
            current_date = base_date + timedelta(days=d)
            close_price = random.uniform(10000, 100000)
            dummy_data.append(
                {
                    "symbol": symbol,
                    "date": current_date,
                    "rsi_14": random.uniform(20, 80),
                    "macd": random.uniform(-2, 2),
                    "macd_signal": random.uniform(-2, 2),
                    "bb_upper": close_price * 1.05,
                    "bb_middle": close_price,
                    "bb_lower": close_price * 0.95,
                    "vol_ratio_20": random.uniform(0.5, 3.0),
                    "is_volume_spike": random.choice([True, False]),
                    "is_marubozu": random.choice([True, False]),
                    "is_doji": random.choice([True, False]),
                }
            )
        return pl.DataFrame(dummy_data, schema_overrides={"date": pl.Date})

    df = pl.read_parquet(bronze_file)
    if df.is_empty():
        return df

    # Make column names consistent (e.g. vnstock might yield 'ticker' and 'time')
    if "ticker" in df.columns:
        df = df.rename({"ticker": "symbol"})
    if "time" in df.columns:
        df = df.rename({"time": "date"})

    # Ensure date is string or date object type
    df = df.with_columns(pl.col("date").cast(pl.Date))

    # Mocking Indicator Columns
    df_mocked = df.with_columns(
        [
            (pl.col("close") * 0.001).alias("rsi_14"),
            (pl.col("close") * 0.05).alias("macd"),
            (pl.col("close") * 0.04).alias("macd_signal"),
            (pl.col("high") * 1.05).alias("bb_upper"),
            (pl.col("close")).alias("bb_middle"),
            (pl.col("low") * 0.95).alias("bb_lower"),
            (pl.col("volume") / 10000).alias("vol_ratio_20"),
            (pl.col("volume") > 2000000).alias("is_volume_spike"),
            (pl.col("close") > pl.col("open")).alias("is_marubozu"),
            ((pl.col("high") - pl.col("low")) < 500).alias("is_doji"),
        ]
    )

    schema_cols = [
        "symbol",
        "date",
        "rsi_14",
        "macd",
        "macd_signal",
        "bb_upper",
        "bb_middle",
        "bb_lower",
        "vol_ratio_20",
        "is_volume_spike",
        "is_marubozu",
        "is_doji",
    ]

    available_cols = [c for c in schema_cols if c in df_mocked.columns]
    return df_mocked.select(available_cols)


def main():
    """Run full load pipeline."""
    logger.info("Initializing database schema...")
    try:
        init_db(settings.database_url)
    except Exception as e:
        logger.error(f"Failed to initialize database. Is Postgres running?: {e}")
        sys.exit(1)

    logger.info(f"Starting database load for {len(VN30_SYMBOLS)} VN30 symbols")
    success_count = 0

    for i, symbol in enumerate(VN30_SYMBOLS, 1):
        logger.info(f"[{i}/{len(VN30_SYMBOLS)}] Loading {symbol} into PostgreSQL...")

        # 1. Fetch Silver DataFrame (mocking it for now)
        df_silver = mock_transform_data(symbol)

        if df_silver.is_empty():
            logger.warning(f"  - No data found for {symbol}. Skipping.")
            continue

        try:
            # 2. Upsert into database
            upsert_to_postgres(
                df=df_silver,
                table_name="stock_indicators",
                connection_uri=settings.database_url,
            )
            success_count += 1
        except Exception as e:
            logger.error(f"  - Failed to load {symbol}: {e}")

    logger.info(
        f"Load completed. {success_count}/{len(VN30_SYMBOLS)} symbols successfully loaded."
    )


if __name__ == "__main__":
    main()
