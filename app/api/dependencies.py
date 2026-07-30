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
