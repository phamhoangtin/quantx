"""
GET /api/markets   — config từng thị trường (currency, benchmark, scoring variant,
                     liquidity threshold, risk-free rate).

Frontend dùng `currency` để format tiền theo đúng sàn (VN → nghìn đ, US → $, ...).
"""
from __future__ import annotations

import duckdb
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.dependencies import get_db
from app.services.market_config_service import list_markets

router = APIRouter(prefix="/markets", tags=["markets"])


class MarketOut(BaseModel):
    market: str
    currency: str | None
    benchmark: str | None
    scoring_variant: str | None
    liquidity_threshold: float | None
    risk_free_rate: float


class MarketsOut(BaseModel):
    count: int
    markets: list[MarketOut]


@router.get("", response_model=MarketsOut, summary="Config mọi thị trường")
def get_markets(
    conn: duckdb.DuckDBPyConnection = Depends(get_db),
) -> MarketsOut:
    infos = list_markets(conn)
    return MarketsOut(
        count=len(infos),
        markets=[
            MarketOut(
                market=i.market,
                currency=i.currency,
                benchmark=i.benchmark,
                scoring_variant=i.scoring_variant,
                liquidity_threshold=i.liquidity_threshold,
                risk_free_rate=i.risk_free_rate,
            )
            for i in infos
        ],
    )
