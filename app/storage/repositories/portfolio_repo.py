"""
Repository cho `portfolio_position` + `sleeve_capital_ledger`.

Đọc danh mục + mở vị thế mới. Không chứa business logic — mọi phép cộng/tổng và
mọi validate nằm ở `app/services/portfolio_service.py`.

Lưu ý migration: cột `portfolio_position.bucket` và bảng `sleeve_capital_ledger`
thuộc phần core/sleeve. Repo detect schema thật (`has_bucket_column()` /
`table_exists()`) và degrade an toàn thay vì ném lỗi, để màn Portfolio vẫn chạy
trên DB chưa migrate.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import duckdb

from app.core.logging import logger

# bucket mặc định khi DB chưa có cột `bucket` (khớp DEFAULT 'core' trong schema.py)
DEFAULT_BUCKET = "core"


@dataclass
class Position:
    """1 row `portfolio_position` + giá đóng cửa mới nhất từ `price_daily`."""

    id: int
    ticker: str
    market: str | None
    bucket: str
    strategy_type: str | None
    status: str | None
    entry_date: date | None
    entry_price: float | None
    quantity: int | None
    stop_loss: float | None
    target_price: float | None
    exit_date: date | None
    exit_price: float | None
    notes: str | None
    last_close: float | None
    last_price_date: date | None


def _f(value: object) -> float | None:
    """Decimal/None → float/None (DuckDB trả Decimal cho cột DECIMAL)."""
    return None if value is None else float(value)  # type: ignore[arg-type]


class PortfolioRepository:
    """Đọc danh mục, kèm giá đóng cửa mới nhất (raw `close` — giá hiển thị)."""

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self._conn = conn

    def has_bucket_column(self) -> bool:
        row = self._conn.execute(
            """
            SELECT COUNT(*) FROM information_schema.columns
            WHERE table_name = 'portfolio_position' AND column_name = 'bucket'
            """
        ).fetchone()
        return bool(row and row[0])

    def list_positions(self, status: str | None = None) -> list[Position]:
        """
        Trả về positions kèm `last_close` (giá gần nhất trong `price_daily`).

        `status=None` → lấy tất cả (open + closed) để service tính được cả
        unrealized lẫn realized P&L.
        """
        bucket_expr = "p.bucket" if self.has_bucket_column() else f"'{DEFAULT_BUCKET}'"
        where_clause = "WHERE p.status = ?" if status else ""

        sql = f"""
            WITH last_px AS (
                SELECT ticker, close, trade_date,
                       ROW_NUMBER() OVER (
                           PARTITION BY ticker ORDER BY trade_date DESC
                       ) AS rn
                FROM price_daily
                WHERE ticker IN (SELECT ticker FROM portfolio_position)
            )
            SELECT p.id, p.ticker, p.market, {bucket_expr} AS bucket,
                   p.strategy_type, p.status, p.entry_date, p.entry_price,
                   p.quantity, p.stop_loss, p.target_price, p.exit_date,
                   p.exit_price, p.notes,
                   lp.close AS last_close, lp.trade_date AS last_price_date
            FROM portfolio_position p
            LEFT JOIN last_px lp ON lp.ticker = p.ticker AND lp.rn = 1
            {where_clause}
            ORDER BY bucket, p.ticker
        """
        rows = self._conn.execute(sql, [status] if status else []).fetchall()

        return [
            Position(
                id=int(r[0]),
                ticker=r[1],
                market=r[2],
                bucket=r[3] or DEFAULT_BUCKET,
                strategy_type=r[4],
                status=r[5],
                entry_date=r[6],
                entry_price=_f(r[7]),
                quantity=int(r[8]) if r[8] is not None else None,
                stop_loss=_f(r[9]),
                target_price=_f(r[10]),
                exit_date=r[11],
                exit_price=_f(r[12]),
                notes=r[13],
                last_close=_f(r[14]),
                last_price_date=r[15],
            )
            for r in rows
        ]

    def insert_position(
        self,
        ticker: str,
        market: str | None,
        bucket: str,
        quantity: int,
        entry_price: float,
        entry_date: date,
        strategy_type: str | None = None,
        stop_loss: float | None = None,
        target_price: float | None = None,
        notes: str | None = None,
    ) -> int:
        """
        Mở 1 vị thế mới, trả `id`. Giá nhận vào là **VND thật** (xem AGENTS.md) —
        repo ghi thẳng, không quy đổi. Việc quy đổi `price_daily` (nghìn-VND) sang
        VND là của service lúc tính P&L, không phải của bảng này.

        `bucket` chỉ ghi khi DB đã có cột (migration core/sleeve); DB cũ thì bỏ
        qua để không nổ trên schema chưa migrate.
        """
        row_id = self._next_id()
        has_bucket = self.has_bucket_column()

        columns = [
            "id", "ticker", "market", "strategy_type", "entry_date", "entry_price",
            "quantity", "stop_loss", "target_price", "status", "notes",
        ]
        values: list[Any] = [
            row_id, ticker, market, strategy_type, entry_date, entry_price,
            quantity, stop_loss, target_price, "open", notes,
        ]
        if has_bucket:
            columns.append("bucket")
            values.append(bucket)

        placeholders = ", ".join("?" for _ in columns)
        self._conn.execute(
            f"INSERT INTO portfolio_position ({', '.join(columns)}) "
            f"VALUES ({placeholders})",
            values,
        )
        return row_id

    def _next_id(self) -> int:
        return self._conn.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM portfolio_position"
        ).fetchone()[0]

    def latest_price_date(self) -> date | None:
        """Ngày giá mới nhất trong DB — để FE biết dữ liệu as-of bao giờ."""
        row = self._conn.execute("SELECT MAX(trade_date) FROM price_daily").fetchone()
        return row[0] if row else None


class SleeveCapitalRepository:
    """
    Đọc `sleeve_capital_ledger` — chỉ chứa vốn NGOẠI SINH cấp cho sleeve
    (`alloc`, `external_deposit`).

    Lãi/lỗ đã chốt của sleeve KHÔNG nằm trong bảng này (bỏ khỏi CHECK từ
    2026-07-31) — service tính on-the-fly từ position sleeve đã đóng rồi cộng
    vào entitlement. Repo chỉ cộng, không phán xét nguồn vốn; asymmetric funding
    đã được enforce ở DB CHECK.
    """

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self._conn = conn

    def table_exists(self) -> bool:
        row = self._conn.execute(
            """
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_schema = 'main' AND table_name = 'sleeve_capital_ledger'
            """
        ).fetchone()
        return bool(row and row[0])

    def ledger_total(self) -> float | None:
        """
        SUM(amount) toàn ledger = phần vốn ngoại sinh của entitlement.

        Trả None nếu bảng chưa tồn tại (migration chưa chạy) — phân biệt với 0.0
        nghĩa là "có ledger nhưng chưa cấp vốn".
        """
        if not self.table_exists():
            logger.warning(
                "[portfolio] sleeve_capital_ledger chưa tồn tại — "
                "entitlement=None (migration core/sleeve chưa apply)"
            )
            return None
        row = self._conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM sleeve_capital_ledger"
        ).fetchone()
        return float(row[0]) if row and row[0] is not None else 0.0

    def breakdown_by_event_type(self) -> dict[str, float]:
        """Tổng theo `event_type` — để UI show vốn ngoại sinh đến từ đâu."""
        if not self.table_exists():
            return {}
        rows = self._conn.execute(
            """
            SELECT event_type, SUM(amount)
            FROM sleeve_capital_ledger
            GROUP BY event_type
            ORDER BY event_type
            """
        ).fetchall()
        return {r[0]: float(r[1]) for r in rows}
