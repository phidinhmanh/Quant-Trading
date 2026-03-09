"""Transform Layer: Technical indicators calculation.

Computes RSI, MACD, and Bollinger Bands using Polars expressions
for vectorised performance on cleaned OHLCV data.
"""

import logging

import polars as pl

logger = logging.getLogger(__name__)


# ─── RSI ─────────────────────────────────────────────────────────────────────


def compute_rsi(close: pl.Series, period: int = 14) -> pl.Series:
    """Compute Relative Strength Index (Wilder's smoothing).

    Args:
        close: Close price series, sorted by date ascending.
        period: RSI lookback window (default 14).

    Returns:
        RSI series with values in [0, 100]. First `period` rows are null.
    """
    delta = close.diff()
    gain = delta.clip(lower_bound=0)
    loss = (-delta).clip(lower_bound=0)

    avg_gain = gain.ewm_mean(alpha=1 / period, adjust=False)
    avg_loss = loss.ewm_mean(alpha=1 / period, adjust=False)

    rs = avg_gain / avg_loss.replace(0, 1e-10)
    rsi = 100 - (100 / (1 + rs))
    return rsi.alias("rsi_14")


# ─── MACD ────────────────────────────────────────────────────────────────────


def compute_macd(
    close: pl.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> tuple[pl.Series, pl.Series, pl.Series]:
    """Compute MACD, Signal, and Histogram.

    Args:
        close: Close price series.
        fast: Fast EMA period (default 12).
        slow: Slow EMA period (default 26).
        signal: Signal EMA period (default 9).

    Returns:
        Tuple of (macd, macd_signal, macd_hist) Series.
    """
    ema_fast = close.ewm_mean(span=fast, adjust=False)
    ema_slow = close.ewm_mean(span=slow, adjust=False)

    macd_line = (ema_fast - ema_slow).alias("macd")
    signal_line = macd_line.ewm_mean(span=signal, adjust=False).alias("macd_signal")
    histogram = (macd_line - signal_line).alias("macd_hist")

    return macd_line, signal_line, histogram


# ─── Bollinger Bands ─────────────────────────────────────────────────────────


def compute_bollinger_bands(
    close: pl.Series, period: int = 20, num_std: float = 2.0
) -> tuple[pl.Series, pl.Series, pl.Series]:
    """Compute Bollinger Bands (upper, middle, lower).

    Args:
        close: Close price series.
        period: Rolling window (default 20).
        num_std: Number of standard deviations (default 2.0).

    Returns:
        Tuple of (bb_upper, bb_middle, bb_lower) Series.
    """
    middle = close.rolling_mean(window_size=period).alias("bb_middle")
    std = close.rolling_std(window_size=period)

    upper = (middle + num_std * std).alias("bb_upper")
    lower = (middle - num_std * std).alias("bb_lower")

    return upper, middle, lower


# ─── Combined ────────────────────────────────────────────────────────────────


def add_indicators(df: pl.DataFrame) -> pl.DataFrame:
    """Add all technical indicators to a cleaned OHLCV DataFrame.

    Args:
        df: Cleaned OHLCV DataFrame with column `close`.
            Required columns: [date, open, high, low, close, volume]

    Returns:
        DataFrame extended with:
            rsi_14, macd, macd_signal, macd_hist,
            bb_upper, bb_middle, bb_lower
    """
    if df.is_empty():
        return df

    close = df["close"]

    rsi = compute_rsi(close)
    macd, macd_signal, macd_hist = compute_macd(close)
    bb_upper, bb_middle, bb_lower = compute_bollinger_bands(close)

    result = df.with_columns(
        [rsi, macd, macd_signal, macd_hist, bb_upper, bb_middle, bb_lower]
    )

    logger.info(f"Indicators added: {len(result)} rows, 7 new columns.")
    return result
