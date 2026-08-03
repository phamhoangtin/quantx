"""
Repository cho bảng `watchlist` — danh sách mã DO USER chọn.

Không nhầm với cohort WATCH của scorer (`signal_daily.recommendation`): cái kia
là ý kiến của máy tính lại mỗi phiên, bảng này là ý muốn của người.

Mirror convention của các repo khác: manual id = MAX(id)+1 (DuckDB sequence
không bền, xem AGENTS.md).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

import duckdb


@dataclass
class WatchlistItem:
    ticker: str
    market: str | None = None
    added_date: date | None = None
    target_price: float | None = None    # VND thật (user nhập)
    note: str | None = None
    id: int | None = None
    created_at: datetime | None = None


def _f(value: Any) -> float | None:
    """Decimal/None → float/None (DuckDB trả Decimal cho cột DECIMAL)."""
    return None if value is None else float(value)


class WatchlistRepository:

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self._conn = conn

    # ── Read ──────────────────────────────────────────────────

    def table_exists(self) -> bool:
        row = self._conn.execute(
            "SELECT COUNT(*) FROM information_schema.tables "
            "WHERE table_name = 'watchlist'"
        ).fetchone()
        return bool(row and row[0])

    def list_items(self) -> list[WatchlistItem]:
        rows = self._conn.execute(
            """
            SELECT w.id, w.ticker, w.market, w.added_date, w.target_price,
                   w.note, w.created_at
            FROM watchlist w
            ORDER BY w.added_date DESC, w.ticker
            """
        ).fetchall()
        return [
            WatchlistItem(
                id=int(r[0]),
                ticker=r[1],
                market=r[2],
                added_date=r[3],
                target_price=_f(r[4]),
                note=r[5],
                created_at=r[6],
            )
            for r in rows
        ]

    def list_enriched(self) -> list[dict[str, Any]]:
        """
        Watchlist + giá mới nhất + signal mới nhất, trong MỘT query.

        Không lặp `get_latest_row()` theo từng mã: mỗi lần gọi là một lượt quét
        `price_daily` (3,45 triệu dòng), 30 mã thành 30 lượt. Window function
        gom hết về một lần đọc.

        Giá trả ra là RAW từ DB (nghìn-VND với VN) — service chịu trách nhiệm
        nhân `PRICE_SCALE` trước khi ra khỏi backend.
        """
        rows = self._conn.execute(
            """
            WITH px AS (
                SELECT ticker, trade_date, close,
                       LAG(close) OVER (
                           PARTITION BY ticker ORDER BY trade_date
                       ) AS prev_close,
                       ROW_NUMBER() OVER (
                           PARTITION BY ticker ORDER BY trade_date DESC
                       ) AS rn
                FROM price_daily
                WHERE ticker IN (SELECT ticker FROM watchlist)
            ),
            sg AS (
                SELECT ticker, signal_date, composite_score, recommendation,
                       ROW_NUMBER() OVER (
                           PARTITION BY ticker ORDER BY signal_date DESC
                       ) AS rn
                FROM signal_daily
                WHERE ticker IN (SELECT ticker FROM watchlist)
            )
            SELECT w.id, w.ticker, w.market, w.added_date, w.target_price, w.note,
                   sym.name,
                   px.close, px.prev_close, px.trade_date,
                   sg.signal_date, sg.composite_score, sg.recommendation
            FROM watchlist w
            LEFT JOIN symbol sym ON sym.ticker = w.ticker
            LEFT JOIN px ON px.ticker = w.ticker AND px.rn = 1
            LEFT JOIN sg ON sg.ticker = w.ticker AND sg.rn = 1
            ORDER BY w.added_date DESC, w.ticker
            """
        ).fetchall()

        return [
            {
                "id": int(r[0]),
                "ticker": r[1],
                "market": r[2],
                "added_date": r[3],
                "target_price": _f(r[4]),
                "note": r[5],
                "name": r[6],
                "close": _f(r[7]),
                "prev_close": _f(r[8]),
                "price_date": r[9],
                "signal_date": r[10],
                "composite_score": _f(r[11]),
                "recommendation": r[12],
            }
            for r in rows
        ]

    def get(self, ticker: str) -> WatchlistItem | None:
        row = self._conn.execute(
            "SELECT id, ticker, market, added_date, target_price, note, created_at "
            "FROM watchlist WHERE ticker = ?",
            [ticker],
        ).fetchone()
        if not row:
            return None
        return WatchlistItem(
            id=int(row[0]),
            ticker=row[1],
            market=row[2],
            added_date=row[3],
            target_price=_f(row[4]),
            note=row[5],
            created_at=row[6],
        )

    def tickers(self) -> set[str]:
        return {
            r[0] for r in self._conn.execute("SELECT ticker FROM watchlist").fetchall()
        }

    # ── Write ─────────────────────────────────────────────────

    def add(self, item: WatchlistItem) -> WatchlistItem:
        """
        Thêm mã. Idempotent theo ticker: mã đã có thì CẬP NHẬT note/target_price
        và giữ nguyên `added_date` — thêm lại một mã đang theo dõi không được làm
        mất mốc "theo dõi từ bao giờ".
        """
        existing = self.get(item.ticker)
        if existing is not None:
            self._conn.execute(
                """
                UPDATE watchlist
                SET target_price = COALESCE(?, target_price),
                    note         = COALESCE(?, note)
                WHERE ticker = ?
                """,
                [item.target_price, item.note, item.ticker],
            )
            return self.get(item.ticker)  # type: ignore[return-value]

        self._conn.execute(
            """
            INSERT INTO watchlist (id, ticker, market, added_date, target_price, note)
            VALUES (?, ?, ?, COALESCE(?, current_date), ?, ?)
            """,
            [
                self._next_id(),
                item.ticker,
                item.market,
                item.added_date,
                item.target_price,
                item.note,
            ],
        )
        return self.get(item.ticker)  # type: ignore[return-value]

    def remove(self, ticker: str) -> bool:
        """True nếu có xoá thật, False nếu mã không nằm trong watchlist."""
        if self.get(ticker) is None:
            return False
        self._conn.execute("DELETE FROM watchlist WHERE ticker = ?", [ticker])
        return True

    # ── Private ───────────────────────────────────────────────

    def _next_id(self) -> int:
        return self._conn.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM watchlist"
        ).fetchone()[0]
