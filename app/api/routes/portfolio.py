"""
GET  /api/portfolio             — snapshot danh mục, tách core/sleeve
POST /api/portfolio/positions   — mở 1 vị thế mới (giá VND THẬT)

Route chỉ map service → JSON. Không tính toán, không validate nghiệp vụ ở đây —
validate nằm trong service để script CLI và UI dùng chung một luật.
"""
from __future__ import annotations

from datetime import date

import duckdb
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.dependencies import get_db, get_db_write
from app.services.portfolio_service import (
    BucketTotals,
    PortfolioError,
    PortfolioSnapshot,
    PositionView,
    create_position,
    get_portfolio_snapshot,
)

router = APIRouter(prefix="/portfolio", tags=["portfolio"])


class PositionOut(BaseModel):
    id: int
    ticker: str
    market: str | None
    bucket: str
    strategy_type: str | None
    status: str | None
    entry_date: date | None
    entry_price: float | None
    quantity: int | None
    stop_loss: float | None
    target_price: float | None
    exit_date: date | None
    exit_price: float | None
    notes: str | None
    last_close: float | None
    last_price_date: date | None
    market_value: float | None
    cost_basis: float | None
    unrealized_pnl: float | None
    unrealized_pnl_pct: float | None
    realized_pnl: float | None
    holding_days: int | None
    # Sleeve giữ quá SLEEVE_HOLDING_ALARM_DAYS mà chưa thoát → "bag, không phải swing".
    # Tính ở backend để FE không phải giữ ngưỡng nghiệp vụ.
    holding_period_alarm: bool


class BucketTotalsOut(BaseModel):
    bucket: str
    position_count: int
    open_count: int
    market_value: float
    cost_basis: float
    unrealized_pnl: float
    realized_pnl: float


class SleeveOut(BaseModel):
    sleeve_mv: float            # exposure → cap_pct
    sleeve_cost_basis: float    # funding  → entitlement_breach
    total_mv: float
    cap_pct: float | None
    cap_status: str
    entitlement: float | None
    entitlement_breach: bool | None
    entitlement_headroom: float | None
    entitlement_sources: dict[str, float]


class SchemaOut(BaseModel):
    bucket_column: bool
    sleeve_ledger: bool
    reclassification_log: bool
    migration_pending: bool
    notes: list[str]


class PortfolioOut(BaseModel):
    as_of: date | None
    markets: list[str]
    positions: list[PositionOut]
    totals: BucketTotalsOut
    buckets: dict[str, BucketTotalsOut]
    sleeve: SleeveOut
    schema_status: SchemaOut
    warnings: list[str]


def _position_out(v: PositionView) -> PositionOut:
    p = v.position
    return PositionOut(
        id=p.id,
        ticker=p.ticker,
        market=p.market,
        bucket=p.bucket,
        strategy_type=p.strategy_type,
        status=p.status,
        entry_date=p.entry_date,
        entry_price=p.entry_price,
        quantity=p.quantity,
        stop_loss=p.stop_loss,
        target_price=p.target_price,
        exit_date=p.exit_date,
        exit_price=p.exit_price,
        notes=p.notes,
        last_close=p.last_close,
        last_price_date=p.last_price_date,
        market_value=v.market_value,
        cost_basis=v.cost_basis,
        unrealized_pnl=v.unrealized_pnl,
        unrealized_pnl_pct=v.unrealized_pnl_pct,
        realized_pnl=v.realized_pnl,
        holding_days=v.holding_days,
        holding_period_alarm=v.holding_period_alarm,
    )


def _totals_out(t: BucketTotals) -> BucketTotalsOut:
    return BucketTotalsOut(**t.__dict__)


def _snapshot_out(s: PortfolioSnapshot) -> PortfolioOut:
    return PortfolioOut(
        as_of=s.as_of,
        markets=s.markets,
        positions=[_position_out(v) for v in s.positions],
        totals=_totals_out(s.totals),
        buckets={k: _totals_out(v) for k, v in s.buckets.items()},
        sleeve=SleeveOut(**s.sleeve.__dict__),
        schema_status=SchemaOut(**s.schema.__dict__),
        warnings=s.warnings,
    )


class PositionCreateIn(BaseModel):
    ticker: str = Field(..., min_length=1, max_length=20)
    quantity: int = Field(..., gt=0, description="Số cổ phiếu")
    entry_price: float = Field(
        ...,
        gt=0,
        description=(
            "Giá vốn — VND THẬT, đúng con số ở broker (68000). KHÔNG nhập theo "
            "nghìn-VND (68): convention đó chỉ tồn tại trong price_daily."
        ),
    )
    bucket: str = Field("core", description="core | sleeve")
    entry_date: date | None = Field(None, description="Thiếu thì lấy hôm nay")
    strategy_type: str | None = Field(None, max_length=20, description="swing | position")
    stop_loss: float | None = Field(None, gt=0)
    target_price: float | None = Field(None, gt=0)
    notes: str | None = Field(None, max_length=500)


@router.get("", response_model=PortfolioOut, summary="Snapshot danh mục core/sleeve")
def read_portfolio(conn: duckdb.DuckDBPyConnection = Depends(get_db)) -> PortfolioOut:
    return _snapshot_out(get_portfolio_snapshot(conn))


@router.post(
    "/positions",
    response_model=PortfolioOut,
    status_code=201,
    summary="Mở vị thế mới (giá VND thật)",
)
def create_portfolio_position(
    payload: PositionCreateIn,
    conn: duckdb.DuckDBPyConnection = Depends(get_db_write),
) -> PortfolioOut:
    try:
        create_position(
            conn,
            ticker=payload.ticker,
            quantity=payload.quantity,
            entry_price=payload.entry_price,
            bucket=payload.bucket,
            entry_date=payload.entry_date,
            strategy_type=payload.strategy_type,
            stop_loss=payload.stop_loss,
            target_price=payload.target_price,
            notes=payload.notes,
        )
    except PortfolioError as e:
        raise HTTPException(status_code=e.status_code, detail=str(e)) from e
    # Trả nguyên snapshot mới: thêm 1 vị thế sleeve có thể đẩy cap qua 10%/15%,
    # FE phải thấy ngay cảnh báo đó chứ không phải đợi lần load sau.
    return _snapshot_out(get_portfolio_snapshot(conn))
