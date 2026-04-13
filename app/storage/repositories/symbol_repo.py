"""
Repository cho bảng symbol.
Tất cả query liên quan đến symbol đi qua đây — không query trực tiếp trong service/UI.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

import duckdb

from app.core.constants import Market


@dataclass
class Symbol:
    ticker: str
    market: str
    name: str | None = None
    sector: str | None = None
    benchmark: str | None = None
    active: bool = True


class SymbolRepository:

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self._conn = conn

    # ── Write ─────────────────────────────────────────────────

    def upsert(self, symbol: Symbol) -> None:
        self._conn.execute("""
            INSERT INTO symbol (ticker, market, name, sector, benchmark, active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, now())
            ON CONFLICT (ticker) DO UPDATE SET
                name      = excluded.name,
                sector    = excluded.sector,
                benchmark = excluded.benchmark,
                active    = excluded.active
        """, [
            symbol.ticker, symbol.market, symbol.name,
            symbol.sector, symbol.benchmark, symbol.active,
        ])

    def upsert_many(self, symbols: list[Symbol]) -> int:
        for s in symbols:
            self.upsert(s)
        return len(symbols)

    def deactivate(self, ticker: str) -> None:
        self._conn.execute(
            "UPDATE symbol SET active = false WHERE ticker = ?", [ticker]
        )

    # ── Read ──────────────────────────────────────────────────

    def get(self, ticker: str) -> Symbol | None:
        row = self._conn.execute(
            "SELECT ticker, market, name, sector, benchmark, active "
            "FROM symbol WHERE ticker = ?",
            [ticker],
        ).fetchone()
        return Symbol(*row) if row else None

    def get_all_active(self, market: str | None = None) -> list[Symbol]:
        if market:
            rows = self._conn.execute(
                "SELECT ticker, market, name, sector, benchmark, active "
                "FROM symbol WHERE active = true AND market = ? ORDER BY ticker",
                [market],
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT ticker, market, name, sector, benchmark, active "
                "FROM symbol WHERE active = true ORDER BY market, ticker"
            ).fetchall()
        return [Symbol(*r) for r in rows]

    def get_tickers(self, market: str | None = None) -> list[str]:
        return [s.ticker for s in self.get_all_active(market)]

    def count(self, market: str | None = None) -> int:
        if market:
            return self._conn.execute(
                "SELECT COUNT(*) FROM symbol WHERE active = true AND market = ?",
                [market],
            ).fetchone()[0]
        return self._conn.execute(
            "SELECT COUNT(*) FROM symbol WHERE active = true"
        ).fetchone()[0]
