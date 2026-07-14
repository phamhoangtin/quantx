from __future__ import annotations

import pandas as pd


def calc_dividend_filter(
    df: pd.DataFrame,
    dividend_df: pd.DataFrame | None,
    risk_free_rate: float,
) -> pd.DataFrame:
    """
    Tính trailing-12-month dividend yield theo từng calc_date.
    """
    df = df.copy()
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    close = df["adj_close"].astype(float).replace(0.0, pd.NA)

    if dividend_df is None or dividend_df.empty:
        df["dividend_yield"] = 0.0
        df["yield_vs_rfr"] = (0.0 - risk_free_rate * 100)
        df["yield_above_rfr_flag"] = df["yield_vs_rfr"] > 0
        return df

    dividend_events = dividend_df.copy()
    dividend_events["ex_date"] = pd.to_datetime(dividend_events["ex_date"])
    dividend_events = dividend_events.groupby("ex_date", as_index=False)["amount"].sum()
    dividend_events = dividend_events.sort_values("ex_date")
    dividend_events["cum_dividend"] = dividend_events["amount"].cumsum()

    prices = df[["trade_date"]].sort_values("trade_date").copy()
    prices["window_start"] = prices["trade_date"] - pd.Timedelta(days=365)

    cumulative_now = pd.merge_asof(
        prices[["trade_date"]],
        dividend_events[["ex_date", "cum_dividend"]],
        left_on="trade_date",
        right_on="ex_date",
        direction="backward",
    )["cum_dividend"].fillna(0.0)

    cumulative_before_window = pd.merge_asof(
        prices[["window_start"]],
        dividend_events[["ex_date", "cum_dividend"]],
        left_on="window_start",
        right_on="ex_date",
        direction="backward",
    )["cum_dividend"].fillna(0.0)

    ttm_dividend = cumulative_now - cumulative_before_window
    df["dividend_yield"] = ((ttm_dividend / close) * 100).fillna(0.0).round(4)
    df["yield_vs_rfr"] = (df["dividend_yield"] - risk_free_rate * 100).round(4)
    df["yield_above_rfr_flag"] = df["yield_vs_rfr"] > 0

    return df
