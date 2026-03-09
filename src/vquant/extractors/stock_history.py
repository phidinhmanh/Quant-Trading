"""OHLCV data extractor using vnstock.

Extracts historical price and volume data for VN30 stocks,
converting the output to Polars DataFrame for fast processing.
"""

import time
import logging
from datetime import datetime, date
from dateutil.relativedelta import relativedelta

import pandas as pd
import polars as pl
from vnstock import Vnstock

from vquant.config import settings

logger = logging.getLogger(__name__)


def get_default_date_range() -> tuple[str, str]:
    """Get the default start and end dates based on settings.history_years."""
    end_date = date.today()
    start_date = end_date - relativedelta(years=settings.history_years)
    return start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d")


def extract_ohlcv(
    symbol: str, start_date: str | None = None, end_date: str | None = None
) -> pl.DataFrame:
    """
    Extract OHLCV data for a single symbol.

    Args:
        symbol: Stock symbol (e.g., 'VNM')
        start_date: Start date (YYYY-MM-DD). Defaults to settings.history_years ago.
        end_date: End date (YYYY-MM-DD). Defaults to today.

    Returns:
        Polars DataFrame containing [time, open, high, low, close, volume, ticker]
    """
    if start_date is None or end_date is None:
        default_start, default_end = get_default_date_range()
        start_date = start_date or default_start
        end_date = end_date or default_end

    logger.info(f"Extracting OHLCV for {symbol} from {start_date} to {end_date}")

    try:
        # Respect API limits
        time.sleep(settings.api_delay_seconds)

        # vnstock 3.x API
        stock = Vnstock().stock(symbol=symbol, source="VCI")
        df_pd = stock.quote.history(start=start_date, end=end_date)

        if df_pd.empty:
            logger.warning(f"No data returned for {symbol}")
            return pl.DataFrame()

        # Standardize column names
        df_pd.columns = [col.lower() for col in df_pd.columns]

        # Ensure 'ticker' column exists for clarity
        if "ticker" not in df_pd.columns:
            df_pd["ticker"] = symbol

        # Ensure 'time' column is present and properly typed
        if "time" in df_pd.columns:
            df_pd["time"] = pd.to_datetime(df_pd["time"]).dt.date

        # Convert to Polars
        df_pl = pl.from_pandas(df_pd)

        # Ensure specific columns are float for calculations
        price_cols = ["open", "high", "low", "close"]
        if all(col in df_pl.columns for col in price_cols):
            df_pl = df_pl.with_columns(
                [pl.col(col).cast(pl.Float64) for col in price_cols]
            )

        if "volume" in df_pl.columns:
            df_pl = df_pl.with_columns(pl.col("volume").cast(pl.Int64))

        return df_pl
    except Exception as e:
        logger.error(f"Failed to extract OHLCV for {symbol}: {e}")
        return pl.DataFrame()
