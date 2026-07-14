from __future__ import annotations

import pandas as pd
import pandas_ta as ta

from app.core.constants import INDICATOR_PARAMS


def calc_momentum(df: pd.DataFrame) -> pd.DataFrame:
    """
    Momentum indicators (dùng adj_close).

    State columns: rsi_14, macd_line, macd_signal, macd_hist, stoch_k, stoch_d, cci_20.

    Event flags (so với row trước qua shift(1)):
        macd_hist_cross_positive  = (hist_t > 0) AND (hist_t-1 <= 0)
        macd_bullish_cross        = MACD line cắt lên trên signal line
        stoch_oversold_cross      = K cắt lên trên D AND min(K_last_3d) < 20
    """
    df = df.copy()

    close = df["adj_close"].astype(float)
    high = df["high"].astype(float)
    low = df["low"].astype(float)

    rsi_period = int(INDICATOR_PARAMS["rsi_period"])
    macd_fast = int(INDICATOR_PARAMS["macd_fast"])
    macd_slow = int(INDICATOR_PARAMS["macd_slow"])
    macd_signal = int(INDICATOR_PARAMS["macd_signal"])
    stoch_k = int(INDICATOR_PARAMS["stoch_k"])
    stoch_d = int(INDICATOR_PARAMS["stoch_d"])
    stoch_lookback = int(INDICATOR_PARAMS["stoch_oversold_lookback"])
    stoch_threshold = float(INDICATOR_PARAMS["stoch_oversold_threshold"])
    cci_period = int(INDICATOR_PARAMS["cci_period"])

    df["rsi_14"] = ta.rsi(close, length=rsi_period)

    macd = ta.macd(close, fast=macd_fast, slow=macd_slow, signal=macd_signal)
    macd_line_column = next(column for column in macd.columns if column.startswith("MACD_"))
    macd_signal_column = next(column for column in macd.columns if column.startswith("MACDs_"))
    macd_hist_column = next(column for column in macd.columns if column.startswith("MACDh_"))
    df["macd_line"] = macd[macd_line_column]
    df["macd_signal"] = macd[macd_signal_column]
    df["macd_hist"] = macd[macd_hist_column]

    prev_hist = df["macd_hist"].shift(1)
    df["macd_hist_cross_positive"] = (
        (df["macd_hist"] > 0) & (prev_hist <= 0)
    ).where(df["macd_hist"].notna() & prev_hist.notna(), other=pd.NA)

    prev_diff = (df["macd_line"] - df["macd_signal"]).shift(1)
    curr_diff = df["macd_line"] - df["macd_signal"]
    df["macd_bullish_cross"] = (
        (curr_diff > 0) & (prev_diff <= 0)
    ).where(curr_diff.notna() & prev_diff.notna(), other=pd.NA)

    stoch = ta.stoch(high, low, close, k=stoch_k, d=stoch_d)
    stoch_k_column = next(column for column in stoch.columns if column.startswith("STOCHk_"))
    stoch_d_column = next(column for column in stoch.columns if column.startswith("STOCHd_"))
    df["stoch_k"] = stoch[stoch_k_column]
    df["stoch_d"] = stoch[stoch_d_column]

    prev_k = df["stoch_k"].shift(1)
    prev_d = df["stoch_d"].shift(1)
    k_min_3d = df["stoch_k"].rolling(window=stoch_lookback, min_periods=stoch_lookback).min()
    df["stoch_oversold_cross"] = (
        (df["stoch_k"] > df["stoch_d"])
        & (prev_k <= prev_d)
        & (k_min_3d < stoch_threshold)
    ).where(
        df["stoch_k"].notna() & df["stoch_d"].notna() & prev_k.notna() & prev_d.notna() & k_min_3d.notna(),
        other=pd.NA,
    )

    df["cci_20"] = ta.cci(high, low, close, length=cci_period)

    return df
