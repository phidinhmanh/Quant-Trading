"""Test Volume Spike and Shark Signal Detection."""

import polars as pl
from vquant.transformers.volume_alpha import add_volume_alpha


def test_volume_alpha(mock_ohlcv: pl.DataFrame) -> None:
    """Test volume ratio and shark signal logic."""
    df = add_volume_alpha(mock_ohlcv)

    assert "vol_ratio_20" in df.columns
    assert "is_volume_spike" in df.columns
    assert "shark_signal" in df.columns

    # Check Day 15 (index 15) which was mocked as a massive 5x spike
    # Note: data is sorted ascending by date inside the transformer
    day = df.filter(pl.col("date") == mock_ohlcv["date"][15]).to_dicts()[0]

    assert day["is_volume_spike"] is True
    assert day["vol_ratio_20"] > 2.0

    # It was also a bullish marubozu-like candle (5% body)
    assert day["shark_signal"] is True


def test_volume_alpha_empty() -> None:
    """Test handling of empty DataFrame."""
    empty_df = pl.DataFrame({"date": [], "open": [], "close": [], "volume": []})
    result = add_volume_alpha(empty_df)
    assert result.is_empty()
