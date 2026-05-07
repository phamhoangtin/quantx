"""
Repository cho bảng indicator_daily.
"""
from __future__ import annotations

from datetime import date
from typing import Any

import duckdb
import pandas as pd


INDICATOR_COLUMNS: list[str] = [
    "ema_20",
    "ema_50",
    "ema_200",
    "adx_14",
    "golden_cross",
    "death_cross",
    "rsi_14",
    "macd_line",
    "macd_signal",
    "macd_hist",
    "stoch_k",
    "stoch_d",
    "cci_20",
    "williams_r",
    "bb_upper",
    "bb_middle",
    "bb_lower",
    "bb_pct_b",
    "atr_14",
    "obv",
    "vwap",
    "mfi_14",
    "rs_score_6m",
    "rs_rank",
    "dividend_yield",
    "yield_vs_rfr",
]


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

    def update_rs_rank(
        self,
        market: str,
        start: str | date | None = None,
        end: str | date | None = None,
    ) -> None:
        """
        Cập nhật rs_rank theo từng calc_date trong một market.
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
                        WHEN ind.rs_score_6m IS NULL THEN NULL
                        ELSE ROW_NUMBER() OVER (
                            PARTITION BY ind.calc_date
                            ORDER BY ind.rs_score_6m DESC NULLS LAST
                        )
                    END AS rs_rank
                FROM indicator_daily ind
                JOIN symbol sym ON sym.ticker = ind.ticker
                WHERE {where_clause}
            )
            UPDATE indicator_daily AS target
            SET rs_rank = ranked.rs_rank
            FROM ranked
            WHERE target.id = ranked.id
        """, params)

    def _count(self, ticker: str) -> int:
        return self._conn.execute(
            "SELECT COUNT(*) FROM indicator_daily WHERE ticker = ?",
            [ticker],
        ).fetchone()[0]
