from __future__ import annotations

import pandas as pd

from app.core.constants import INDICATOR_PARAMS


def calc_relative_strength(
    df: pd.DataFrame,
    benchmark_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """
    RS Score 6m = stock return 126d - benchmark return 126d.

    Nếu benchmark chưa có trong DB, fallback sang absolute 6m return để pipeline
    vẫn chạy được cho toàn bộ market.
    """
    df = df.copy()
    rs_period = int(INDICATOR_PARAMS["rs_period"])

    df["stock_return_6m"] = df["adj_close"].astype(float).pct_change(rs_period) * 100

    if benchmark_df is not None and not benchmark_df.empty:
        benchmark = benchmark_df.copy()
        benchmark["trade_date"] = pd.to_datetime(benchmark["trade_date"])
        benchmark = benchmark.sort_values("trade_date")
        benchmark["benchmark_return_6m"] = (
            benchmark["adj_close"].astype(float).pct_change(rs_period) * 100
        )
        df["trade_date"] = pd.to_datetime(df["trade_date"])
        df = df.merge(
            benchmark[["trade_date", "benchmark_return_6m"]],
            on="trade_date",
            how="left",
        )
        df["rs_score_6m"] = df["stock_return_6m"] - df["benchmark_return_6m"]
        df = df.drop(columns=["benchmark_return_6m"])
    else:
        df["rs_score_6m"] = df["stock_return_6m"]

    df["rs_rank"] = pd.NA
    df = df.drop(columns=["stock_return_6m"])
    return df
