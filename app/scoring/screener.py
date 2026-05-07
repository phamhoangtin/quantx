"""
Screener — lọc và xếp hạng universe sau khi scoring xong.

Flow:
    run_scoring.py  →  signal_daily  →  screener.py  →  ScreenResult
                                                              ↓
                                                      morning_report.py

Screener làm 3 việc:
    1. Filter: bỏ mã thanh khoản thấp, rs_rank kém, signal cũ
    2. Rank: sắp xếp theo composite_score DESC trong từng nhóm BUY/WATCH
    3. Slice: trả về top N cho mỗi nhóm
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
    max_rs_rank: int | None = None,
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
        max_rs_rank: chỉ lấy mã có rs_rank <= max_rs_rank (1 = mạnh nhất)
                     None = không filter theo rs_rank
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
        "max_rs_rank": max_rs_rank,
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

    if max_rs_rank is not None:
        base_df = _apply_rs_rank_filter(conn, base_df, effective_date, max_rs_rank)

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
            s.breakdown,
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

    if not df.empty and "breakdown" in df.columns:
        df["breakdown"] = df["breakdown"].apply(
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
    max_rs_rank: int,
) -> pd.DataFrame:
    """
    Lọc mã theo rs_rank trong indicator_daily.
    Chỉ giữ mã có rs_rank <= max_rs_rank (rs_rank = 1 là mạnh nhất).
    """
    tickers = df["ticker"].tolist()
    if not tickers:
        return df

    placeholders = ", ".join("?" * len(tickers))
    rank_df = conn.execute(f"""
        SELECT ticker, rs_rank
        FROM indicator_daily
        WHERE ticker IN ({placeholders})
          AND calc_date = ?
          AND rs_rank IS NOT NULL
    """, [*tickers, str(signal_date)]).df()

    if rank_df.empty:
        return df

    df = df.merge(rank_df, on="ticker", how="left")
    df = df[df["rs_rank"].isna() | (df["rs_rank"] <= max_rs_rank)].drop(columns=["rs_rank"])
    return df.reset_index(drop=True)
