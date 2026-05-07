from __future__ import annotations

import pandas as pd
import pandas_ta as ta

from app.core.constants import INDICATOR_PARAMS


def calc_momentum(df: pd.DataFrame) -> pd.DataFrame:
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
    williams_period = int(INDICATOR_PARAMS["williams_r_period"])
    cci_period = int(INDICATOR_PARAMS["cci_period"])

    df["rsi_14"] = ta.rsi(close, length=rsi_period)

    macd = ta.macd(close, fast=macd_fast, slow=macd_slow, signal=macd_signal)
    macd_line_column = next(column for column in macd.columns if column.startswith("MACD_"))
    macd_signal_column = next(column for column in macd.columns if column.startswith("MACDs_"))
    macd_hist_column = next(column for column in macd.columns if column.startswith("MACDh_"))
    df["macd_line"] = macd[macd_line_column]
    df["macd_signal"] = macd[macd_signal_column]
    df["macd_hist"] = macd[macd_hist_column]

    stoch = ta.stoch(high, low, close, k=stoch_k, d=stoch_d)
    stoch_k_column = next(column for column in stoch.columns if column.startswith("STOCHk_"))
    stoch_d_column = next(column for column in stoch.columns if column.startswith("STOCHd_"))
    df["stoch_k"] = stoch[stoch_k_column]
    df["stoch_d"] = stoch[stoch_d_column]

    df["cci_20"] = ta.cci(high, low, close, length=cci_period)
    df["williams_r"] = ta.willr(high, low, close, length=williams_period)

    return df
