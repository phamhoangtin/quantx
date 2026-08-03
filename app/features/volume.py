from __future__ import annotations

import pandas as pd
import pandas_ta as ta

from app.core.constants import INDICATOR_PARAMS
from app.features._ta_safe import safe_series


def calc_volume(df: pd.DataFrame) -> pd.DataFrame:
    """
    Volume indicators.

    Quy ước:
        - OBV/MFI/VWAP: pandas-ta dùng raw close (không adjust). Chấp nhận sai số nhỏ
          với volume indicators (VN có dividend nhưng volume vẫn raw).
        - avg_volume_*: trung bình raw volume.
        - avg_value_*: trung bình close * volume (đơn vị tiền, dùng raw close để
          khớp với liquidity threshold theo VND/USD/HKD/SGD/JPY).
        - volume_ratio_20d: volume hôm nay / avg_volume_20d.
    """
    df = df.copy()

    high = df["high"].astype(float)
    low = df["low"].astype(float)
    raw_close = df["close"].astype(float)
    volume = df["volume"].astype(float)
    trade_index = pd.to_datetime(df["trade_date"])

    mfi_period = int(INDICATOR_PARAMS["mfi_period"])
    vwap_window = int(INDICATOR_PARAMS["vwap_window"])
    avg_short = int(INDICATOR_PARAMS["vol_avg_short"])
    avg_long = int(INDICATOR_PARAMS["vol_avg_long"])

    df["obv"] = safe_series(ta.obv(raw_close, volume), df.index)
    df["mfi_14"] = safe_series(
        ta.mfi(high, low, raw_close, volume, length=mfi_period), df.index
    )

    typical_price = (high + low + raw_close) / 3
    pv = (typical_price * volume).rolling(window=vwap_window, min_periods=vwap_window).sum()
    vol_sum = volume.rolling(window=vwap_window, min_periods=vwap_window).sum()
    df["vwap_20d"] = (pv / vol_sum).where(vol_sum > 0)

    df["avg_volume_20d"] = volume.rolling(window=avg_short, min_periods=avg_short).mean()
    df["avg_volume_60d"] = volume.rolling(window=avg_long, min_periods=avg_long).mean()

    daily_value = raw_close * volume
    df["avg_value_20d"] = daily_value.rolling(window=avg_short, min_periods=avg_short).mean()
    df["avg_value_60d"] = daily_value.rolling(window=avg_long, min_periods=avg_long).mean()

    df["volume_ratio_20d"] = (volume / df["avg_volume_20d"]).where(df["avg_volume_20d"] > 0)

    # Drop unused trade_index reference (pandas-ta không cần)
    del trade_index
    return df
