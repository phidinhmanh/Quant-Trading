"""Transform Layer: Volume spike and shark signal detection.

Detects unusual volume surges (volume alpha) that often precede
significant price movements in Vietnamese equity markets.
"""

import logging

import polars as pl

logger = logging.getLogger(__name__)

_SPIKE_RATIO_THRESHOLD = 2.0  # vol > 2x rolling avg → spike
_SHARK_PRICE_CHANGE = 0.005  # price must move ≥ 0.5% on spike day


def add_volume_alpha(df: pl.DataFrame, window: int = 20) -> pl.DataFrame:
    """Add volume alpha and shark signal columns to an OHLCV DataFrame.

    Columns added:
        - vol_ratio_20: current volume / rolling(20) mean volume
        - is_volume_spike: bool, True when vol_ratio_20 > 2.0
        - shark_signal: bool, True when spike + large-body candle
            (|close - open| / open >= 0.5%)

    Args:
        df: Cleaned OHLCV DataFrame with [date, open, close, volume].
        window: Rolling window for average volume (default 20).

    Returns:
        DataFrame extended with volume alpha columns.
    """
    if df.is_empty():
        return df

    df = df.sort("date")

    rolling_vol_mean = pl.col("volume").rolling_mean(window_size=window)

    df = df.with_columns(
        [
            (pl.col("volume") / rolling_vol_mean.fill_null(1)).alias("vol_ratio_20"),
        ]
    )

    df = df.with_columns(
        [
            (pl.col("vol_ratio_20") > _SPIKE_RATIO_THRESHOLD).alias("is_volume_spike"),
            # Price body percentage change
            ((pl.col("close") - pl.col("open")).abs() / pl.col("open")).alias(
                "_price_body_pct"
            ),
        ]
    )

    df = df.with_columns(
        [
            (
                pl.col("is_volume_spike")
                & (pl.col("_price_body_pct") >= _SHARK_PRICE_CHANGE)
            ).alias("shark_signal"),
        ]
    ).drop("_price_body_pct")

    spike_count = df["is_volume_spike"].sum()
    shark_count = df["shark_signal"].sum()
    logger.info(
        f"Volume alpha: {spike_count} spikes, {shark_count} shark signals "
        f"in {len(df)} rows."
    )

    return df
