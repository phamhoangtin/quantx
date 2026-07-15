"""
Repository cho bảng signal_daily v2.

Thay đổi vs v1:
    - Cột `breakdown` → đổi tên `score_components` (kèm thông tin filter + hurst).
    - SignalRow.score_components là dict; serialize sang JSON khi insert.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import duckdb
import pandas as pd


@dataclass
class SignalRow:
    ticker: str
    signal_date: date
    market: str
    swing_score: float
    position_score: float
    composite_score: float
    recommendation: str             # BUY | WATCH | AVOID
    score_components: dict[str, Any] = field(default_factory=dict)
    llm_explanation: str | None = None


class SignalRepository:

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self._conn = conn

    # ── Write ─────────────────────────────────────────────────

    def upsert(self, signal: SignalRow) -> None:
        components_json = json.dumps(signal.score_components, default=_json_default)

        existing = self._conn.execute(
            "SELECT id FROM signal_daily WHERE ticker = ? AND signal_date = ?",
            [signal.ticker, str(signal.signal_date)],
        ).fetchone()

        if existing:
            self._conn.execute("""
                UPDATE signal_daily SET
                    swing_score      = ?,
                    position_score   = ?,
                    composite_score  = ?,
                    recommendation   = ?,
                    score_components = ?,
                    llm_explanation  = ?
                WHERE ticker = ? AND signal_date = ?
            """, [
                signal.swing_score, signal.position_score, signal.composite_score,
                signal.recommendation, components_json,
                signal.llm_explanation,
                signal.ticker, str(signal.signal_date),
            ])
        else:
            row_id = self._next_id()
            self._conn.execute("""
                INSERT INTO signal_daily
                    (id, ticker, signal_date, market,
                     swing_score, position_score, composite_score,
                     recommendation, score_components, llm_explanation)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                row_id, signal.ticker, str(signal.signal_date), signal.market,
                signal.swing_score, signal.position_score, signal.composite_score,
                signal.recommendation, components_json,
                signal.llm_explanation,
            ])

    def update_explanation(self, ticker: str, signal_date: date, text: str) -> None:
        self._conn.execute(
            "UPDATE signal_daily SET llm_explanation = ? "
            "WHERE ticker = ? AND signal_date = ?",
            [text, ticker, str(signal_date)],
        )

    def update_hurst(
        self,
        ticker: str,
        signal_date: date,
        hurst_payload: dict[str, Any],
    ) -> None:
        """
        Cập nhật score_components.hurst cho row hiện tại.
        Read-modify-write vì DuckDB không có json_set.
        """
        row = self._conn.execute(
            "SELECT score_components FROM signal_daily "
            "WHERE ticker = ? AND signal_date = ?",
            [ticker, str(signal_date)],
        ).fetchone()
        if not row:
            return

        components = json.loads(row[0]) if row[0] else {}
        components["hurst"] = hurst_payload
        self._conn.execute(
            "UPDATE signal_daily SET score_components = ? "
            "WHERE ticker = ? AND signal_date = ?",
            [json.dumps(components, default=_json_default), ticker, str(signal_date)],
        )

    # ── Read ──────────────────────────────────────────────────

    def get_top_today(
        self,
        signal_date: date,
        market: str | None = None,
        limit: int = 10,
    ) -> pd.DataFrame:
        """Top N signals cho một ngày, sorted by composite_score DESC."""
        query = """
            SELECT s.ticker, sym.name, sym.market,
                   s.composite_score, s.swing_score, s.position_score,
                   s.recommendation, s.llm_explanation, s.score_components
            FROM signal_daily s
            JOIN symbol sym ON s.ticker = sym.ticker
            WHERE s.signal_date = ?
        """
        params: list = [str(signal_date)]

        if market:
            query += " AND sym.market = ?"
            params.append(market)

        query += " ORDER BY s.composite_score DESC LIMIT ?"
        params.append(limit)

        return self._conn.execute(query, params).df()

    def get_cohort(
        self,
        signal_date: date,
        market: str | None = None,
        recommendations: list[str] | None = None,
    ) -> pd.DataFrame:
        """
        Toàn bộ cohort cho một signal_date (KHÔNG LIMIT) — dùng cho A/B validation.

        Args:
            recommendations: lọc theo recommendation (vd ['BUY','WATCH']); None = tất cả.

        Returns:
            DataFrame cols: ticker, composite_score, swing_score, position_score, recommendation.
        """
        query = """
            SELECT s.ticker, s.composite_score, s.swing_score,
                   s.position_score, s.recommendation
            FROM signal_daily s
            JOIN symbol sym ON s.ticker = sym.ticker
            WHERE s.signal_date = ?
        """
        params: list = [str(signal_date)]

        if market:
            query += " AND sym.market = ?"
            params.append(market)

        if recommendations:
            placeholders = ", ".join("?" for _ in recommendations)
            query += f" AND s.recommendation IN ({placeholders})"
            params.extend(recommendations)

        query += " ORDER BY s.composite_score DESC"
        return self._conn.execute(query, params).df()

    def get_history(self, ticker: str, days: int = 30) -> pd.DataFrame:
        return self._conn.execute("""
            SELECT signal_date, composite_score, swing_score,
                   position_score, recommendation
            FROM signal_daily
            WHERE ticker = ?
            ORDER BY signal_date DESC
            LIMIT ?
        """, [ticker, days]).df()

    def get_latest(self, ticker: str) -> dict | None:
        row = self._conn.execute("""
            SELECT ticker, signal_date, market,
                   swing_score, position_score, composite_score,
                   recommendation, score_components, llm_explanation
            FROM signal_daily
            WHERE ticker = ?
            ORDER BY signal_date DESC LIMIT 1
        """, [ticker]).fetchone()

        if not row:
            return None

        return {
            "ticker": row[0], "signal_date": row[1], "market": row[2],
            "swing_score": row[3], "position_score": row[4],
            "composite_score": row[5], "recommendation": row[6],
            "score_components": json.loads(row[7]) if row[7] else {},
            "llm_explanation": row[8],
        }

    # ── Private ───────────────────────────────────────────────

    def _next_id(self) -> int:
        return self._conn.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM signal_daily"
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
