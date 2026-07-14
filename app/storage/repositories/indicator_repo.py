"""
Repository cho bảng indicator_daily — schema v2 (~50 cột).
"""
from __future__ import annotations

from datetime import date
from typing import Any

import duckdb
import pandas as pd


# ─────────────────────────────────────────────────────────────────────────────
# v2 indicator columns — phải khớp với app/storage/schema.py indicator_daily
# Order ở đây quyết định insert order, không phải display order.
# ─────────────────────────────────────────────────────────────────────────────
TREND_COLUMNS: list[str] = [
    "ema_20", "ema_50", "ema_200",
    "sma_50", "sma_200",
    "adx_14",
    "ema20_above_ema50", "ema50_above_ema200", "trend_alignment_flag",
]

MOMENTUM_COLUMNS: list[str] = [
    "rsi_14",
    "macd_line", "macd_signal", "macd_hist",
    "macd_hist_cross_positive", "macd_bullish_cross",
    "stoch_k", "stoch_d", "stoch_oversold_cross",
    "cci_20",
]

VOLATILITY_COLUMNS: list[str] = [
    "bb_upper", "bb_middle", "bb_lower", "bb_pct_b", "bb_width",
    "atr_14", "atr_pct",
    "volatility_20d", "volatility_60d", "ann_volatility_20d",
]

VOLUME_COLUMNS: list[str] = [
    "obv",
    "vwap_20d",
    "mfi_14",
    "avg_volume_20d", "avg_volume_60d",
    "avg_value_20d", "avg_value_60d",
    "volume_ratio_20d",
]

RETURN_COLUMNS: list[str] = [
    "return_1w", "return_1m", "return_3m", "return_6m", "return_1y",
]

RS_COLUMNS: list[str] = [
    "rs_score_3m", "rs_score_6m",
    "rs_rank_3m", "rs_rank_6m",
]

RISK_COLUMNS: list[str] = [
    "rolling_high_252d", "rolling_low_252d",
    "distance_52w_high", "distance_52w_low",
    "current_drawdown", "max_drawdown_252d",
    "gap_pct",
    "abnormal_return_flag", "abnormal_volume_flag", "data_quality_flag",
]

DIVIDEND_COLUMNS: list[str] = [
    "dividend_yield", "yield_vs_rfr", "yield_above_rfr_flag",
]

INDICATOR_COLUMNS: list[str] = [
    *TREND_COLUMNS,
    *MOMENTUM_COLUMNS,
    *VOLATILITY_COLUMNS,
    *VOLUME_COLUMNS,
    *RETURN_COLUMNS,
    *RS_COLUMNS,
    *RISK_COLUMNS,
    *DIVIDEND_COLUMNS,
]

BOOLEAN_COLUMNS: set[str] = {
    "ema20_above_ema50", "ema50_above_ema200", "trend_alignment_flag",
    "macd_hist_cross_positive", "macd_bullish_cross", "stoch_oversold_cross",
    "abnormal_return_flag", "abnormal_volume_flag", "data_quality_flag",
    "yield_above_rfr_flag",
}


