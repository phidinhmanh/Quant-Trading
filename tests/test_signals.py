"""Test Signal Generation (Strategy V1)."""

import polars as pl
import pytest
from vquant.signals.strategy_v1 import generate_signals


def test_generate_signals(mock_indicators_df: pl.DataFrame) -> None:
    """Test generating BUY/SELL/HOLD from indicator DataFrame."""
    df = generate_signals(mock_indicators_df)

    assert "signal" in df.columns
    assert "signal_strength" in df.columns
    assert "reason" in df.columns

    # Verify signal values are valid enum
    valid_signals = {"BUY", "SELL", "HOLD"}
    unique_signals = set(df["signal"].unique().to_list())
    assert unique_signals.issubset(valid_signals)

    # Check that strength is within [0, 1]
    assert df["signal_strength"].min() >= 0.0
    assert df["signal_strength"].max() <= 1.0

    # Ensure HOLDS have 0 strength
    holds = df.filter(pl.col("signal") == "HOLD")
    if not holds.is_empty():
        assert holds["signal_strength"].sum() == 0.0
        assert holds["reason"][0] == "No signal"


def test_missing_columns() -> None:
    """Test raising ValueError on missing indicator columns."""
    df = pl.DataFrame({"date": [], "close": []})
    with pytest.raises(ValueError, match="Missing columns"):
        generate_signals(df)
