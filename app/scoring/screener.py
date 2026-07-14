"""
Screener — lọc và xếp hạng universe sau khi scoring xong.

Flow v2:
    run_scoring.py applies hard filters → ghi composite=0/AVOID khi filter fail.
    Screener chỉ cần đọc signal_daily và slice top N theo composite_score.

    run_scoring.py  →  signal_daily  →  screener.py  →  ScreenResult
                                                              ↓
                                                      morning_report.py

Screener làm 3 việc:
    1. Filter (optional): rs_rank_6m kém, ngày cũ. Hard filter đã apply ở
       upstream rồi.
    2. Rank: sắp xếp theo composite_score DESC trong từng nhóm BUY/WATCH.
    3. Slice: trả về top N cho mỗi nhóm.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import duckdb
import pandas as pd

from app.core.constants import SCORE_BUY, SCORE_WATCH


@dataclass
class ScreenResult:
    signal_date: date
    market: str | None
    buy_signals: pd.DataFrame
    watch_signals: pd.DataFrame
    total_screened: int
    filters_applied: dict[str, Any] = field(default_factory=dict)

    @property
    def top_signals(self) -> pd.DataFrame:
        """BUY + WATCH cộng lại, sort theo composite_score DESC."""
        combined = pd.concat([self.buy_signals, self.watch_signals], ignore_index=True)
        if combined.empty:
            return combined
        return combined.sort_values("composite_score", ascending=False).reset_index(drop=True)

    @property
    def has_results(self) -> bool:
        return not self.buy_signals.empty or not self.watch_signals.empty


def screen(
    conn: duckdb.DuckDBPyConnection,
    market: str | None = None,
    signal_date: date | None = None,
    min_avg_volume: int | None = None,
    volume_lookback_days: int = 20,
    min_rs_rank_6m: int | None = None,
    top_n: int = 10,
) -> ScreenResult:
    """
    Lọc và xếp hạng signals từ signal_daily.

    Args:
        conn: DuckDB connection
        market: 'VN' | 'US' | ... | None = tất cả market
        signal_date: ngày cần screen | None = lấy ngày mới nhất có dữ liệu
        min_avg_volume: volume trung bình 20 phiên tối thiểu (unit: shares)
                        None = không filter theo volume
        volume_lookback_days: số phiên để tính avg volume (mặc định 20)
        min_rs_rank_6m: chỉ lấy mã có rs_rank_6m >= min_rs_rank_6m
                        (rs_rank_6m là percentile 0-100, 100 = mạnh nhất).
                        None = không filter theo rs rank.
        top_n: số mã tối đa mỗi nhóm BUY / WATCH

    Returns:
        ScreenResult với buy_signals và watch_signals đã rank
    """
    effective_date = _resolve_signal_date(conn, market, signal_date)
    if effective_date is None:
        return ScreenResult(
            signal_date=signal_date or date.today(),
            market=market,
            buy_signals=pd.DataFrame(),
            watch_signals=pd.DataFrame(),
            total_screened=0,
            filters_applied={},
        )

    base_df = _fetch_signals(conn, effective_date, market)
    total_screened = len(base_df)

    filters: dict[str, Any] = {
        "signal_date": str(effective_date),
        "market": market,
        "min_avg_volume": min_avg_volume,
        "min_rs_rank_6m": min_rs_rank_6m,
        "top_n": top_n,
    }

    if base_df.empty:
        return ScreenResult(
            signal_date=effective_date,
            market=market,
            buy_signals=pd.DataFrame(),
            watch_signals=pd.DataFrame(),
            total_screened=0,
            filters_applied=filters,
        )

    if min_avg_volume is not None:
        base_df = _apply_volume_filter(
            conn, base_df, effective_date, min_avg_volume, volume_lookback_days
        )

    if min_rs_rank_6m is not None:
        base_df = _apply_rs_rank_filter(conn, base_df, effective_date, min_rs_rank_6m)

    # Đếm filter pass/fail từ score_components để telemetry
    filter_failures: dict[str, int] = {}
    filter_passed_count = 0
    if "score_components" in base_df.columns:
        for components in base_df["score_components"]:
            if not isinstance(components, dict):
                continue
            if components.get("filters_passed"):
                filter_passed_count += 1
            else:
                for failure in components.get("filter_failures", []):
                    filter_failures[failure] = filter_failures.get(failure, 0) + 1

    filters["filter_passed_count"] = filter_passed_count
    filters["filter_failures"] = filter_failures

    buy_df = (
        base_df[base_df["composite_score"] >= SCORE_BUY]
        .sort_values("composite_score", ascending=False)
        .head(top_n)
        .reset_index(drop=True)
    )
    watch_df = (
        base_df[
            (base_df["composite_score"] >= SCORE_WATCH)
            & (base_df["composite_score"] < SCORE_BUY)
        ]
        .sort_values("composite_score", ascending=False)
        .head(top_n)
        .reset_index(drop=True)
    )

    return ScreenResult(
        signal_date=effective_date,
        market=market,
        buy_signals=buy_df,
        watch_signals=watch_df,
        total_screened=total_screened,
        filters_applied=filters,
    )


# ── Private helpers ────────────────────────────────────────────────────────────

def _resolve_signal_date(
    conn: duckdb.DuckDBPyConnection,
    market: str | None,
    requested: date | None,
) -> date | None:
    """Trả về ngày mới nhất có signal nếu requested là None."""
    if requested is not None:
        return requested

    query = "SELECT MAX(s.signal_date) FROM signal_daily s"
    params: list = []

    if market:
        query += " JOIN symbol sym ON s.ticker = sym.ticker WHERE sym.market = ?"
        params.append(market)

    row = conn.execute(query, params).fetchone()
    return row[0] if row and row[0] else None


def _fetch_signals(
    conn: duckdb.DuckDBPyConnection,
    signal_date: date,
    market: str | None,
) -> pd.DataFrame:
    """
    Lấy toàn bộ signals cho (date, market) từ signal_daily JOIN symbol.
    """
    query = """
        SELECT
            s.ticker,
            sym.name,
            sym.market,
            sym.sector,
            s.composite_score,
            s.swing_score,
            s.position_score,
            s.recommendation,
            s.score_components,
            s.llm_explanation
        FROM signal_daily s
        JOIN symbol sym ON s.ticker = sym.ticker
        WHERE s.signal_date = ?
    """
    params: list[Any] = [str(signal_date)]

    if market:
        query += " AND sym.market = ?"
        params.append(market)

    df = conn.execute(query, params).df()

    if not df.empty and "score_components" in df.columns:
        df["score_components"] = df["score_components"].apply(
            lambda v: json.loads(v) if isinstance(v, str) and v else {}
        )

    return df


def _apply_volume_filter(
    conn: duckdb.DuckDBPyConnection,
    df: pd.DataFrame,
    signal_date: date,
    min_avg_volume: int,
    lookback_days: int,
) -> pd.DataFrame:
    """
    Tính avg volume lookback_days phiên gần nhất trước signal_date.
    Giữ lại các mã có avg_volume >= min_avg_volume.
    """
    tickers = df["ticker"].tolist()
    if not tickers:
        return df

    placeholders = ", ".join("?" * len(tickers))
    vol_df = conn.execute(f"""
        SELECT ticker, AVG(volume) AS avg_volume
        FROM (
            SELECT ticker, volume,
                   ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY trade_date DESC) AS rn
            FROM price_daily
            WHERE ticker IN ({placeholders})
              AND trade_date <= ?
        ) ranked
        WHERE rn <= ?
        GROUP BY ticker
    """, [*tickers, str(signal_date), lookback_days]).df()

    if vol_df.empty:
        return df

    df = df.merge(vol_df, on="ticker", how="left")
    df = df[df["avg_volume"].fillna(0) >= min_avg_volume].drop(columns=["avg_volume"])
    return df.reset_index(drop=True)


def _apply_rs_rank_filter(
    conn: duckdb.DuckDBPyConnection,
    df: pd.DataFrame,
    signal_date: date,
    min_rs_rank_6m: int,
) -> pd.DataFrame:
    """
    Lọc mã theo rs_rank_6m trong indicator_daily.

    v2: rs_rank_6m là percentile 0-100 (100 = mạnh nhất). Giữ mã có
    rs_rank_6m >= min_rs_rank_6m. NULL rank được giữ lại để không loại nhầm
    mã có data ngắn.
    """
    tickers = df["ticker"].tolist()
    if not tickers:
        return df

    placeholders = ", ".join("?" * len(tickers))
    rank_df = conn.execute(f"""
        SELECT ticker, rs_rank_6m
        FROM indicator_daily
        WHERE ticker IN ({placeholders})
          AND calc_date = ?
          AND rs_rank_6m IS NOT NULL
    """, [*tickers, str(signal_date)]).df()

    if rank_df.empty:
        return df

    df = df.merge(rank_df, on="ticker", how="left")
    df = df[df["rs_rank_6m"].isna() | (df["rs_rank_6m"] >= min_rs_rank_6m)].drop(
        columns=["rs_rank_6m"]
    )
    return df.reset_index(drop=True)
