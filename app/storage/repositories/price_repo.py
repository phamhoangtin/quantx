"""
Repository cho bảng price_daily.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import duckdb
import pandas as pd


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
