"""PostgreSQL data loader for the V-Quant Pipeline.

Handles upserting Polars DataFrames into the PostgreSQL database using
SQLAlchemy. It also validates data using Pydantic schemas before insertion.
"""

import logging
import polars as pl
from sqlalchemy import create_engine, MetaData
from sqlalchemy.dialects.postgresql import insert

from vquant.models.schemas import (
    Base,
    StockOHLCVSchema,
    StockIndicatorsSchema,
    TradeSignalSchema,
)

logger = logging.getLogger(__name__)

# Map table names to their Pydantic schemas for optional validation
SCHEMAS = {
    "stock_ohlcv": StockOHLCVSchema,
    "stock_indicators": StockIndicatorsSchema,
    "trade_signals": TradeSignalSchema,
}


def init_db(connection_uri: str) -> None:
    """Initializes the database schema (creates tables if they don't exist)."""
    engine = create_engine(connection_uri)
    Base.metadata.create_all(engine)
    logger.info("Database schemas initialized via SQLAlchemy.")


def validate_dataframe(df: pl.DataFrame, table_name: str) -> None:
    """Validates the first few rows of a DataFrame against the Pydantic schema."""
    schema = SCHEMAS.get(table_name)
    if not schema or df.is_empty():
        return

    # Check the first 5 rows to ensure data types and required fields align
    sample_records = df.head(5).to_dicts()
    for record in sample_records:
        schema.model_validate(record)


def upsert_to_postgres(df: pl.DataFrame, table_name: str, connection_uri: str) -> None:
    """
    Upserts a Polars DataFrame into a PostgreSQL table.
    Handles ON CONFLICT DO UPDATE behavior for primary keys.
    """
    if df.is_empty():
        logger.warning(f"DataFrame for table '{table_name}' is empty. Skipping upsert.")
        return

    # 1. Validate data
    try:
        validate_dataframe(df, table_name)
    except Exception as e:
        logger.error(f"Data validation failed for table '{table_name}': {e}")
        raise

    engine = create_engine(connection_uri)
    metadata = MetaData()
    metadata.reflect(bind=engine)

    # Convert dataframe to dictionary records. PyArrow Null defaults to Python None nicely in Polars
    records = df.to_dicts()

    if table_name not in metadata.tables:
        logger.info(
            f"Table {table_name} not found in metadata. Creating it via Pandas or Polars."
        )
        df.write_database(
            table_name=table_name,
            connection=connection_uri,
            if_table_exists="replace",
            engine="sqlalchemy",
        )
        return

    table = metadata.tables[table_name]
    primary_keys = [col.name for col in table.primary_key.columns]

    with engine.begin() as conn:
        if not primary_keys:
            # If no primary keys, just append
            conn.execute(table.insert(), records)
            logger.info(
                f"Appended {len(records)} records to {table_name} (No PKs found)."
            )
            return

        stmt = insert(table).values(records)

        # Build ON CONFLICT DO UPDATE statement
        update_cols = {c.name: c for c in stmt.excluded if c.name not in primary_keys}

        if update_cols:
            upsert_stmt = stmt.on_conflict_do_update(
                index_elements=primary_keys,
                set_=update_cols,
            )
        else:
            upsert_stmt = stmt.on_conflict_do_nothing(index_elements=primary_keys)

        result = conn.execute(upsert_stmt)
        logger.info(f"Upserted {len(records)} records into {table_name}.")
