"""
Report builder — map BasketResult + forward-return stats sang:
    - BacktestRun (1 row bảng backtest_run để persist)
    - summary dict (human-facing, hiển thị CLI/UI, superset của backtest_run)
"""
from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd

from app.backtesting.engine import BasketResult
from app.storage.repositories.backtest_repo import BacktestRun


def build_run_payload(
    *,
    strategy_name: str,
    market: str,
    as_of: date,
    end_date: date,
    params: dict[str, Any],
    basket: BasketResult,
    fwd_stats: dict,
    initial_capital: float,
) -> BacktestRun:
    """Dựng 1 BacktestRun từ kết quả 1 arm × horizon × commission."""
    equity_curve = [
        {"date": idx.date().isoformat() if hasattr(idx, "date") else str(idx),
         "value": float(val)}
        for idx, val in basket.equity_curve.items()
        if pd.notna(val)
    ]
    stats = basket.stats or {}

    return BacktestRun(
        strategy_name=strategy_name,
        market=market,
        start_date=as_of,
        end_date=end_date,
        initial_capital=float(initial_capital),
        params=params,
        total_return=stats.get("total_return"),
        cagr=stats.get("cagr"),
        sharpe_ratio=stats.get("sharpe"),
        sortino_ratio=stats.get("sortino"),
        max_drawdown=stats.get("max_drawdown"),
        win_rate=fwd_stats.get("pct_positive"),
        total_trades=basket.n_assets,
        equity_curve=equity_curve,
    )


def build_summary_row(
    *,
    arm: str,
    horizon: int,
    commission_bps: float,
    basket: BasketResult,
    fwd_stats: dict,
    benchmark_return: float | None,
    extra: dict | None = None,
) -> dict:
    """1 dòng bảng A/B human-facing (per arm × horizon × commission)."""
    stats = basket.stats or {}
    row = {
        "arm": arm,
        "horizon": horizon,
        "commission_bps": commission_bps,
        "cohort_size": basket.n_assets,
        "n_dropped": basket.n_dropped,
        "realized_horizon": basket.realized_horizon,
        "engine": basket.engine,
        "mean_fwd_ret": fwd_stats.get("mean"),
        "median_fwd_ret": fwd_stats.get("median"),
        "pct_positive": fwd_stats.get("pct_positive"),
        "hit_rate_vs_bench": fwd_stats.get("hit_rate_vs_bench"),
        "benchmark_ret": benchmark_return,
        "total_return": stats.get("total_return"),
        "excess_ret": (
            None if (stats.get("total_return") is None or benchmark_return is None)
            else round(stats["total_return"] - benchmark_return, 4)
        ),
        "sharpe": stats.get("sharpe"),
        "max_drawdown": stats.get("max_drawdown"),
    }
    if extra:
        row.update(extra)
    return row
