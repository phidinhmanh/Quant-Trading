"""Shared test fixtures for V-Quant pipeline."""

import polars as pl
import pytest


@pytest.fixture
def mock_ohlcv() -> pl.DataFrame:
    """A realistic 30-day mock OHLCV dataset for testing indicators.

    Includes a mix of uptrends, downtrends, and a specific volume
    spike on day 15 to test volume alpha logic.
    """
    import random
    from datetime import date, timedelta

    random.seed(42)  # Deterministic test data
    today = date(2026, 1, 30)

    rows = []
    price = 50_000.0  # VND
    base_volume = 1_000_000

    for i in range(30):
        d = today - timedelta(days=30 - i)

        # Day 15: Big volume spike & strong bullish candle
        if i == 15:
            open_ = price
            close = price * 1.05  # +5% (marubozu-like)
            high = close
            low = open_
            volume = base_volume * 5  # 5x spike
            price = close
        # Day 20: Doji (open ≈ close)
        elif i == 20:
            open_ = price
            close = price * 1.001
            high = price * 1.02
            low = price * 0.98
            volume = base_volume
            price = close
        else:
            change = random.uniform(-0.02, 0.02)
            open_ = price * random.uniform(0.99, 1.01)
            close = price * (1 + change)
            high = max(open_, close) * random.uniform(1.0, 1.01)
            low = min(open_, close) * random.uniform(0.99, 1.0)
            volume = int(base_volume * random.uniform(0.8, 1.2))
            price = close

        rows.append(
            {
                "date": d,
                "open": round(open_, 2),
                "high": round(high, 2),
                "low": round(low, 2),
                "close": round(close, 2),
                "volume": volume,
                "symbol": "MOCK",
            }
        )

    return pl.DataFrame(rows).with_columns(pl.col("date").cast(pl.Date))


@pytest.fixture
def mock_indicators_df(mock_ohlcv: pl.DataFrame) -> pl.DataFrame:
    """Mock DataFrame with indicators already calculated."""
    from vquant.transformers.indicators import add_indicators
    from vquant.transformers.volume_alpha import add_volume_alpha

    df = add_indicators(mock_ohlcv)
    df = add_volume_alpha(df)
    return df
