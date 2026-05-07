from __future__ import annotations

import pandas as pd
import pandas_ta as ta

from app.core.constants import INDICATOR_PARAMS


def calc_volatility(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    close = df["adj_close"].astype(float)
    high = df["high"].astype(float)
    low = df["low"].astype(float)

    bb_period = int(INDICATOR_PARAMS["bb_period"])
    bb_std = float(INDICATOR_PARAMS["bb_std"])
    atr_period = int(INDICATOR_PARAMS["atr_period"])

    bbands = ta.bbands(close, length=bb_period, std=bb_std)
    bb_upper_column = next(column for column in bbands.columns if column.startswith("BBU_"))
    bb_middle_column = next(column for column in bbands.columns if column.startswith("BBM_"))
    bb_lower_column = next(column for column in bbands.columns if column.startswith("BBL_"))
    bb_pct_column = next(column for column in bbands.columns if column.startswith("BBP_"))

    df["bb_upper"] = bbands[bb_upper_column]
    df["bb_middle"] = bbands[bb_middle_column]
    df["bb_lower"] = bbands[bb_lower_column]
    df["bb_pct_b"] = bbands[bb_pct_column]
    df["atr_14"] = ta.atr(high, low, close, length=atr_period)

    return df
