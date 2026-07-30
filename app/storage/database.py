# DuckDB connection factory
"""
DuckDB connection factory.

Dùng db_session() làm context manager trong toàn bộ app:

    from app.storage.database import db_session

    with db_session() as conn:
        df = conn.execute("SELECT * FROM price_daily WHERE ticker = ?", ["VCB"]).df()
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Generator

import duckdb

from app.core.config import settings
from app.core.logging import logger


def get_connection(read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """
    Trả về connection mới. Caller chịu trách nhiệm đóng.
    Với DuckDB, mỗi thread nên dùng connection riêng.

    read_only=True cho serving layer (FastAPI) — chỉ đọc, không giữ write-lock
    nên không chặn sync/indicator script đang chạy nền.
    """
    return duckdb.connect(settings.duckdb_path, read_only=read_only)


@contextmanager
def db_session() -> Generator[duckdb.DuckDBPyConnection, None, None]:
    """
    Context manager — tự đóng connection sau khi dùng xong.

    Example:
        with db_session() as conn:
            rows = conn.execute("SELECT COUNT(*) FROM price_daily").fetchone()
    """
    conn = get_connection()
    try:
        yield conn
    except Exception as e:
        logger.error(f"DB error: {e}")
        raise
    finally:
        conn.close()


def init_db() -> None:
    """
    Idempotent startup: tạo DB file + tất cả tables nếu chưa có.
    Gọi từ app/main.py khi FastAPI khởi động.
    """
    os.makedirs(os.path.dirname(settings.duckdb_path), exist_ok=True)
    from app.storage.schema import init_schema
    conn = get_connection()
    init_schema(conn)
    conn.close()
    logger.info(f"DB ready: {settings.duckdb_path}")
