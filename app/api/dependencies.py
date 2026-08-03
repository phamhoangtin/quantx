"""
FastAPI dependencies.

`get_db` mở connection DuckDB **read-only** cho mỗi request:
  - DuckDB mỗi thread nên 1 connection riêng (FastAPI chạy sync endpoint trong
    threadpool) → tạo mới mỗi request, đóng sau khi trả response.
  - read_only=True để serving layer không giữ write-lock, không chặn
    sync/indicator script chạy nền.
"""
from __future__ import annotations

from typing import Generator

import duckdb
from fastapi import HTTPException

from app.core.config import settings
from app.core.logging import logger
from app.storage.database import get_connection


def get_db() -> Generator[duckdb.DuckDBPyConnection, None, None]:
    try:
        conn = get_connection(read_only=True)
    except duckdb.Error as e:
        # DuckDB single-writer: nếu script sync đang giữ write-lock thì mở
        # read-only cũng fail. Trả 503 thay vì 500 để FE biết là tạm thời.
        logger.error(f"[api] không mở được DuckDB ({settings.duckdb_path}): {e}")
        raise HTTPException(
            status_code=503,
            detail=(
                "Không mở được database (có thể script sync đang chạy và giữ "
                "lock). Thử lại sau."
            ),
        ) from e
    try:
        yield conn
    finally:
        conn.close()


def get_db_write() -> Generator[duckdb.DuckDBPyConnection, None, None]:
    """
    Connection GHI cho các endpoint user nhập liệu (watchlist, portfolio).

    Tách khỏi `get_db` chứ không nâng cả serving layer lên read-write: DuckDB là
    single-writer, mọi request đọc mà giữ write-lock sẽ chặn script sync/indicator
    chạy nền. Chỉ endpoint nào thực sự ghi mới mở connection này, và đóng ngay.
    """
    try:
        conn = get_connection(read_only=False)
    except duckdb.Error as e:
        logger.error(f"[api] không mở được DuckDB để ghi ({settings.duckdb_path}): {e}")
        raise HTTPException(
            status_code=503,
            detail=(
                "Không ghi được vào database — DuckDB chỉ cho 1 tiến trình ghi "
                "tại một thời điểm. Nhiều khả năng script sync/indicator đang "
                "chạy. Thử lại sau khi script xong."
            ),
        ) from e
    try:
        yield conn
    finally:
        conn.close()
