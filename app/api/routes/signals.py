"""
GET /api/signals/today — danh sách tín hiệu của ngày mới nhất.

Route chỉ map service → JSON. Không tính toán ở đây.
"""
from __future__ import annotations

from datetime import date
from typing import Any

import duckdb
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.api.dependencies import get_db
from app.services.signal_service import get_today_signals

router = APIRouter(prefix="/signals", tags=["signals"])


class SignalOut(BaseModel):
    ticker: str
    name: str | None
    market: str | None
    signal_date: date
    swing_score: float | None
    position_score: float | None
    composite_score: float | None
    recommendation: str | None
    # Pass-through nguyên trạng từ signal_daily.score_components — KHÔNG reshape.
    score_components: dict[str, Any]
    llm_explanation: str | None
    # Giá RAW tại CHÍNH signal_date (không phải giá mới nhất) + % đổi so với
    # phiên liền trước. Null nếu phiên đó không có giá.
    close: float | None
    prev_close: float | None
    change_pct: float | None
    price_date: date | None


class TodaySignalsOut(BaseModel):
    as_of: date | None            # ngày dữ liệu thực sự dùng
    requested_date: date | None   # ngày caller yêu cầu (None = mới nhất)
    market: str | None
    recommendations: list[str]
    count: int
    signals: list[SignalOut]
    warnings: list[str]


def _parse_recommendations(rec: str | None) -> list[str] | None:
    """`rec=BUY,WATCH` → ['BUY','WATCH']. None/rỗng → None (dùng mặc định)."""
    if rec is None:
        return None
    values = [r.strip().upper() for r in rec.split(",") if r.strip()]
    return values or None


@router.get(
    "/today",
    response_model=TodaySignalsOut,
    summary="Tín hiệu ngày mới nhất (BUY/WATCH mặc định)",
)
def read_today_signals(
    market: str | None = Query(None, description="VN | US | HK | SG | JP"),
    rec: str | None = Query(
        None, description="Danh sách recommendation, phân tách bằng dấu phẩy"
    ),
    signal_date: date | None = Query(
        None, alias="date", description="Ngày cụ thể; thiếu thì lấy phiên gần nhất"
    ),
    conn: duckdb.DuckDBPyConnection = Depends(get_db),
) -> TodaySignalsOut:
    result = get_today_signals(
        conn,
        market=market,
        recommendations=_parse_recommendations(rec),
        signal_date=signal_date,
    )
    return TodaySignalsOut(
        as_of=result.as_of,
        requested_date=result.requested_date,
        market=result.market,
        recommendations=result.recommendations,
        count=len(result.signals),
        signals=[SignalOut(**s) for s in result.signals],
        warnings=result.warnings,
    )
