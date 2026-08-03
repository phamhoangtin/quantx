"""
GET    /api/watchlist            — danh sách mã user theo dõi + gợi ý từ cohort BUY/WATCH
POST   /api/watchlist            — thêm mã (idempotent theo ticker)
DELETE /api/watchlist/{ticker}   — bỏ theo dõi

Route chỉ map service → JSON. `items` (user chọn) và `suggestions` (scorer gợi ý)
là hai danh sách riêng — xem docstring `watchlist_service` về lý do không trộn.
"""
from __future__ import annotations

from datetime import date

import duckdb
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.api.dependencies import get_db, get_db_write
from app.services.watchlist_service import (
    WatchlistError,
    add_to_watchlist,
    get_watchlist,
    remove_from_watchlist,
)

router = APIRouter(prefix="/watchlist", tags=["watchlist"])


class WatchlistItemOut(BaseModel):
    id: int
    ticker: str
    name: str | None
    market: str | None
    added_date: date | None
    note: str | None
    target_price: float | None          # VND thật (user nhập)
    close: float | None                 # VND (đã chuẩn hoá từ nghìn-VND)
    prev_close: float | None
    change_pct: float | None
    price_date: date | None
    signal_date: date | None
    composite_score: float | None
    recommendation: str | None
    distance_to_target_pct: float | None


class SuggestionOut(BaseModel):
    ticker: str
    name: str | None
    market: str | None
    composite_score: float | None
    recommendation: str | None
    signal_date: date | None
    close: float | None
    change_pct: float | None


class WatchlistOut(BaseModel):
    # Hai mốc ngày KHÁC NHAU: giá chạy tới hôm qua, signal freeze @2026-05-07.
    # FE phải hiện cả hai, ghi rõ mốc nào của cái gì.
    as_of_price: date | None
    as_of_signal: date | None
    count: int
    items: list[WatchlistItemOut]
    suggestions: list[SuggestionOut]
    warnings: list[str]


class WatchlistAddIn(BaseModel):
    ticker: str = Field(..., min_length=1, max_length=20)
    target_price: float | None = Field(
        None,
        gt=0,
        description="VND THẬT — đúng con số ở broker (68000), không phải nghìn-VND (68).",
    )
    note: str | None = Field(None, max_length=500)


def _view_out(view) -> WatchlistOut:
    return WatchlistOut(
        as_of_price=view.as_of_price,
        as_of_signal=view.as_of_signal,
        count=len(view.items),
        items=[WatchlistItemOut(**i.__dict__) for i in view.items],
        suggestions=[SuggestionOut(**s.__dict__) for s in view.suggestions],
        warnings=view.warnings,
    )


@router.get("", response_model=WatchlistOut, summary="Danh sách theo dõi + gợi ý")
def read_watchlist(
    market: str | None = Query(None, description="Lọc gợi ý theo sàn"),
    suggestions: int = Query(10, ge=0, le=50, description="Số gợi ý tối đa"),
    conn: duckdb.DuckDBPyConnection = Depends(get_db),
) -> WatchlistOut:
    return _view_out(get_watchlist(conn, market=market, suggestion_limit=suggestions))


@router.post("", response_model=WatchlistOut, status_code=201, summary="Thêm mã")
def create_watchlist_item(
    payload: WatchlistAddIn,
    conn: duckdb.DuckDBPyConnection = Depends(get_db_write),
) -> WatchlistOut:
    try:
        add_to_watchlist(
            conn,
            ticker=payload.ticker,
            target_price=payload.target_price,
            note=payload.note,
        )
    except WatchlistError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e)) from e
    return _view_out(get_watchlist(conn))


@router.delete("/{ticker}", response_model=WatchlistOut, summary="Bỏ theo dõi")
def delete_watchlist_item(
    ticker: str,
    conn: duckdb.DuckDBPyConnection = Depends(get_db_write),
) -> WatchlistOut:
    try:
        remove_from_watchlist(conn, ticker)
    except WatchlistError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e)) from e
    return _view_out(get_watchlist(conn))
