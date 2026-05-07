from __future__ import annotations

import pandas as pd
import pandas_ta as ta

from app.core.constants import INDICATOR_PARAMS


def calc_trend(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    close = df["adj_close"].astype(float)
    high = df["high"].astype(float)
    low = df["low"].astype(float)

    ema_fast = int(INDICATOR_PARAMS["ema_fast"])
    ema_medium = int(INDICATOR_PARAMS["ema_medium"])
    ema_slow = int(INDICATOR_PARAMS["ema_slow"])
    adx_period = int(INDICATOR_PARAMS["adx_period"])

    df["ema_20"] = ta.ema(close, length=ema_fast)
    df["ema_50"] = ta.ema(close, length=ema_medium)
    df["ema_200"] = ta.ema(close, length=ema_slow)

    adx = ta.adx(high, low, close, length=adx_period)
    adx_column = next(column for column in adx.columns if column.startswith("ADX_"))
    df["adx_14"] = adx[adx_column]

    prev_spread = df["ema_20"].shift(1) - df["ema_50"].shift(1)
    curr_spread = df["ema_20"] - df["ema_50"]
    df["golden_cross"] = (prev_spread < 0) & (curr_spread >= 0)
    df["death_cross"] = (prev_spread > 0) & (curr_spread <= 0)

    return df
