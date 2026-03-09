"""Fundamentals data extractor using vnstock.

Extracts key financial ratios (ROE, P/E, P/B, etc.) for VN30 stocks,
converting the multi-index Pandas output to a flat Polars DataFrame.
"""

import time
import logging

import pandas as pd
import polars as pl
from vnstock import Vnstock

from vquant.config import settings

logger = logging.getLogger(__name__)


def extract_fundamentals(symbol: str) -> pl.DataFrame:
    """
    Extract fundamental financial ratios for a single symbol.

    Args:
        symbol: Stock symbol (e.g., 'VNM')

    Returns:
        Polars DataFrame containing key fundamental metrics
    """
    logger.info(f"Extracting fundamentals for {symbol}")

    try:
        # Respect API limits
        time.sleep(settings.api_delay_seconds)

        # Get yearly financial ratios
        stock = Vnstock().stock(symbol=symbol, source="VCI")
        df_pd = stock.finance.ratio(period="year", limit=5)

        if df_pd.empty:
            logger.warning(f"No fundamental data returned for {symbol}")
            return pl.DataFrame()

        # vnstock returns a DataFrame with MultiIndex columns
        # e.g., ('Chỉ tiêu định giá', 'P/E')
        # We need to flatten this for easier processing in Polars
        flat_columns = []
        for col in df_pd.columns:
            if isinstance(col, tuple):
                # Use the last part of the tuple (e.g., 'P/E', 'ROE (%)')
                col_name = col[-1]
                # Clean up the name
                col_name = (
                    col_name.lower()
                    .replace(" (%)", "")
                    .replace("/", "")
                    .replace(" ", "_")
                )
                flat_columns.append(col_name)
            else:
                flat_columns.append(str(col).lower().replace(" ", "_"))

        df_pd.columns = flat_columns

        # Reset index if it's the year
        if df_pd.index.name or "year" not in df_pd.columns:
            df_pd = df_pd.reset_index()

        # Some indexes have generic names like 'index', rename to 'year' safely
        if "index" in df_pd.columns:
            df_pd = df_pd.rename(columns={"index": "year"})

        # Add ticker column
        df_pd["ticker"] = symbol

        # Convert to Polars
        df_pl = pl.from_pandas(df_pd)

        # Optional: Select only key metrics if we want to reduce width
        # key_cols = ['ticker', 'year', 'roe', 'pe', 'pb']
        # available_cols = [c for c in key_cols if c in df_pl.columns]
        # if len(available_cols) > 2:
        #     df_pl = df_pl.select(available_cols)

        return df_pl
    except Exception as e:
        logger.error(f"Failed to extract fundamentals for {symbol}: {e}")
        return pl.DataFrame()
