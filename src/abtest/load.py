"""Сырые таблицы -> DuckDB -> таблица user_metrics."""
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).parents[2]
TABLES = ("users", "assignments", "events", "orders")


def connect(tables: dict[str, pd.DataFrame] | None = None) -> duckdb.DuckDBPyConnection:
    """Без аргумента читает data/*.csv, в тестах получает готовые таблицы."""
    con = duckdb.connect()
    for name in TABLES:
        if tables is None:
            con.read_csv(str(ROOT / "data" / f"{name}.csv")).create(name)
        else:
            con.from_df(tables[name]).create(name)
    con.execute("CREATE TABLE user_metrics AS " + sql("user_metrics"))
    return con


def sql(name: str) -> str:
    return (ROOT / "sql" / f"{name}.sql").read_text(encoding="utf-8")
