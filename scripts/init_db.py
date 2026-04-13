"""
Khởi tạo DuckDB schema.

Chạy một lần sau khi clone repo:
    python scripts/init_db.py

Idempotent — safe để chạy nhiều lần, không xóa data cũ.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def main() -> None:
    # Load .env nếu có
    env_path = ".venv_quantx"
    if os.path.exists(env_path):
        from dotenv import load_dotenv
        load_dotenv(env_path)
        print(f"Loaded {env_path}")

    db_path = os.environ.get("DUCKDB_PATH", "data/duckdb/stocklens.duckdb")
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    import duckdb
    from app.storage.schema import init_schema

    print(f"\nInitialising: {db_path}")
    conn = duckdb.connect(db_path)
    from app.storage.schema import SCHEMA_SQL
    conn.execute(SCHEMA_SQL)
    print("Schema initialised")
    conn.close()

    size_mb = os.path.getsize(db_path) / 1024 / 1024
    print(f"\nDB file: {db_path}  ({size_mb:.1f} MB)")
    print("\nNext step:")
    print("  python scripts/backfill_history.py --market VN --years 10")


if __name__ == "__main__":
    main()
