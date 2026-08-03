"""
GET /api/stock/{ticker}                    — metadata + giá mới nhất
GET /api/stock/{ticker}/prices?from=&to=   — OHLCV cho chart (close RAW)
GET /api/stock/{ticker}/indicators?date=   — 1 row indicator + percentile
GET /api/stock/{ticker}/signal?date=       — signal + score_components nguyên trạng

Route chỉ map service → JSON. Không tính toán ở đây.
"""
from __future__ import annotations

from datetime import date
from typing import Any

import duckdb
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.api.dependencies import get_db
from app.services.stock_service import (
    get_stock_indicators,
    get_stock_prices,
    get_stock_signal,
    get_stock_summary,
)

router = APIRouter(prefix="/stock", tags=["stock"])

# Chặn kéo cả 18 năm lịch sử về trình duyệt trong 1 request.
MAX_PRICE_ROWS = 5000


class PriceOut(BaseModel):
    trade_date: date
    open: float | None
    high: float | None
    low: float | None
    close: float | None       # RAW — dùng cái này để vẽ chart
    adj_close: float | None   # đã điều chỉnh — dùng cho indicator, KHÔNG vẽ chart
    volume: int | None


class LatestPriceOut(PriceOut):
    prev_close: float | None
    change_pct: float | None


class StockOut(BaseModel):
    ticker: str
    market: str | None
    name: str | None
    sector: str | None
    benchmark: str | None
    active: bool
    as_of: date | None
    price: LatestPriceOut | None


class PricesOut(BaseModel):
    ticker: str
    count: int
    start: date | None
    end: date | None
    truncated: bool
    prices: list[PriceOut]


class IndicatorsOut(BaseModel):
    ticker: str
    as_of: date | None
    requested_date: date | None
    indicators: dict[str, Any]
    percentiles: dict[str, int | None]
    warnings: list[str]


class StockSignalOut(BaseModel):
    ticker: str
    as_of: date | None
    requested_date: date | None
    signal: dict[str, Any] | None
    warnings: list[str]


def _require_stock(conn: duckdb.DuckDBPyConnection, ticker: str) -> StockOut:
    summary = get_stock_summary(conn, ticker)
    if summary is None:
        raise HTTPException(
            status_code=404,
            detail=f"Không tìm thấy mã {ticker} trong bảng symbol.",
        )
    return StockOut(
        ticker=summary.ticker,
        market=summary.market,
        name=summary.name,
        sector=summary.sector,
        benchmark=summary.benchmark,
        active=summary.active,
        as_of=summary.as_of,
        price=LatestPriceOut(**summary.price) if summary.price else None,
    )


@router.get("/{ticker}", response_model=StockOut, summary="Metadata + giá mới nhất")
def read_stock(
    ticker: str,
    conn: duckdb.DuckDBPyConnection = Depends(get_db),
) -> StockOut:
    return _require_stock(conn, ticker.upper())


@router.get(
    "/{ticker}/prices",
    response_model=PricesOut,
    summary="OHLCV cho chart — close RAW",
)
def read_stock_prices(
    ticker: str,
    start: date | None = Query(None, alias="from"),
    end: date | None = Query(None, alias="to"),
    conn: duckdb.DuckDBPyConnection = Depends(get_db),
) -> PricesOut:
    ticker = ticker.upper()
    _require_stock(conn, ticker)   # 404 nếu mã không tồn tại

    rows = get_stock_prices(
        conn, ticker, start=start, end=end, limit=MAX_PRICE_ROWS + 1
    )
    truncated = len(rows) > MAX_PRICE_ROWS
    if truncated:
        rows = rows[-MAX_PRICE_ROWS:]

    return PricesOut(
        ticker=ticker,
        count=len(rows),
        start=rows[0]["trade_date"] if rows else None,
        end=rows[-1]["trade_date"] if rows else None,
        truncated=truncated,
        prices=[PriceOut(**r) for r in rows],
    )


@router.get(
    "/{ticker}/indicators",
    response_model=IndicatorsOut,
    summary="1 row indicator + percentile cross-sectional",
)
def read_stock_indicators(
    ticker: str,
    as_of: date | None = Query(
        None, alias="date", description="Thiếu thì lấy phiên gần nhất"
    ),
    conn: duckdb.DuckDBPyConnection = Depends(get_db),
) -> IndicatorsOut:
    ticker = ticker.upper()
    _require_stock(conn, ticker)

    result = get_stock_indicators(conn, ticker, as_of=as_of)
    return IndicatorsOut(
        ticker=result.ticker,
        as_of=result.as_of,
        requested_date=result.requested_date,
        indicators=result.indicators,
        percentiles=result.percentiles,
        warnings=result.warnings,
    )


@router.get(
    "/{ticker}/signal",
    response_model=StockSignalOut,
    summary="Signal + score_components pass-through",
)
def read_stock_signal(
    ticker: str,
    as_of: date | None = Query(
        None, alias="date", description="Thiếu thì lấy phiên gần nhất"
    ),
    conn: duckdb.DuckDBPyConnection = Depends(get_db),
) -> StockSignalOut:
    ticker = ticker.upper()
    _require_stock(conn, ticker)

    result = get_stock_signal(conn, ticker, as_of=as_of)
    return StockSignalOut(
        ticker=result.ticker,
        as_of=result.as_of,
        requested_date=result.requested_date,
        signal=result.signal,
        warnings=result.warnings,
    )
