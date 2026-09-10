"""
Service mỏng cho market_config — expose risk-free rate / benchmark / currency /
scoring_variant / liquidity_threshold cho serving layer.

Repository pattern: route KHÔNG query DuckDB trực tiếp, đi qua đây.
"""
from __future__ import annotations

from dataclasses import dataclass

import duckdb

from app.storage.repositories.market_config_repo import MarketConfigRepository


@dataclass
class MarketInfo:
    market: str
    currency: str | None
    benchmark: str | None
    scoring_variant: str | None
    liquidity_threshold: float | None
    risk_free_rate: float


def list_markets(conn: duckdb.DuckDBPyConnection) -> list[MarketInfo]:
    """Trả về config của mọi thị trường, sắp xếp theo tên market."""
    configs = MarketConfigRepository(conn).get_all()
    return [
        MarketInfo(
            market=cfg.market,
            currency=cfg.currency,
            benchmark=cfg.benchmark,
            scoring_variant=cfg.scoring_variant,
            liquidity_threshold=cfg.liquidity_threshold,
            risk_free_rate=cfg.risk_free_rate,
        )
        for cfg in sorted(configs.values(), key=lambda c: c.market)
    ]
