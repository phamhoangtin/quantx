"""
Hard filters — apply TRƯỚC khi scoring.

Loại bỏ ticker khỏi BUY/WATCH list nếu thoả mãn BẤT KỲ điều kiện nào dưới đây
(xem AGENTS.md "Hard filters"):

    1. avg_value_20d < market_config.liquidity_threshold
    2. data_quality_flag = TRUE
    3. distance_52w_high < -0.40 AND close < ema_200
    4. current_drawdown < -0.50
    5. annualized volatility_60d > 0.80
    6. abnormal_return_flag AND abnormal_volume_flag (today)

Trả về `FilterResult` với danh sách lý do fail. Empty list = passed.

Nguyên tắc: hard constraint → filter, KHÔNG dùng risk penalty layer
(tránh double-counting).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd


# Ngưỡng — không expose ra Settings vì là invariant của plan v2
DRAWDOWN_FROM_HIGH_LIMIT = -0.40
DRAWDOWN_BELOW_EMA200_LIMIT = -0.40
CURRENT_DRAWDOWN_LIMIT = -0.50
ANN_VOL_60D_LIMIT = 0.80
TRADING_DAYS_PER_YEAR = 252


@dataclass
class FilterResult:
    passed: bool
    failures: list[str] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)


def apply_hard_filters(
    latest_indicator: dict[str, Any],
    *,
    latest_close: float | None,
    liquidity_threshold: float | None,
) -> FilterResult:
    """
    Apply 6 hard filters trên row indicator mới nhất.

    Args:
        latest_indicator: dict từ IndicatorRepository.get_latest()
        latest_close: close giá hôm nay (raw, để compare với ema_200)
        liquidity_threshold: ngưỡng avg_value_20d (đơn vị tiền theo market)
                             None → bỏ qua filter 1.

    Returns:
        FilterResult.passed = True nếu KHÔNG fail bất kỳ filter nào.
    """
    failures: list[str] = []
    details: dict[str, Any] = {}

    avg_value_20d = _as_float(latest_indicator.get("avg_value_20d"))
    distance_52w_high = _as_float(latest_indicator.get("distance_52w_high"))
    current_drawdown = _as_float(latest_indicator.get("current_drawdown"))
    ema_200 = _as_float(latest_indicator.get("ema_200"))
    daily_vol_60d = _as_float(latest_indicator.get("volatility_60d"))
    data_quality_flag = _as_bool(latest_indicator.get("data_quality_flag"))
    abnormal_return = _as_bool(latest_indicator.get("abnormal_return_flag"))
    abnormal_volume = _as_bool(latest_indicator.get("abnormal_volume_flag"))
    close_value = _as_float(latest_close)

    # Filter 1: liquidity
    if liquidity_threshold is not None and avg_value_20d is not None:
        details["avg_value_20d"] = avg_value_20d
        details["liquidity_threshold"] = liquidity_threshold
        if avg_value_20d < liquidity_threshold:
            failures.append("liquidity_below_threshold")

    # Filter 2: data quality
    if data_quality_flag is True:
        failures.append("data_quality_flag")

    # Filter 3: large drawdown từ 52w high AND dưới ema_200
    if (
        distance_52w_high is not None
        and close_value is not None
        and ema_200 is not None
        and distance_52w_high < DRAWDOWN_FROM_HIGH_LIMIT
        and close_value < ema_200
    ):
        details["distance_52w_high"] = distance_52w_high
        details["close_below_ema200"] = True
        failures.append("severe_downtrend")

    # Filter 4: current drawdown
    if current_drawdown is not None and current_drawdown < CURRENT_DRAWDOWN_LIMIT:
        details["current_drawdown"] = current_drawdown
        failures.append("current_drawdown_below_50pct")

    # Filter 5: high volatility (annualized)
    if daily_vol_60d is not None:
        ann_vol_60d = daily_vol_60d * np.sqrt(TRADING_DAYS_PER_YEAR)
        details["ann_volatility_60d"] = ann_vol_60d
        if ann_vol_60d > ANN_VOL_60D_LIMIT:
            failures.append("annualized_volatility_above_80pct")

    # Filter 6: abnormal return AND volume cùng ngày (today)
    if abnormal_return is True and abnormal_volume is True:
        failures.append("abnormal_return_and_volume_today")

    return FilterResult(passed=len(failures) == 0, failures=failures, details=details)


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return float(value)


def _as_bool(value: Any) -> bool | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return bool(value)
