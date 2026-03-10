"""Streamlit Dashboard — V-Quant Signal Explorer.

Gold Layer dashboard for Vietnamese VN30 equity signals.
Visualises cleaned OHLCV, technical indicators, and BUY/SELL signals.

Run:
    uv run streamlit run streamlit/dashboard.py
"""

import sys
from pathlib import Path

import polars as pl
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from vquant.config import VN30_SYMBOLS, settings
from vquant.signals.strategy_v1 import generate_signals

# ─── Plotly import (bundled with streamlit) ──────────────────────────────────
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ─── Page Config ─────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="V-Quant | Signal Explorer",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── Custom CSS ──────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    .metric-green { color: #00C853; font-weight: bold; }
    .metric-red   { color: #FF1744; font-weight: bold; }
    .signal-buy   { background: #00C85322; border-left: 4px solid #00C853;
                    padding: 8px 12px; border-radius: 4px; }
    .signal-sell  { background: #FF174422; border-left: 4px solid #FF1744;
                    padding: 8px 12px; border-radius: 4px; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ─── Data loading ─────────────────────────────────────────────────────────────


@st.cache_data(ttl=3600)
def load_silver(symbol: str) -> pl.DataFrame:
    """Load Silver layer Parquet for a given symbol."""
    path = settings.silver_path / symbol / "data.parquet"
    if path.exists():
        return pl.read_parquet(path)
    return pl.DataFrame()


@st.cache_data(ttl=3600)
def load_signals(df: pl.DataFrame) -> pl.DataFrame:
    """Run strategy_v1 on a Silver DataFrame and return the full signal df."""
    if df.is_empty():
        return df
    return generate_signals(df)


def available_symbols() -> list[str]:
    """Return symbols that have Silver data on disk."""
    available = [
        s for s in VN30_SYMBOLS if (settings.silver_path / s / "data.parquet").exists()
    ]
    return available or VN30_SYMBOLS


# ─── Sidebar ──────────────────────────────────────────────────────────────────

st.sidebar.title("📊 V-Quant Explorer")
st.sidebar.markdown("**Vietnam VN30 Signal Dashboard**")
st.sidebar.divider()

symbols = available_symbols()
selected = st.sidebar.selectbox("🏢 Chọn mã cổ phiếu", symbols, index=0)

lookback_days = st.sidebar.slider("📅 Số ngày gần nhất", 30, 365, 120, step=10)
show_patterns = st.sidebar.toggle("🕯️ Hiện candlestick patterns", value=True)
st.sidebar.divider()
st.sidebar.caption("Data: Silver → Polars Parquet")

# ─── Load data ────────────────────────────────────────────────────────────────

raw_df = load_silver(selected)

if raw_df.is_empty():
    st.error(
        f"Không tìm thấy dữ liệu Silver cho **{selected}**. "
        "Hãy chạy `make transform` trước."
    )
    st.stop()

signal_df = load_signals(raw_df)
df = signal_df.tail(lookback_days)

if df.is_empty():
    st.warning("Không có dữ liệu trong khoảng thời gian được chọn.")
    st.stop()

dates = df["date"].to_list()
close = df["close"].to_list()
latest = df.tail(1).to_dicts()[0]

# ─── Header metrics ───────────────────────────────────────────────────────────

st.title(f"📈 {selected} — Signal Dashboard")
col1, col2, col3, col4 = st.columns(4)

rsi_val = latest.get("rsi_14") or 0
vol_ratio = latest.get("vol_ratio_20") or 0
last_signal = latest.get("signal", "HOLD")
signal_strength = latest.get("signal_strength", 0) or 0

with col1:
    st.metric("📌 Giá đóng cửa", f"{latest['close']:,.0f}", delta=None)
with col2:
    delta_c = (
        f"{(latest['close'] / df['close'].to_list()[-2] - 1) * 100:.2f}%"
        if len(df) > 1
        else "—"
    )
    st.metric(
        "📈 RSI-14", f"{rsi_val:.1f}", help="Dải 0-30: oversold | 70-100: overbought"
    )
with col3:
    st.metric("🌊 Vol Ratio 20d", f"{vol_ratio:.2f}x", help=">2x = volume spike")
with col4:
    color = "🟢" if last_signal == "BUY" else ("🔴" if last_signal == "SELL" else "⚪")
    st.metric(
        f"{color} Last Signal",
        last_signal,
        delta=f"Strength: {signal_strength:.0%}" if last_signal != "HOLD" else None,
    )

st.divider()

# ─── CHART 1: Candlestick + Bollinger Bands ───────────────────────────────────

fig = make_subplots(
    rows=3,
    cols=1,
    shared_xaxes=True,
    vertical_spacing=0.04,
    row_heights=[0.55, 0.25, 0.20],
    subplot_titles=("Giá + Bollinger Bands", "RSI-14", "Volume + Signal"),
)

# Candlestick
fig.add_trace(
    go.Candlestick(
        x=dates,
        open=df["open"].to_list(),
        high=df["high"].to_list(),
        low=df["low"].to_list(),
        close=close,
        name="OHLCV",
        increasing_line_color="#00C853",
        decreasing_line_color="#FF1744",
    ),
    row=1,
    col=1,
)

# Bollinger Bands
if "bb_upper" in df.columns:
    bb_upper = df["bb_upper"].fill_null(strategy="forward").to_list()
    bb_lower = df["bb_lower"].fill_null(strategy="forward").to_list()
    bb_mid = df["bb_middle"].fill_null(strategy="forward").to_list()

    fig.add_trace(
        go.Scatter(
            x=dates,
            y=bb_upper,
            name="BB Upper",
            line=dict(color="#90CAF9", width=1, dash="dot"),
            showlegend=False,
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=bb_lower,
            name="BB Lower",
            line=dict(color="#90CAF9", width=1, dash="dot"),
            fill="tonexty",
            fillcolor="rgba(144,202,249,0.08)",
            showlegend=False,
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=dates,
            y=bb_mid,
            name="BB Mid",
            line=dict(color="#64B5F6", width=1),
            showlegend=False,
        ),
        row=1,
        col=1,
    )

# MACD on row 3 (RSI uses row 2)
if "macd" in df.columns:
    macd_vals = df["macd"].fill_null(0).to_list()
    signal_line = df["macd_signal"].fill_null(0).to_list()
    macd_hist = df["macd_hist"].fill_null(0).to_list()

    # Put MACD in RSI row for cleaner layout — instead draw a separate chart below

# BUY/SELL signal markers on price chart
buy_rows = df.filter(pl.col("signal") == "BUY")
sell_rows = df.filter(pl.col("signal") == "SELL")

if len(buy_rows) > 0:
    fig.add_trace(
        go.Scatter(
            x=buy_rows["date"].to_list(),
            y=buy_rows["low"].to_list(),
            mode="markers",
            marker=dict(
                symbol="triangle-up",
                size=14,
                color="#00C853",
                line=dict(width=1, color="#fff"),
            ),
            name="BUY",
        ),
        row=1,
        col=1,
    )

if len(sell_rows) > 0:
    fig.add_trace(
        go.Scatter(
            x=sell_rows["date"].to_list(),
            y=sell_rows["high"].to_list(),
            mode="markers",
            marker=dict(
                symbol="triangle-down",
                size=14,
                color="#FF1744",
                line=dict(width=1, color="#fff"),
            ),
            name="SELL",
        ),
        row=1,
        col=1,
    )

# RSI
if "rsi_14" in df.columns:
    rsi_vals = df["rsi_14"].fill_null(strategy="forward").to_list()
    fig.add_trace(
        go.Scatter(
            x=dates, y=rsi_vals, name="RSI-14", line=dict(color="#CE93D8", width=2)
        ),
        row=2,
        col=1,
    )
    fig.add_hline(y=70, line=dict(color="#FF1744", width=1, dash="dash"), row=2, col=1)
    fig.add_hline(y=30, line=dict(color="#00C853", width=1, dash="dash"), row=2, col=1)

# Volume bars colored by spike
vol_vals = df["volume"].to_list()
is_spike = (
    df["is_volume_spike"].to_list()
    if "is_volume_spike" in df.columns
    else [False] * len(df)
)
vol_colors = ["#FF6F00" if s else "#78909C" for s in is_spike]

fig.add_trace(
    go.Bar(
        x=dates,
        y=vol_vals,
        name="Volume",
        marker_color=vol_colors,
        opacity=0.8,
    ),
    row=3,
    col=1,
)

# Layout
fig.update_layout(
    height=720,
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(17,17,27,0.95)",
    font=dict(color="#E0E0E0", size=12),
    legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
    xaxis_rangeslider_visible=False,
    margin=dict(l=0, r=0, t=40, b=10),
)
fig.update_yaxes(gridcolor="rgba(255,255,255,0.06)", showgrid=True)
fig.update_xaxes(gridcolor="rgba(255,255,255,0.04)")

st.plotly_chart(fig, use_container_width=True)

# ─── MACD Chart (separate) ────────────────────────────────────────────────────

if "macd" in df.columns:
    st.subheader("MACD (12, 26, 9)")
    macd_fig = go.Figure()
    macd_hist = df["macd_hist"].fill_null(0).to_list()
    macd_line = df["macd"].fill_null(0).to_list()
    sig_line = df["macd_signal"].fill_null(0).to_list()

    macd_fig.add_trace(
        go.Bar(
            x=dates,
            y=macd_hist,
            name="Histogram",
            marker_color=["#00C853" if v >= 0 else "#FF1744" for v in macd_hist],
            opacity=0.7,
        )
    )
    macd_fig.add_trace(
        go.Scatter(
            x=dates, y=macd_line, name="MACD", line=dict(color="#29B6F6", width=1.5)
        )
    )
    macd_fig.add_trace(
        go.Scatter(
            x=dates, y=sig_line, name="Signal", line=dict(color="#FF8F00", width=1.5)
        )
    )
    macd_fig.update_layout(
        height=220,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(17,17,27,0.95)",
        font=dict(color="#E0E0E0"),
        margin=dict(l=0, r=0, t=10, b=10),
        legend=dict(orientation="h"),
        xaxis=dict(showgrid=False),
        yaxis=dict(gridcolor="rgba(255,255,255,0.06)"),
    )
    st.plotly_chart(macd_fig, use_container_width=True)

# ─── Signal Table ─────────────────────────────────────────────────────────────

st.subheader("📋 Tín hiệu BUY / SELL gần nhất")

actionable = (
    signal_df.filter(pl.col("signal").is_in(["BUY", "SELL"]))
    .select(
        [
            "date",
            "signal",
            "signal_strength",
            "reason",
            "close",
            "rsi_14",
            "vol_ratio_20",
        ]
    )
    .sort("date", descending=True)
    .head(20)
)

if actionable.is_empty():
    st.info("Không có tín hiệu BUY/SELL trong dữ liệu Silver hiện tại.")
else:
    action_pd = actionable.to_pandas()
    action_pd["signal_strength"] = action_pd["signal_strength"].apply(
        lambda x: f"{x:.0%}"
    )
    action_pd["rsi_14"] = action_pd["rsi_14"].apply(lambda x: f"{x:.1f}" if x else "—")
    action_pd["vol_ratio_20"] = action_pd["vol_ratio_20"].apply(
        lambda x: f"{x:.2f}x" if x else "—"
    )
    action_pd["close"] = action_pd["close"].apply(lambda x: f"{x:,.0f}")
    action_pd.columns = [
        "📅 Ngày",
        "📡 Signal",
        "💪 Strength",
        "📝 Lý do",
        "💰 Giá đóng",
        "RSI",
        "Vol Ratio",
    ]

    st.dataframe(
        action_pd,
        use_container_width=True,
        hide_index=True,
        column_config={
            "📡 Signal": st.column_config.TextColumn(width="small"),
            "💪 Strength": st.column_config.TextColumn(width="small"),
        },
    )

# ─── Candle Pattern breakdown ─────────────────────────────────────────────────

if show_patterns and "candle_pattern" in df.columns:
    st.subheader("🕯️ Phân bố Candlestick Patterns")
    pattern_counts = (
        df.group_by("candle_pattern")
        .len()
        .rename({"len": "Số lần"})
        .sort("Số lần", descending=True)
    ).to_pandas()
    pattern_counts.columns = ["Pattern", "Số lần"]
    st.bar_chart(pattern_counts.set_index("Pattern"))

# ─── Footer ───────────────────────────────────────────────────────────────────

st.divider()
st.caption(
    f"V-Quant Pipeline • Silver data: {len(raw_df)} rows • "
    f"Lookback: {lookback_days} days • "
    f"Signals computed by `strategy_v1` (RSI + Volume Alpha)"
)
