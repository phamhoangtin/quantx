from __future__ import annotations

import pandas as pd

from app.core.constants import INDICATOR_PARAMS


def calc_returns_and_rs(
    df: pd.DataFrame,
    benchmark_df: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """
    Returns + RS Score (vs benchmark).

    Output columns:
        return_1w, return_1m, return_3m, return_6m, return_1y       (% over period)
        rs_score_3m  = stock_return_3m  - benchmark_return_3m
        rs_score_6m  = stock_return_6m  - benchmark_return_6m
        rs_rank_3m, rs_rank_6m         (placeholder None — fill ở pass cuối)

    Nếu benchmark thiếu → rs_score_* = stock_return_* (degraded mode để pipeline
    vẫn chạy được trong dev/test).
    """
    df = df.copy()
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    df = df.sort_values("trade_date").reset_index(drop=True)

    close = df["adj_close"].astype(float)

    period_columns = {
        "return_1w": int(INDICATOR_PARAMS["return_1w"]),
        "return_1m": int(INDICATOR_PARAMS["return_1m"]),
        "return_3m": int(INDICATOR_PARAMS["return_3m"]),
        "return_6m": int(INDICATOR_PARAMS["return_6m"]),
        "return_1y": int(INDICATOR_PARAMS["return_1y"]),
    }
    for column_name, lookback in period_columns.items():
        df[column_name] = close.pct_change(lookback) * 100

    rs_short = int(INDICATOR_PARAMS["rs_short_period"])
    rs_long = int(INDICATOR_PARAMS["rs_long_period"])
    stock_return_short = close.pct_change(rs_short) * 100
    stock_return_long = close.pct_change(rs_long) * 100

    if benchmark_df is not None and not benchmark_df.empty:
        benchmark = benchmark_df.copy()
        benchmark["trade_date"] = pd.to_datetime(benchmark["trade_date"])
        benchmark = benchmark.sort_values("trade_date").reset_index(drop=True)
        bench_close = benchmark["adj_close"].astype(float)
        benchmark["benchmark_return_short"] = bench_close.pct_change(rs_short) * 100
        benchmark["benchmark_return_long"] = bench_close.pct_change(rs_long) * 100

        df = df.merge(
            benchmark[["trade_date", "benchmark_return_short", "benchmark_return_long"]],
            on="trade_date",
            how="left",
        )
        df["rs_score_3m"] = stock_return_short - df["benchmark_return_short"]
        df["rs_score_6m"] = stock_return_long - df["benchmark_return_long"]
        df = df.drop(columns=["benchmark_return_short", "benchmark_return_long"])
    else:
        df["rs_score_3m"] = stock_return_short
        df["rs_score_6m"] = stock_return_long

    # Cross-sectional ranks — fill ở pipeline pass cuối (sau khi mọi mã đã có rs_score)
    df["rs_rank_3m"] = pd.NA
    df["rs_rank_6m"] = pd.NA

    return df
