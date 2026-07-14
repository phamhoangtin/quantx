from __future__ import annotations

import numpy as np
import pandas as pd
import pandas_ta as ta

from app.core.constants import INDICATOR_PARAMS


def calc_volatility(df: pd.DataFrame) -> pd.DataFrame:
    """
    Volatility indicators (dùng adj_close):
        bb_upper, bb_middle, bb_lower, bb_pct_b, bb_width
        atr_14, atr_pct
        volatility_20d, volatility_60d, ann_volatility_20d
    """
    df = df.copy()

    close = df["adj_close"].astype(float)
    high = df["high"].astype(float)
    low = df["low"].astype(float)

    bb_period = int(INDICATOR_PARAMS["bb_period"])
    bb_std = float(INDICATOR_PARAMS["bb_std"])
    atr_period = int(INDICATOR_PARAMS["atr_period"])
    vol_short = int(INDICATOR_PARAMS["vol_short_window"])
    vol_long = int(INDICATOR_PARAMS["vol_long_window"])
    trading_days = int(INDICATOR_PARAMS["trading_days_per_year"])

    bbands = ta.bbands(close, length=bb_period, std=bb_std)
    bb_upper_column = next(column for column in bbands.columns if column.startswith("BBU_"))
    bb_middle_column = next(column for column in bbands.columns if column.startswith("BBM_"))
    bb_lower_column = next(column for column in bbands.columns if column.startswith("BBL_"))
    bb_pct_column = next(column for column in bbands.columns if column.startswith("BBP_"))

    df["bb_upper"] = bbands[bb_upper_column]
    df["bb_middle"] = bbands[bb_middle_column]
    df["bb_lower"] = bbands[bb_lower_column]
    df["bb_pct_b"] = bbands[bb_pct_column]
    df["bb_width"] = (df["bb_upper"] - df["bb_lower"]) / df["bb_middle"]

    df["atr_14"] = ta.atr(high, low, close, length=atr_period)
    df["atr_pct"] = (df["atr_14"] / close).where(close > 0)

    daily_returns = close.pct_change()
    df["volatility_20d"] = daily_returns.rolling(window=vol_short, min_periods=vol_short).std()
    df["volatility_60d"] = daily_returns.rolling(window=vol_long, min_periods=vol_long).std()
    df["ann_volatility_20d"] = df["volatility_20d"] * np.sqrt(trading_days)

    return df
