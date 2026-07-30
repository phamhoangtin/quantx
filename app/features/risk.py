"""
Risk features — drawdown / 52w extremes / abnormal flags / data quality.

Lưu ý:
    - Dùng `adj_close` cho rolling high/low + drawdown để loại false-signal ngày
      ex-dividend (đặc biệt VN). Gap_pct vẫn dùng raw `open` vs `prev_close` để
      bắt đúng ý nghĩa "qua đêm".
    - data_quality_flag = TRUE khi có gap bất thường, missing data, hoặc
      abnormal return + abnormal volume cùng ngày.
"""
from __future__ import annotations

import pandas as pd

from app.core.constants import INDICATOR_PARAMS


def calc_risk(df: pd.DataFrame) -> pd.DataFrame:
    """
    Risk indicators (~10 cột):
        rolling_high_252d, rolling_low_252d
        distance_52w_high, distance_52w_low, current_drawdown
        max_drawdown_252d
        gap_pct
        abnormal_return_flag, abnormal_volume_flag, data_quality_flag
    """
    df = df.copy()
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    df = df.sort_values("trade_date").reset_index(drop=True)

    adj_close = df["adj_close"].astype(float)
    raw_close = df["close"].astype(float)
    open_ = df["open"].astype(float)
    volume = df["volume"].astype(float)

    window = int(INDICATOR_PARAMS["rolling_high_low_window"])
    abn_return_threshold = float(INDICATOR_PARAMS["abnormal_return_threshold"])
    abn_volume_multiplier = float(INDICATOR_PARAMS["abnormal_volume_multiplier"])
    max_gap = float(INDICATOR_PARAMS["max_gap_pct"])

    # Rolling high/low — dùng adj_close
    rolling_high = adj_close.rolling(window=window, min_periods=window).max()
    rolling_low = adj_close.rolling(window=window, min_periods=window).min()
    df["rolling_high_252d"] = rolling_high
    df["rolling_low_252d"] = rolling_low
    df["distance_52w_high"] = ((adj_close - rolling_high) / rolling_high).where(rolling_high > 0)
    df["distance_52w_low"] = ((adj_close - rolling_low) / rolling_low).where(rolling_low > 0)

    # Current drawdown == distance_52w_high (alias để LLM/UI dùng tên semantic hơn)
    df["current_drawdown"] = df["distance_52w_high"]

    # Max drawdown trong window 252d:
    # với mỗi ngày t, max_dd_t = min over s<=t in window của (close_s - peak_to_s) / peak_to_s
    # Dùng cumulative high reset theo cửa sổ trượt — closed form không trivial trên rolling.
    # Approximation: rolling drawdown_252 = min over window của (close - rolling_max_so_far_in_window) / rolling_max
    rolling_dd = (adj_close - rolling_high) / rolling_high
    df["max_drawdown_252d"] = rolling_dd.rolling(
        window=window, min_periods=window
    ).min().where(rolling_high > 0)

    # Gap_pct — dùng raw OHLC
    prev_close = raw_close.shift(1)
    df["gap_pct"] = ((open_ - prev_close) / prev_close).where(prev_close > 0)

    # Abnormal flags (today only)
    daily_return = adj_close.pct_change()
    df["abnormal_return_flag"] = (
        daily_return.abs() > abn_return_threshold
    ).where(daily_return.notna(), other=pd.NA)

    avg_volume_20d = volume.rolling(window=20, min_periods=20).mean()
    df["abnormal_volume_flag"] = (
        volume > (avg_volume_20d * abn_volume_multiplier)
    ).where(avg_volume_20d.notna() & (avg_volume_20d > 0), other=pd.NA)

    # Stale / frozen-price guard (P0) — bắt mã sắp đình chỉ trước khi avg_value_20d (MA20,
    # trễ ~20 phiên) kịp rớt dưới liquidity threshold. Mã kẹt trần/sàn rồi treo có:
    #   - volume = 0 nhiều phiên gần nhất, HOẶC
    #   - adj_close đứng im (không đổi) nhiều phiên liên tiếp.
    # → vol đo được thấp GIẢ, sẽ đánh lừa low-vol factor. Loại qua data_quality_flag.
    stale_window = 5
    vol_zero_recent = (volume == 0).rolling(window=stale_window, min_periods=3).sum()
    flat_close_recent = adj_close.diff().eq(0).rolling(window=stale_window, min_periods=3).sum()
    stale_price = ((vol_zero_recent >= 3) | (flat_close_recent >= 4)).fillna(False)

    # Data quality flag — trigger khi có sign rõ ràng:
    #   1) gap > max_gap (split chưa adjust hoặc data error)
    #   2) abnormal_return AND abnormal_volume cùng ngày (event ngày đó)
    #   3) stale/frozen price (P0 guard — mã đình chỉ/treo)
    gap_extreme = (df["gap_pct"].abs() > max_gap).fillna(False)
    abnormal_return = df["abnormal_return_flag"].astype("boolean").fillna(False)
    abnormal_volume = df["abnormal_volume_flag"].astype("boolean").fillna(False)
    df["data_quality_flag"] = (
        gap_extreme | (abnormal_return & abnormal_volume) | stale_price
    ).astype("boolean")

    return df
