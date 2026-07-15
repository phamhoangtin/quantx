"""
Repository cho bảng backtest_run.

Lưu kết quả mỗi lần chạy backtest / OOS validation (1 row = 1 arm × horizon × commission).
Mirror conventions của signal_repo: manual id = MAX(id)+1, json.dumps với _json_default.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

import duckdb
import pandas as pd


@dataclass
class BacktestRun:
    strategy_name: str
    market: str
    start_date: date
    end_date: date
    initial_capital: float
    params: dict[str, Any] = field(default_factory=dict)
    total_return: float | None = None      # %
    cagr: float | None = None              # %
    sharpe_ratio: float | None = None
    sortino_ratio: float | None = None
    max_drawdown: float | None = None      # %
    win_rate: float | None = None          # %
    total_trades: int | None = None
    equity_curve: list[dict] = field(default_factory=list)   # [{date, value}, ...]
    id: int | None = None
    run_at: datetime | None = None


class BacktestRepository:

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self._conn = conn

    # ── Write ─────────────────────────────────────────────────

    def insert(self, run: BacktestRun) -> int:
        row_id = self._next_id()
        params_json = json.dumps(run.params, default=_json_default)
        equity_json = json.dumps(run.equity_curve, default=_json_default)

        self._conn.execute("""
            INSERT INTO backtest_run
                (id, strategy_name, market, start_date, end_date, initial_capital,
                 params, total_return, cagr, sharpe_ratio, sortino_ratio,
                 max_drawdown, win_rate, total_trades, equity_curve)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            row_id, run.strategy_name, run.market,
            str(run.start_date), str(run.end_date), run.initial_capital,
            params_json, run.total_return, run.cagr, run.sharpe_ratio,
            run.sortino_ratio, run.max_drawdown, run.win_rate, run.total_trades,
            equity_json,
        ])
        return row_id

    # ── Read ──────────────────────────────────────────────────

    def get_latest(
        self,
        strategy_name: str | None = None,
        market: str | None = None,
        limit: int = 20,
    ) -> pd.DataFrame:
        query = """
            SELECT id, run_at, strategy_name, market, start_date, end_date,
                   total_return, cagr, sharpe_ratio, sortino_ratio,
                   max_drawdown, win_rate, total_trades, params
            FROM backtest_run
            WHERE 1 = 1
        """
        params: list = []
        if strategy_name:
            query += " AND strategy_name = ?"
            params.append(strategy_name)
        if market:
            query += " AND market = ?"
            params.append(market)
        query += " ORDER BY run_at DESC, id DESC LIMIT ?"
        params.append(limit)
        return self._conn.execute(query, params).df()

    def get_by_id(self, run_id: int) -> dict | None:
        row = self._conn.execute("""
            SELECT id, run_at, strategy_name, market, start_date, end_date,
                   initial_capital, params, total_return, cagr, sharpe_ratio,
                   sortino_ratio, max_drawdown, win_rate, total_trades, equity_curve
            FROM backtest_run WHERE id = ?
        """, [run_id]).fetchone()
        if not row:
            return None
        return {
            "id": row[0], "run_at": row[1], "strategy_name": row[2],
            "market": row[3], "start_date": row[4], "end_date": row[5],
            "initial_capital": row[6],
            "params": json.loads(row[7]) if row[7] else {},
            "total_return": row[8], "cagr": row[9], "sharpe_ratio": row[10],
            "sortino_ratio": row[11], "max_drawdown": row[12], "win_rate": row[13],
            "total_trades": row[14],
            "equity_curve": json.loads(row[15]) if row[15] else [],
        }

    # ── Private ───────────────────────────────────────────────

    def _next_id(self) -> int:
        return self._conn.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM backtest_run"
        ).fetchone()[0]


def _json_default(value: Any) -> Any:
    """Make numpy/pandas/datetime types JSON-serializable."""
    import numpy as np

    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value) if not pd.isna(value) else None
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")
