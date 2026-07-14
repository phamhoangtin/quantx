"""
Repository cho bảng market_config.
"""
from __future__ import annotations

from dataclasses import dataclass

import duckdb


@dataclass
class MarketConfig:
    market: str
    benchmark: str | None
    risk_free_rate: float
    currency: str | None
    scoring_variant: str | None             # 'income' | 'growth'
    liquidity_threshold: float | None       # avg_value_20d threshold


class MarketConfigRepository:

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self._conn = conn

    def get(self, market: str) -> MarketConfig | None:
        row = self._conn.execute(
            """
            SELECT market, benchmark, risk_free_rate, currency,
                   scoring_variant, liquidity_threshold
            FROM market_config
            WHERE market = ?
            """,
            [market],
        ).fetchone()
        if not row:
            return None
        return MarketConfig(
            market=row[0],
            benchmark=row[1],
            risk_free_rate=float(row[2]) if row[2] is not None else 0.0,
            currency=row[3],
            scoring_variant=row[4],
            liquidity_threshold=float(row[5]) if row[5] is not None else None,
        )

    def get_all(self) -> dict[str, MarketConfig]:
        rows = self._conn.execute(
            """
            SELECT market, benchmark, risk_free_rate, currency,
                   scoring_variant, liquidity_threshold
            FROM market_config
            """
        ).fetchall()
        return {
            row[0]: MarketConfig(
                market=row[0],
                benchmark=row[1],
                risk_free_rate=float(row[2]) if row[2] is not None else 0.0,
                currency=row[3],
                scoring_variant=row[4],
                liquidity_threshold=float(row[5]) if row[5] is not None else None,
            )
            for row in rows
        }
