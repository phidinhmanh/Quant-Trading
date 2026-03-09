"""Database models and Pydantic schemas for V-Quant Pipeline.

This module defines the SQLAlchemy ORM models for defining the PostgreSQL
schema and the Pydantic models for data validation.
"""

from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict
from sqlalchemy import BigInteger, Boolean, Column, Date, Float, String
from sqlalchemy.orm import declarative_base

Base = declarative_base()


# ─── SQLAlchemy ORM Models ───────────────────────────────────────


class StockOHLCV(Base):
    """Bronze/Silver Layer - Cleaned OHLCV Data."""

    __tablename__ = "stock_ohlcv"

    symbol = Column(String(10), primary_key=True)
    date = Column(Date, primary_key=True)
    open = Column(Float)
    high = Column(Float)
    low = Column(Float)
    close = Column(Float)
    volume = Column(BigInteger)


class StockIndicators(Base):
    """Silver Layer - Technical Indicators & Patterns."""

    __tablename__ = "stock_indicators"

    symbol = Column(String(10), primary_key=True)
    date = Column(Date, primary_key=True)
    rsi_14 = Column(Float, nullable=True)
    macd = Column(Float, nullable=True)
    macd_signal = Column(Float, nullable=True)
    bb_upper = Column(Float, nullable=True)
    bb_middle = Column(Float, nullable=True)
    bb_lower = Column(Float, nullable=True)
    vol_ratio_20 = Column(Float, nullable=True)
    is_volume_spike = Column(Boolean, nullable=True)
    is_marubozu = Column(Boolean, nullable=True)
    is_doji = Column(Boolean, nullable=True)


class TradeSignal(Base):
    """Gold Layer - Buy/Sell/Hold Signals."""

    __tablename__ = "trade_signals"

    symbol = Column(String(10), primary_key=True)
    date = Column(Date, primary_key=True)
    signal = Column(String(10))  # BUY / SELL / HOLD
    signal_strength = Column(Float)
    reason = Column(String(255))


# ─── Pydantic Validation Schemas ─────────────────────────────────


class StockOHLCVSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    symbol: str
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: int


class StockIndicatorsSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    symbol: str
    date: date
    rsi_14: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    bb_upper: Optional[float] = None
    bb_middle: Optional[float] = None
    bb_lower: Optional[float] = None
    vol_ratio_20: Optional[float] = None
    is_volume_spike: Optional[bool] = None
    is_marubozu: Optional[bool] = None
    is_doji: Optional[bool] = None


class TradeSignalSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    symbol: str
    date: date
    signal: str
    signal_strength: float
    reason: str