class IndicatorRepository:

    def __init__(self, conn: duckdb.DuckDBPyConnection) -> None:
        self._conn = conn

    def upsert_df(self, df: pd.DataFrame, ticker: str) -> int:
        """
        Upsert DataFrame indicators vào indicator_daily. Idempotent.

        Args:
            df: DataFrame với columns: calc_date + toàn bộ INDICATOR_COLUMNS
            ticker: mã chứng khoán

        Returns:
            Số rows mới được insert (không tính update)
        """
        if df.empty:
            return 0

        working_df = df.copy()
        working_df["ticker"] = ticker
        working_df["calc_date"] = pd.to_datetime(working_df["calc_date"]).dt.date

        # Đảm bảo mọi cột v2 đều tồn tại để insert không vỡ
        for column in INDICATOR_COLUMNS:
            if column not in working_df.columns:
                working_df[column] = pd.NA

        before = self._count(ticker)
        insert_columns = ["ticker", "calc_date", *INDICATOR_COLUMNS]
        update_clause = ",\n                ".join(
            f"{column} = excluded.{column}" for column in INDICATOR_COLUMNS
        )

        self._conn.execute(f"""
            INSERT INTO indicator_daily
                (id, {", ".join(insert_columns)})
            SELECT
                (SELECT COALESCE(MAX(id), 0) FROM indicator_daily) + ROW_NUMBER() OVER () AS id,
                {", ".join(insert_columns)}
            FROM working_df
            ON CONFLICT (ticker, calc_date) DO UPDATE SET
                {update_clause}
        """)

        after = self._count(ticker)
        return after - before

    def get_df(
        self,
        ticker: str,
        start: str | date | None = None,
        end: str | date | None = None,
    ) -> pd.DataFrame:
        """
        Trả về indicator DataFrame sorted ascending theo calc_date.
        """
        query = (
            "SELECT calc_date, "
            + ", ".join(INDICATOR_COLUMNS)
            + " FROM indicator_daily WHERE ticker = ?"
        )
        params: list[Any] = [ticker]

        if start is not None:
            query += " AND calc_date >= ?"
            params.append(str(start))
        if end is not None:
            query += " AND calc_date <= ?"
            params.append(str(end))

        query += " ORDER BY calc_date ASC"
        return self._conn.execute(query, params).df()

    def get_latest(self, ticker: str) -> dict[str, Any] | None:
        row = self._conn.execute(f"""
            SELECT ticker, calc_date, {", ".join(INDICATOR_COLUMNS)}
            FROM indicator_daily
            WHERE ticker = ?
            ORDER BY calc_date DESC
            LIMIT 1
        """, [ticker]).fetchone()

        if not row:
            return None

        keys = ["ticker", "calc_date", *INDICATOR_COLUMNS]
        return dict(zip(keys, row, strict=True))

    def get_last_date(self, ticker: str) -> date | None:
        row = self._conn.execute(
            "SELECT MAX(calc_date) FROM indicator_daily WHERE ticker = ?",
            [ticker],
        ).fetchone()
        return row[0] if row and row[0] else None

    def update_rs_ranks(
        self,
        market: str,
        start: str | date | None = None,
        end: str | date | None = None,
    ) -> None:
        """
        Cập nhật rs_rank_3m + rs_rank_6m cross-sectional theo từng calc_date trong market.
        Rank dùng PERCENT_RANK chuyển sang 0-100 (100 = mạnh nhất).
        """
        predicates = ["sym.market = ?"]
        params: list[Any] = [market]

        if start is not None:
            predicates.append("ind.calc_date >= ?")
            params.append(str(start))
        if end is not None:
            predicates.append("ind.calc_date <= ?")
            params.append(str(end))

        where_clause = " AND ".join(predicates)
        self._conn.execute(f"""
            WITH ranked AS (
                SELECT
                    ind.id,
                    CASE
                        WHEN ind.rs_score_3m IS NULL THEN NULL
                        ELSE CAST(
                            ROUND(
                                100 * PERCENT_RANK() OVER (
                                    PARTITION BY ind.calc_date
                                    ORDER BY ind.rs_score_3m ASC NULLS FIRST
                                )
                            ) AS INTEGER
                        )
                    END AS rank_3m,
                    CASE
                        WHEN ind.rs_score_6m IS NULL THEN NULL
                        ELSE CAST(
                            ROUND(
                                100 * PERCENT_RANK() OVER (
                                    PARTITION BY ind.calc_date
                                    ORDER BY ind.rs_score_6m ASC NULLS FIRST
                                )
                            ) AS INTEGER
                        )
                    END AS rank_6m
                FROM indicator_daily ind
                JOIN symbol sym ON sym.ticker = ind.ticker
                WHERE {where_clause}
            )
            UPDATE indicator_daily AS target
            SET rs_rank_3m = ranked.rank_3m,
                rs_rank_6m = ranked.rank_6m
            FROM ranked
            WHERE target.id = ranked.id
        """, params)

    def _count(self, ticker: str) -> int:
        return self._conn.execute(
            "SELECT COUNT(*) FROM indicator_daily WHERE ticker = ?",
            [ticker],
        ).fetchone()[0]
