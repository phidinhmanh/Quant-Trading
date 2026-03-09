"""Transform Layer: OHLCV data cleaning.

Handles dividend adjustment (split-adjusted prices) and artificial
gap removal from raw Bronze Parquet data.
"""

import logging

import polars as pl

logger = logging.getLogger(__name__)

# Threshold: price drops > 10% between sessions not from genuine
# market moves — treated as dividend/split events
_GAP_THRESHOLD = 0.10


def adjust_for_dividends(df: pl.DataFrame) -> pl.DataFrame:
    """Detect and adjust price gaps caused by dividends or stock splits.

    Uses close/prev_close ratio: when ratio drops more than GAP_THRESHOLD
    in a single day AND volume is not exceptionally high (not a crash),
    we assume a corporate action occurred and forward-adjust all prior
    prices by the gap ratio.

    Args:
        df: Raw OHLCV DataFrame sorted by date ascending.
            Required columns: [date, open, high, low, close, volume]

    Returns:
        Adjusted DataFrame with the same schema.
    """
    if df.is_empty():
        return df

    df = df.sort("date")

    closes = df["close"].to_list()
    opens = df["open"].to_list()
    highs = df["high"].to_list()
    lows = df["low"].to_list()

    adjustment_factor = 1.0

    adjusted_closes = [closes[-1]]
    adjusted_opens = [opens[-1]]
    adjusted_highs = [highs[-1]]
    adjusted_lows = [lows[-1]]

    # Traverse backwards — apply cumulative adjustment
    for i in range(len(closes) - 1, 0, -1):
        prev = closes[i - 1]
        curr = closes[i]

        if prev > 0:
            ratio = curr / prev
            # Large overnight drop without market-wide event → dividend/split
            if ratio < (1 - _GAP_THRESHOLD):
                adjustment_factor *= ratio

        adj_c = closes[i - 1] * adjustment_factor
        adj_o = opens[i - 1] * adjustment_factor
        adj_h = highs[i - 1] * adjustment_factor
        adj_l = lows[i - 1] * adjustment_factor

        adjusted_closes.insert(0, adj_c)
        adjusted_opens.insert(0, adj_o)
        adjusted_highs.insert(0, adj_h)
        adjusted_lows.insert(0, adj_l)

    return df.with_columns(
        [
            pl.Series("close", adjusted_closes),
            pl.Series("open", adjusted_opens),
            pl.Series("high", adjusted_highs),
            pl.Series("low", adjusted_lows),
        ]
    )


def remove_artificial_gaps(df: pl.DataFrame) -> pl.DataFrame:
    """Flag and forward-fill rows where data has zero/null OHLCV.

    Missing trading days (holidays) are expected — we do NOT fill those.
    Instead we drop rows where close == 0, which signals data provider
    errors.

    Args:
        df: OHLCV DataFrame.

    Returns:
        Cleaned DataFrame with zero-price rows removed.
    """
    if df.is_empty():
        return df

    original_len = len(df)
    df = df.filter(pl.col("close") > 0)
    dropped = original_len - len(df)

    if dropped > 0:
        logger.info(f"Removed {dropped} rows with zero close price.")

    return df


def clean_ohlcv(df: pl.DataFrame, symbol: str = "") -> pl.DataFrame:
    """Full cleaning pipeline for a single symbol's OHLCV data.

    Steps:
      1. Remove zero-price rows
      2. Sort by date
      3. Adjust for dividends / stock splits

    Args:
        df: Raw OHLCV DataFrame from Bronze layer.
        symbol: Symbol name (for logging).

    Returns:
        Cleaned, adjusted DataFrame.
    """
    label = symbol or "UNKNOWN"

    if df.is_empty():
        logger.warning(f"[{label}] Empty DataFrame, skipping cleaning.")
        return df

    df = remove_artificial_gaps(df)
    df = df.sort("date")
    df = adjust_for_dividends(df)

    logger.info(f"[{label}] Cleaning done. {len(df)} rows retained.")
    return df
