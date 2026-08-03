"""
Backtest service — ĐỌC `backtest_run` cho serving layer.

KHÔNG chạy backtest ở đây. Harness thật là `app/backtesting/validation.py` chạy
qua `scripts/run_validation.py`; service này chỉ đọc kết quả đã persist.

Hai việc duy nhất service làm ngoài đọc thuần:
  1. Bóc vài khoá quen thuộc trong `params` JSON lên cấp 1 (arm, horizon_days,
     commission_bps, cohort_size...) để FE dựng bảng A/B mà không phải tự đào JSON.
  2. `excess_vs_benchmark = total_return - benchmark_ret` — phép trừ, không phải
     chỉ số mới. Cả hai vế đã cùng đơn vị % do harness ghi.

`params.tickers` bị LOẠI ở endpoint danh sách: 1 row arm (b) chứa 842 mã, trả
kèm là biến bảng tóm tắt thành payload vài trăm KB. Muốn xem thì gọi chi tiết.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

import duckdb

from app.core.logging import logger
from app.storage.repositories.backtest_repo import BacktestRepository

# Khoá trong `params` được bóc lên cấp 1 cho bảng A/B.
SUMMARY_PARAM_KEYS = (
    "arm",
    "horizon_days",
    "realized_horizon",
    "commission_bps",
    "as_of",
    "benchmark",
    "benchmark_ret",
    "cohort_size",
    "n_dropped",
    "engine",
    "monotonic_increasing",
    "top_minus_bottom",
)


@dataclass
class BacktestRunSummary:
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
    excess_vs_benchmark: float | None
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class BacktestRuns:
    count: int
    latest_run_at: datetime | None
    runs: list[BacktestRunSummary] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _f(value: Any) -> float | None:
    """Decimal/NaN/None → float/None (DuckDB trả Decimal cho cột DECIMAL)."""
    if value is None:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return None if out != out else out   # NaN từ pandas → None


def _as_dict(params: Any) -> dict[str, Any]:
    if isinstance(params, dict):
        return params
    if isinstance(params, str) and params:
        return json.loads(params)
    return {}


def _excess(total_return: float | None, params: dict[str, Any]) -> float | None:
    bench = params.get("benchmark_ret")
    if total_return is None or bench is None:
        return None
    return total_return - float(bench)


def get_backtest_runs(
    conn: duckdb.DuckDBPyConnection,
    market: str | None = None,
    strategy_name: str | None = None,
    limit: int = 50,
) -> BacktestRuns:
    """Danh sách run mới nhất, đã bóc params tóm tắt và bỏ `tickers`."""
    df = BacktestRepository(conn).get_latest(
        strategy_name=strategy_name, market=market, limit=limit
    )

    if df.empty:
        logger.warning(
            f"[backtest] chưa có run nào (market={market}, strategy={strategy_name})"
        )
        return BacktestRuns(
            count=0,
            latest_run_at=None,
            runs=[],
            warnings=[
                "Chưa có kết quả backtest trong DB — cần chạy scripts/run_validation.py."
            ],
        )

    runs: list[BacktestRunSummary] = []
    for row in df.to_dict("records"):
        params = _as_dict(row.get("params"))
        summary_params: dict[str, Any] = {
            k: params[k] for k in SUMMARY_PARAM_KEYS if k in params
        }
        # fwd_stats nhỏ (8 số) nhưng là thứ đáng đọc nhất của mỗi arm — giữ lại.
        if "fwd_stats" in params:
            summary_params["fwd_stats"] = params["fwd_stats"]

        total_return = _f(row.get("total_return"))
        runs.append(
            BacktestRunSummary(
                id=int(row["id"]),
                run_at=row.get("run_at"),
                strategy_name=row.get("strategy_name"),
                market=row.get("market"),
                start_date=row.get("start_date"),
                end_date=row.get("end_date"),
                total_return=total_return,
                cagr=_f(row.get("cagr")),
                sharpe_ratio=_f(row.get("sharpe_ratio")),
                sortino_ratio=_f(row.get("sortino_ratio")),
                max_drawdown=_f(row.get("max_drawdown")),
                win_rate=_f(row.get("win_rate")),
                total_trades=(
                    int(row["total_trades"])
                    if row.get("total_trades") is not None
                    else None
                ),
                excess_vs_benchmark=_excess(total_return, params),
                params=summary_params,
            )
        )

    logger.info(
        f"[backtest] {len(runs)} run (market={market}, strategy={strategy_name})"
    )
    return BacktestRuns(
        count=len(runs),
        latest_run_at=max((r.run_at for r in runs if r.run_at), default=None),
        runs=runs,
    )


def get_backtest_run_detail(
    conn: duckdb.DuckDBPyConnection, run_id: int
) -> dict[str, Any] | None:
    """1 run đầy đủ: equity_curve + params nguyên trạng (kể cả `tickers`)."""
    row = BacktestRepository(conn).get_by_id(run_id)
    if row is None:
        return None

    params = _as_dict(row.get("params"))
    row["params"] = params
    for key in (
        "total_return", "cagr", "sharpe_ratio", "sortino_ratio",
        "max_drawdown", "win_rate", "initial_capital",
    ):
        row[key] = _f(row.get(key))
    row["excess_vs_benchmark"] = _excess(row.get("total_return"), params)
    return row
