"""Signal Generation: RSI + Volume Alpha composite strategy (V1).

Buy signal logic:
    RSI < 30 (oversold) AND vol_ratio_20 > 2.0 (smart money spike)
    AND close > prev_close (momentum confirmation)

Signal strength = normalized composite score in [0, 1].
"""

import logging

import polars as pl

logger = logging.getLogger(__name__)

# ─── Thresholds ──────────────────────────────────────────────────────────────
_RSI_OVERSOLD = 30.0
_RSI_OVERBOUGHT = 70.0
_VOL_SPIKE_RATIO = 2.0


def generate_signals(df: pl.DataFrame) -> pl.DataFrame:
    """Generate buy/sell signals from an indicators DataFrame.

    Required columns (produced by `add_indicators` + `add_volume_alpha`):
        rsi_14, vol_ratio_20, close

    Adds columns:
        signal         — 'BUY', 'SELL', or 'HOLD'
        signal_strength — float in [0, 1], higher = stronger conviction
        reason         — human-readable string explaining the signal

    Args:
        df: Silver DataFrame containing technical indicators and volume alpha.

    Returns:
        DataFrame extended with signal columns.
    """
    required = {"rsi_14", "vol_ratio_20", "close"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns for signal generation: {missing}")

    if df.is_empty():
        return df

    df = df.sort("date")

    # ── Prev close for momentum check ────────────────────────────────────────
    df = df.with_columns(pl.col("close").shift(1).alias("_prev_close"))

    # ── BUY condition ────────────────────────────────────────────────────────
    buy_cond = (
        (pl.col("rsi_14") < _RSI_OVERSOLD)
        & (pl.col("vol_ratio_20") > _VOL_SPIKE_RATIO)
        & (pl.col("close") > pl.col("_prev_close"))
    )

    # ── SELL condition ───────────────────────────────────────────────────────
    sell_cond = (
        (pl.col("rsi_14") > _RSI_OVERBOUGHT)
        & (pl.col("vol_ratio_20") > _VOL_SPIKE_RATIO)
        & (pl.col("close") < pl.col("_prev_close"))
    )

    # ── Signal label ─────────────────────────────────────────────────────────
    df = df.with_columns(
        pl.when(buy_cond)
        .then(pl.lit("BUY"))
        .when(sell_cond)
        .then(pl.lit("SELL"))
        .otherwise(pl.lit("HOLD"))
        .alias("signal")
    )

    # ── Signal strength: composite score ─────────────────────────────────────
    # BUY strength: how oversold + how high the volume spike
    rsi_score = ((30 - pl.col("rsi_14")) / 30).clip(0, 1)
    vol_score = ((pl.col("vol_ratio_20") - 2) / 8).clip(0, 1)  # 2x–10x → 0–1
    composite = (rsi_score + vol_score) / 2

    df = df.with_columns(
        pl.when(pl.col("signal") == "BUY")
        .then(composite)
        .when(pl.col("signal") == "SELL")
        .then(composite)
        .otherwise(pl.lit(0.0))
        .alias("signal_strength")
    )

    # ── Reason text ──────────────────────────────────────────────────────────
    df = df.with_columns(
        pl.when(pl.col("signal") == "BUY")
        .then(
            pl.format(
                "RSI={} (<30 oversold), vol_ratio={} (>2x spike), close>prev_close",
                pl.col("rsi_14").round(1),
                pl.col("vol_ratio_20").round(2),
            )
        )
        .when(pl.col("signal") == "SELL")
        .then(
            pl.format(
                "RSI={} (>70 overbought), vol_ratio={} (>2x spike), close<prev_close",
                pl.col("rsi_14").round(1),
                pl.col("vol_ratio_20").round(2),
            )
        )
        .otherwise(pl.lit("No signal"))
        .alias("reason")
    ).drop("_prev_close")

    buy_count = (df["signal"] == "BUY").sum()
    sell_count = (df["signal"] == "SELL").sum()
    logger.info(
        f"Signals generated: {buy_count} BUY, {sell_count} SELL, "
        f"{len(df) - buy_count - sell_count} HOLD in {len(df)} rows."
    )

    return df
