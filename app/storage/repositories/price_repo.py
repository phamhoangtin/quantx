"""
Repository cho bảng price_daily.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import duckdb
import pandas as pd


def _f(value: Any) -> float | None:
    """Decimal/None → float/None (DuckDB trả Decimal cho cột DECIMAL)."""
    return None if value is None else float(value)


@dataclass
class PriceRow:
    ticker: str
    trade_date: date
    open: float
    high: float
    low: float
    close: float
    adj_close: float
    volume: int
    source: str = "unknown"


class PriceRepository:

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self._conn = conn

    # ── Write ─────────────────────────────────────────────────

    def upsert_df(self, df: pd.DataFrame, ticker: str, source: str) -> int:
        """
        Upsert DataFrame vào price_daily. Idempotent.

        Args:
            df: DataFrame với columns: trade_date, open, high, low, close, adj_close, volume
            ticker: mã chứng khoán
            source: 'vnstock' | 'moomoo' | 'yfinance'

        Returns:
            Số rows được insert (không tính update)
        """
        df = df.copy()
        df["ticker"] = ticker
        df["source"] = source

        before = self._count(ticker)

        self._conn.execute("""
            INSERT INTO price_daily
                (id, ticker, trade_date, open, high, low, close, adj_close, volume, source)
            SELECT
                (SELECT COALESCE(MAX(id), 0) FROM price_daily) + ROW_NUMBER() OVER () AS id,
                ticker, trade_date, open, high, low, close, adj_close, volume, source
            FROM df
            ON CONFLICT (ticker, trade_date) DO UPDATE SET
                open      = excluded.open,
                high      = excluded.high,
                low       = excluded.low,
                close     = excluded.close,
                adj_close = excluded.adj_close,
                volume    = excluded.volume,
                source    = excluded.source
        """)

        after = self._count(ticker)
        return after - before

    def upsert_df_simple(self, df: pd.DataFrame, ticker: str, source: str) -> int:
        """
        Phiên bản đơn giản hơn dùng INSERT OR REPLACE.
        Dùng khi sequence chưa được setup.
        """
        df = df.copy()
        df["ticker"] = ticker
        df["source"] = source
        inserted = 0

        for _, row in df.iterrows():
            existing = self._conn.execute(
                "SELECT id FROM price_daily WHERE ticker = ? AND trade_date = ?",
                [ticker, str(row["trade_date"])],
            ).fetchone()

            if existing:
                self._conn.execute("""
                    UPDATE price_daily
                    SET open=?, high=?, low=?, close=?, adj_close=?, volume=?, source=?
                    WHERE ticker=? AND trade_date=?
                """, [
                    row["open"], row["high"], row["low"],
                    row["close"], row["adj_close"], row["volume"], source,
                    ticker, str(row["trade_date"]),
                ])
            else:
                row_id = self._next_id()
                self._conn.execute("""
                    INSERT INTO price_daily
                        (id, ticker, trade_date, open, high, low, close, adj_close, volume, source)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, [
                    row_id, ticker, str(row["trade_date"]),
                    row["open"], row["high"], row["low"],
                    row["close"], row["adj_close"], int(row["volume"]), source,
                ])
                inserted += 1

        return inserted

    # ── Read ──────────────────────────────────────────────────

    def get_df(
        self,
        ticker: str,
        start: str | None = None,
        end: str | None = None,
    ) -> pd.DataFrame:
        """
        Trả về DataFrame OHLCV sorted ascending.
        """
        query = (
            "SELECT trade_date, open, high, low, close, adj_close, volume "
            "FROM price_daily WHERE ticker = ?"
        )
        params: list = [ticker]

        if start:
            query += " AND trade_date >= ?"
            params.append(start)
        if end:
            query += " AND trade_date <= ?"
            params.append(end)

        query += " ORDER BY trade_date ASC"
        return self._conn.execute(query, params).df()

    def get_warmup_start(self, ticker: str, bars: int, before: date | str) -> date | None:
        """
        Ngày giao dịch cách `before` đúng `bars` PHIÊN về trước (không phải ngày lịch).

        Dùng cho warmup của indicator pipeline. Không được thay bằng
        `before - timedelta(days=bars)`: mã thanh khoản thấp trên UPCOM có thể chỉ
        giao dịch vài chục phiên trong 400 ngày lịch, nạp theo ngày lịch sẽ thiếu bar
        cho EMA200/SMA200 → chỉ báo NULL dù DB có thừa lịch sử.

        Trả None nếu mã có ít hơn `bars` phiên trước mốc đó (gọi hàm nên nạp toàn bộ).
        """
        row = self._conn.execute(
            """
            SELECT MIN(trade_date), COUNT(*) FROM (
                SELECT trade_date FROM price_daily
                WHERE ticker = ? AND trade_date <= ?
                ORDER BY trade_date DESC
                LIMIT ?
            )
            """,
            [ticker, str(before), bars],
        ).fetchone()
        if not row or row[0] is None or row[1] < bars:
            return None
        return row[0]

    def get_last_date(self, ticker: str) -> date | None:
        row = self._conn.execute(
            "SELECT MAX(trade_date) FROM price_daily WHERE ticker = ?", [ticker]
        ).fetchone()
        return row[0] if row and row[0] else None

    def get_latest_close(self, ticker: str) -> float | None:
        row = self._conn.execute(
            "SELECT adj_close FROM price_daily WHERE ticker = ? "
            "ORDER BY trade_date DESC LIMIT 1",
            [ticker],
        ).fetchone()
        return float(row[0]) if row else None

    def count_rows(self, ticker: str) -> int:
        return self._count(ticker)

    # ── Read cho serving layer (FastAPI) ──────────────────────

    def get_ohlcv(
        self,
        ticker: str,
        start: date | None = None,
        end: date | None = None,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """
        OHLCV cho chart — trả `close` RAW (không adjusted), theo AGENTS.md:
        chart hiển thị OHLC raw, `adj_close` chỉ dùng cho indicator.
        `adj_close` vẫn trả kèm để caller đối chiếu, nhưng chart phải vẽ `close`.

        Sắp xếp tăng dần theo ngày. `limit` cắt từ ĐUÔI (phiên mới nhất).
        """
        predicates = ["ticker = ?"]
        params: list[Any] = [ticker]
        if start is not None:
            predicates.append("trade_date >= ?")
            params.append(start)
        if end is not None:
            predicates.append("trade_date <= ?")
            params.append(end)

        where_clause = " AND ".join(predicates)
        if limit is not None:
            sql = f"""
                SELECT * FROM (
                    SELECT trade_date, open, high, low, close, adj_close, volume
                    FROM price_daily
                    WHERE {where_clause}
                    ORDER BY trade_date DESC
                    LIMIT {int(limit)}
                ) ORDER BY trade_date ASC
            """
        else:
            sql = f"""
                SELECT trade_date, open, high, low, close, adj_close, volume
                FROM price_daily
                WHERE {where_clause}
                ORDER BY trade_date ASC
            """

        rows = self._conn.execute(sql, params).fetchall()
        return [
            {
                "trade_date": r[0],
                "open": _f(r[1]),
                "high": _f(r[2]),
                "low": _f(r[3]),
                "close": _f(r[4]),
                "adj_close": _f(r[5]),
                "volume": int(r[6]) if r[6] is not None else None,
            }
            for r in rows
        ]

    def get_latest_row(self, ticker: str) -> dict[str, Any] | None:
        """Phiên mới nhất của ticker + % thay đổi so với phiên liền trước."""
        rows = self._conn.execute(
            """
            SELECT trade_date, open, high, low, close, adj_close, volume
            FROM price_daily
            WHERE ticker = ?
            ORDER BY trade_date DESC LIMIT 2
            """,
            [ticker],
        ).fetchall()
        if not rows:
            return None

        latest = rows[0]
        prev_close = _f(rows[1][4]) if len(rows) > 1 else None
        close = _f(latest[4])
        change_pct = (
            (close - prev_close) / prev_close
            if close is not None and prev_close not in (None, 0)
            else None
        )
        return {
            "trade_date": latest[0],
            "open": _f(latest[1]),
            "high": _f(latest[2]),
            "low": _f(latest[3]),
            "close": close,
            "adj_close": _f(latest[5]),
            "volume": int(latest[6]) if latest[6] is not None else None,
            "prev_close": prev_close,
            "change_pct": change_pct,
        }

    # ── Private ───────────────────────────────────────────────

    def _count(self, ticker: str) -> int:
        return self._conn.execute(
            "SELECT COUNT(*) FROM price_daily WHERE ticker = ?", [ticker]
        ).fetchone()[0]

    def _next_id(self) -> int:
        row = self._conn.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM price_daily"
        ).fetchone()
        return row[0]
