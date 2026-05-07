from __future__ import annotations

import pandas as pd
import pandas_ta as ta

from app.core.constants import INDICATOR_PARAMS


def calc_volume(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    high = df["high"].astype(float)
    low = df["low"].astype(float)
    close = df["adj_close"].astype(float)
    volume = df["volume"].astype(float)
    trade_index = pd.to_datetime(df["trade_date"])

    df["obv"] = ta.obv(close, volume)

    vwap_df = df.copy()
    vwap_df.index = trade_index
    df["vwap"] = ta.vwap(
        vwap_df["high"].astype(float),
        vwap_df["low"].astype(float),
        vwap_df["adj_close"].astype(float),
        vwap_df["volume"].astype(float),
    ).to_numpy()

    mfi_period = int(INDICATOR_PARAMS["mfi_period"])
    df["mfi_14"] = ta.mfi(high, low, close, volume, length=mfi_period)

    return df
