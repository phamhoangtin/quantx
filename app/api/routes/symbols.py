"""
GET /api/symbols?q=&market=&limit=   — tìm mã cho ô đổi ticker (command palette).

Chỉ trả metadata từ bảng `symbol` (ticker/tên/sàn/ngành) — KHÔNG kèm giá hay
điểm. Palette gõ tới đâu gọi tới đó, nhét giá vào đây là bắt mỗi phím gõ phải
quét `price_daily` 3,45 triệu dòng.
"""
from __future__ import annotations

import duckdb
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.api.dependencies import get_db
from app.storage.repositories.symbol_repo import SymbolRepository

router = APIRouter(prefix="/symbols", tags=["symbols"])

MAX_LIMIT = 50


class SymbolOut(BaseModel):
    ticker: str
    market: str | None
    name: str | None
    sector: str | None


class SymbolSearchOut(BaseModel):
    query: str | None
    count: int
    symbols: list[SymbolOut]


@router.get("", response_model=SymbolSearchOut, summary="Tìm mã theo ticker/tên")
def search_symbols(
    q: str | None = Query(None, description="Từ khoá — trống thì trả đầu bảng chữ cái"),
    market: str | None = Query(None, description="Lọc theo sàn: VN | US | HK | SG | JP"),
    limit: int = Query(20, ge=1, le=MAX_LIMIT),
    conn: duckdb.DuckDBPyConnection = Depends(get_db),
) -> SymbolSearchOut:
    symbols = SymbolRepository(conn).search(q, market=market, limit=limit)
    return SymbolSearchOut(
        query=q,
        count=len(symbols),
        symbols=[
            SymbolOut(ticker=s.ticker, market=s.market, name=s.name, sector=s.sector)
            for s in symbols
        ],
    )
