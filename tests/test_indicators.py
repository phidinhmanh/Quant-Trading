"""Test Technical Indicators (RSI, MACD, Bollinger Bands)."""

import polars as pl
from vquant.transformers.indicators import add_indicators


def test_add_indicators(mock_ohlcv: pl.DataFrame) -> None:
    """Test indicators pipeline produces correct columns."""
    df = add_indicators(mock_ohlcv)

    expected_cols = {
        "rsi_14",
        "macd",
        "macd_signal",
        "macd_hist",
        "bb_upper",
        "bb_middle",
        "bb_lower",
    }
    assert expected_cols.issubset(df.columns)

    # First row should be null for RSI due to diff()
    # EWM doesn't require a full window of nulls like rolling_mean
    assert df["rsi_14"].head(1).null_count() == 1
    assert df["bb_upper"].head(19).null_count() == 19

    # Tail rows should have valid values
    tail = df.tail(1).to_dicts()[0]
    assert tail["rsi_14"] is not None
    assert 0 <= tail["rsi_14"] <= 100

    assert tail["bb_middle"] is not None
    assert tail["bb_lower"] <= tail["bb_middle"] <= tail["bb_upper"]


def test_indicators_empty() -> None:
    """Test handling of empty DataFrame."""
    empty_df = pl.DataFrame({"date": [], "open": [], "close": []})
    result = add_indicators(empty_df)
    assert result.is_empty()
