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


def _f(value: Any) -> float | None:
    """Decimal/None → float/None (DuckDB trả Decimal cho cột DECIMAL)."""
    return None if value is None else float(value)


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

    # ── Read cho serving layer (FastAPI) ──────────────────────

    def get_latest_signal_date(self, market: str | None = None) -> date | None:
        """Ngày signal mới nhất có trong DB (theo market nếu truyền)."""
        if market:
            row = self._conn.execute(
                "SELECT MAX(signal_date) FROM signal_daily WHERE market = ?",
                [market],
            ).fetchone()
        else:
            row = self._conn.execute(
                "SELECT MAX(signal_date) FROM signal_daily"
            ).fetchone()
        return row[0] if row else None

    def get_by_date(
        self,
        signal_date: date,
        market: str | None = None,
        recommendations: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Toàn bộ signal của 1 ngày, lọc theo market + recommendation.
        Trả list dict; `score_components` đã parse JSON, KHÔNG reshape.
        """
        predicates = ["s.signal_date = ?"]
        params: list[Any] = [signal_date]

        if market:
            predicates.append("s.market = ?")
            params.append(market)
        if recommendations:
            placeholders = ", ".join("?" for _ in recommendations)
            predicates.append(f"s.recommendation IN ({placeholders})")
            params.extend(recommendations)

        # Giá gắn với CHÍNH signal_date (không phải giá mới nhất): card mô tả
        # phiên đó, trộn giá hôm nay vào điểm của phiên cũ là đọc sai.
        # `close` RAW để hiển thị; % đổi so với phiên liền trước.
        rows = self._conn.execute(
            f"""
            WITH px AS (
                SELECT ticker, trade_date, close,
                       LAG(close) OVER (
                           PARTITION BY ticker ORDER BY trade_date
                       ) AS prev_close
                FROM price_daily
                WHERE trade_date <= ?
                  AND ticker IN (
                      SELECT ticker FROM signal_daily WHERE signal_date = ?
                  )
            )
            SELECT s.ticker, sym.name, s.market, s.signal_date,
                   s.swing_score, s.position_score, s.composite_score,
                   s.recommendation, s.score_components, s.llm_explanation,
                   px.close, px.prev_close, px.trade_date
            FROM signal_daily s
            LEFT JOIN symbol sym ON sym.ticker = s.ticker
            LEFT JOIN px ON px.ticker = s.ticker AND px.trade_date = s.signal_date
            WHERE {" AND ".join(predicates)}
            ORDER BY s.composite_score DESC NULLS LAST, s.ticker
            """,
            [signal_date, signal_date, *params],
        ).fetchall()

        out: list[dict[str, Any]] = []
        for r in rows:
            close, prev_close = _f(r[10]), _f(r[11])
            change_pct = (
                (close - prev_close) / prev_close
                if close is not None and prev_close not in (None, 0)
                else None
            )
            out.append(
                {
                    "ticker": r[0],
                    "name": r[1],
                    "market": r[2],
                    "signal_date": r[3],
                    "swing_score": _f(r[4]),
                    "position_score": _f(r[5]),
                    "composite_score": _f(r[6]),
                    "recommendation": r[7],
                    "score_components": json.loads(r[8]) if r[8] else {},
                    "llm_explanation": r[9],
                    "close": close,
                    "prev_close": prev_close,
                    "change_pct": change_pct,
                    "price_date": r[12],
                }
            )
        return out

    def get_asof(self, ticker: str, as_of: date | None = None) -> dict | None:
        """
        Signal của `ticker` tại ngày <= `as_of` gần nhất (as_of=None → mới nhất).
        Thiếu ngày chính xác thì lùi về phiên gần nhất, không trả rỗng.
        """
        if as_of is None:
            return self.get_latest(ticker)

        row = self._conn.execute(
            """
            SELECT ticker, signal_date, market,
                   swing_score, position_score, composite_score,
                   recommendation, score_components, llm_explanation
            FROM signal_daily
            WHERE ticker = ? AND signal_date <= ?
            ORDER BY signal_date DESC LIMIT 1
            """,
            [ticker, as_of],
        ).fetchone()

        if not row:
            return None

        return {
            "ticker": row[0], "signal_date": row[1], "market": row[2],
            "swing_score": _f(row[3]), "position_score": _f(row[4]),
            "composite_score": _f(row[5]), "recommendation": row[6],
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
