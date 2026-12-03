"""Small helpers to store the processed data in SQLite and query it.

SQLite is a file-based database that ships with Python (`sqlite3` module),
so no server or extra package is needed.
"""
import sqlite3
from pathlib import Path

import pandas as pd


def write_tables(db_path: Path, tables: dict[str, pd.DataFrame]) -> None:
    """Write each DataFrame to its own table, replacing existing tables."""
    with sqlite3.connect(db_path) as conn:
        for name, df in tables.items():
            df.to_sql(name, conn, if_exists="replace", index=False)
        # An index on the columns used in WHERE / GROUP BY makes queries faster.
        if "monthly" in tables:
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_monthly_city_year_month "
                "ON monthly (city_name, year, month)"
            )


def read_sql_file(path: Path) -> str:
    """Return the text of a .sql file."""
    return Path(path).read_text(encoding="utf-8")


def run_query(db_path: Path, sql: str) -> pd.DataFrame:
    """Run a SELECT statement and return the result as a DataFrame."""
    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query(sql, conn)
