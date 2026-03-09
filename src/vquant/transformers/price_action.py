"""Transform Layer: Candlestick pattern recognition.

Detects common price action patterns: Marubozu (strong momentum)
and Doji (indecision/reversal) from cleaned OHLCV data.
"""

import logging

import polars as pl

logger = logging.getLogger(__name__)

# Marubozu: body >= 95% of full candle range (little/no wick)
_MARUBOZU_BODY_RATIO = 0.95

# Doji: body <= 5% of full candle range (open ≈ close)
_DOJI_BODY_RATIO = 0.05


def add_price_action(df: pl.DataFrame) -> pl.DataFrame:
    """Add candlestick pattern columns to an OHLCV DataFrame.

    Columns added:
        - is_marubozu: bool — body >= 95% of high-low range
        - is_doji: bool — body <= 5% of high-low range
        - candle_pattern: string — 'bullish_marubozu', 'bearish_marubozu',
                          'doji', or 'normal'

    Args:
        df: Cleaned OHLCV DataFrame with [open, high, low, close].

    Returns:
        DataFrame extended with candlestick pattern columns.
    """
    if df.is_empty():
        return df

    df = df.sort("date")

    # Full candle range; use small epsilon to avoid division by zero
    candle_range = (pl.col("high") - pl.col("low")).alias("_range")
    body = (pl.col("close") - pl.col("open")).abs().alias("_body")

    df = df.with_columns([candle_range, body])

    # Avoid division by zero for flat candles
    df = df.with_columns(
        [
            pl.when(pl.col("_range") == 0)
            .then(pl.lit(0.0))
            .otherwise(pl.col("_body") / pl.col("_range"))
            .alias("_body_ratio"),
        ]
    )

    df = df.with_columns(
        [
            (pl.col("_body_ratio") >= _MARUBOZU_BODY_RATIO).alias("is_marubozu"),
            (pl.col("_body_ratio") <= _DOJI_BODY_RATIO).alias("is_doji"),
        ]
    )

    # Classify into candle_pattern string
    df = df.with_columns(
        [
            pl.when(pl.col("is_doji"))
            .then(pl.lit("doji"))
            .when(pl.col("is_marubozu") & (pl.col("close") > pl.col("open")))
            .then(pl.lit("bullish_marubozu"))
            .when(pl.col("is_marubozu") & (pl.col("close") <= pl.col("open")))
            .then(pl.lit("bearish_marubozu"))
            .otherwise(pl.lit("normal"))
            .alias("candle_pattern"),
        ]
    ).drop(["_range", "_body", "_body_ratio"])

    patterns = df.group_by("candle_pattern").len().sort("candle_pattern")
    logger.info(f"Candle patterns:\n{patterns}")

    return df
