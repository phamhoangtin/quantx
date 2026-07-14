from __future__ import annotations

import pandas as pd
import pandas_ta as ta

from app.core.constants import INDICATOR_PARAMS


def calc_trend(df: pd.DataFrame) -> pd.DataFrame:
    """
    Trend indicators (dùng adj_close):
        ema_20, ema_50, ema_200, sma_50, sma_200, adx_14
        ema20_above_ema50, ema50_above_ema200, trend_alignment_flag (state flags)
    """
    df = df.copy()

    close = df["adj_close"].astype(float)
    high = df["high"].astype(float)
    low = df["low"].astype(float)

    ema_fast = int(INDICATOR_PARAMS["ema_fast"])
    ema_medium = int(INDICATOR_PARAMS["ema_medium"])
    ema_slow = int(INDICATOR_PARAMS["ema_slow"])
    sma_medium = int(INDICATOR_PARAMS["sma_medium"])
    sma_slow = int(INDICATOR_PARAMS["sma_slow"])
    adx_period = int(INDICATOR_PARAMS["adx_period"])

    df["ema_20"] = ta.ema(close, length=ema_fast)
    df["ema_50"] = ta.ema(close, length=ema_medium)
    df["ema_200"] = ta.ema(close, length=ema_slow)
    df["sma_50"] = ta.sma(close, length=sma_medium)
    df["sma_200"] = ta.sma(close, length=sma_slow)

    adx = ta.adx(high, low, close, length=adx_period)
    adx_column = next(column for column in adx.columns if column.startswith("ADX_"))
    df["adx_14"] = adx[adx_column]

    df["ema20_above_ema50"] = (df["ema_20"] > df["ema_50"]).where(
        df[["ema_20", "ema_50"]].notna().all(axis=1),
        other=pd.NA,
    )
    df["ema50_above_ema200"] = (df["ema_50"] > df["ema_200"]).where(
        df[["ema_50", "ema_200"]].notna().all(axis=1),
        other=pd.NA,
    )
    df["trend_alignment_flag"] = (
        (df["ema_20"] > df["ema_50"]) & (df["ema_50"] > df["ema_200"])
    ).where(
        df[["ema_20", "ema_50", "ema_200"]].notna().all(axis=1),
        other=pd.NA,
    )

    return df
