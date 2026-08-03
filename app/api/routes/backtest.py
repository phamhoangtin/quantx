"""
GET /api/backtest/runs            — danh sách run A/B (không kèm `tickers`)
GET /api/backtest/runs/{run_id}   — 1 run đầy đủ: equity_curve + params nguyên trạng

Route chỉ map service → JSON. Không tính toán, KHÔNG chạy backtest ở đây —
harness chạy qua `scripts/run_validation.py`.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

import duckdb
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.api.dependencies import get_db
from app.services.backtest_service import get_backtest_run_detail, get_backtest_runs

router = APIRouter(prefix="/backtest", tags=["backtest"])


class BacktestRunOut(BaseModel):
    id: int
    run_at: datetime | None
    strategy_name: str | None
    market: str | None
    start_date: date | None
    end_date: date | None
    total_return: float | None
    cagr: float | None
    sharpe_ratio: float | None
    sortino_ratio: float | None
    max_drawdown: float | None
    win_rate: float | None
    total_trades: int | None
    # total_return - params.benchmark_ret. None khi run không ghi benchmark_ret.
    excess_vs_benchmark: float | None
    params: dict[str, Any]


class BacktestRunsOut(BaseModel):
    count: int
    latest_run_at: datetime | None
    runs: list[BacktestRunOut]
    warnings: list[str]


class BacktestRunDetailOut(BacktestRunOut):
    initial_capital: float | None
    equity_curve: list[dict[str, Any]]


@router.get("/runs", response_model=BacktestRunsOut, summary="Danh sách run A/B")
def read_backtest_runs(
    market: str | None = Query(None, description="VN | US | HK | SG | JP"),
    strategy: str | None = Query(
        None, description="Lọc theo strategy_name, vd 'AB:score_decile'"
    ),
    limit: int = Query(50, ge=1, le=200),
    conn: duckdb.DuckDBPyConnection = Depends(get_db),
) -> BacktestRunsOut:
    result = get_backtest_runs(
        conn, market=market, strategy_name=strategy, limit=limit
    )
    return BacktestRunsOut(
        count=result.count,
        latest_run_at=result.latest_run_at,
        runs=[BacktestRunOut(**r.__dict__) for r in result.runs],
        warnings=result.warnings,
    )


@router.get(
    "/runs/{run_id}",
    response_model=BacktestRunDetailOut,
    summary="1 run đầy đủ + equity curve",
)
def read_backtest_run(
    run_id: int,
    conn: duckdb.DuckDBPyConnection = Depends(get_db),
) -> BacktestRunDetailOut:
    row = get_backtest_run_detail(conn, run_id)
    if row is None:
        raise HTTPException(
            status_code=404, detail=f"Không có backtest run id={run_id}."
        )
    return BacktestRunDetailOut(**row)
