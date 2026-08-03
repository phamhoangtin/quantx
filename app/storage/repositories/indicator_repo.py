"""
Repository cho bảng indicator_daily — schema v2 (~50 cột).
"""
from __future__ import annotations

from datetime import date
from typing import Any

import duckdb
import pandas as pd

from app.core.logging import logger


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

    # ── Read cho serving layer (FastAPI) ──────────────────────

    def get_asof(
        self, ticker: str, as_of: date | None = None
    ) -> dict[str, Any] | None:
        """
        1 row indicator tại calc_date <= `as_of` gần nhất (None → mới nhất).
        Thiếu ngày chính xác thì lùi về phiên gần nhất, không trả rỗng.
        """
        if as_of is None:
            return self.get_latest(ticker)

        row = self._conn.execute(
            f"""
            SELECT ticker, calc_date, {", ".join(INDICATOR_COLUMNS)}
            FROM indicator_daily
            WHERE ticker = ? AND calc_date <= ?
            ORDER BY calc_date DESC
            LIMIT 1
            """,
            [ticker, as_of],
        ).fetchone()

        if not row:
            return None

        keys = ["ticker", "calc_date", *INDICATOR_COLUMNS]
        return dict(zip(keys, row, strict=True))

    def get_percentiles(
        self,
        ticker: str,
        calc_date: date,
        columns: list[str],
        market: str | None = None,
    ) -> dict[str, int | None]:
        """
        Percentile cross-sectional của `ticker` trong universe cùng `calc_date`.

        Dùng PERCENT_RANK giống hệt `update_rs_ranks` (ASC NULLS FIRST, ×100,
        làm tròn int) để 2 chỗ không lệch nhau về định nghĩa.

        Hướng đọc: percentile theo thứ tự TĂNG DẦN của giá trị thô.
            - `volatility_60d` p90 = biến động cao hơn 90% thị trường (xấu)
            - `avg_value_20d`  p90 = thanh khoản cao hơn 90% thị trường (tốt)
            - `current_drawdown` / `distance_52w_high` p10 = rơi sâu hơn 90% (xấu)
        Caller/FE tự diễn giải chiều tốt-xấu; repo chỉ trả vị trí.

        Cột không nằm trong INDICATOR_COLUMNS bị bỏ qua (chống SQL injection —
        tên cột không thể tham số hoá được).
        """
        safe_columns = [c for c in columns if c in INDICATOR_COLUMNS]
        unknown = set(columns) - set(safe_columns)
        if unknown:
            logger.warning(f"[indicator] bỏ qua cột không hợp lệ: {sorted(unknown)}")
        if not safe_columns:
            return {}

        market_join = "JOIN symbol sym ON sym.ticker = ind.ticker" if market else ""
        market_pred = "AND sym.market = ?" if market else ""
        params: list[Any] = [calc_date]
        if market:
            params.append(market)
        params.append(ticker)

        select_ranks = ", ".join(
            f"""CASE WHEN ind.{c} IS NULL THEN NULL ELSE CAST(ROUND(
                    100 * PERCENT_RANK() OVER (ORDER BY ind.{c} ASC NULLS FIRST)
                ) AS INTEGER) END AS pct_{c}"""
            for c in safe_columns
        )

        row = self._conn.execute(
            f"""
            WITH ranked AS (
                SELECT ind.ticker, {select_ranks}
                FROM indicator_daily ind
                {market_join}
                WHERE ind.calc_date = ? {market_pred}
            )
            SELECT {", ".join(f"pct_{c}" for c in safe_columns)}
            FROM ranked WHERE ticker = ?
            """,
            params,
        ).fetchone()

        if not row:
            return {c: None for c in safe_columns}
        return {
            c: (int(v) if v is not None else None)
            for c, v in zip(safe_columns, row, strict=True)
        }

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
