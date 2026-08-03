from __future__ import annotations

import pandas as pd
import pandas_ta as ta

from app.core.constants import INDICATOR_PARAMS
from app.features._ta_safe import safe_column, safe_series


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

    index = df.index
    df["ema_20"] = safe_series(ta.ema(close, length=ema_fast), index)
    df["ema_50"] = safe_series(ta.ema(close, length=ema_medium), index)
    df["ema_200"] = safe_series(ta.ema(close, length=ema_slow), index)
    df["sma_50"] = safe_series(ta.sma(close, length=sma_medium), index)
    df["sma_200"] = safe_series(ta.sma(close, length=sma_slow), index)

    df["adx_14"] = safe_column(ta.adx(high, low, close, length=adx_period), "ADX_", index)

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
