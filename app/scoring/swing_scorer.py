from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass
class SwingScoreResult:
    score: float
    breakdown: dict[str, Any]


def compute_swing_score(
    latest_indicator: dict[str, Any],
    previous_indicator: dict[str, Any] | None,
    latest_close: float | None,
) -> SwingScoreResult:
    component_weight = 25.0

    ema_20 = _as_float(latest_indicator.get("ema_20"))
    ema_50 = _as_float(latest_indicator.get("ema_50"))
    rsi_14 = _as_float(latest_indicator.get("rsi_14"))
    macd_hist = _as_float(latest_indicator.get("macd_hist"))
    stoch_k = _as_float(latest_indicator.get("stoch_k"))
    stoch_d = _as_float(latest_indicator.get("stoch_d"))
    prev_macd_hist = _as_float(previous_indicator.get("macd_hist")) if previous_indicator else None
    prev_stoch_k = _as_float(previous_indicator.get("stoch_k")) if previous_indicator else None
    prev_stoch_d = _as_float(previous_indicator.get("stoch_d")) if previous_indicator else None
    latest_close_value = _as_float(latest_close)

    uptrend = ema_20 is not None and ema_50 is not None and ema_20 > ema_50
    rsi_pullback = uptrend and rsi_14 is not None and 40.0 <= rsi_14 <= 55.0
    macd_turn_positive = (
        prev_macd_hist is not None
        and macd_hist is not None
        and prev_macd_hist <= 0.0
        and macd_hist > 0.0
    )
    stoch_cross_from_oversold = (
        prev_stoch_k is not None
        and prev_stoch_d is not None
        and stoch_k is not None
        and stoch_d is not None
        and min(prev_stoch_k, prev_stoch_d) < 20.0
        and prev_stoch_k <= prev_stoch_d
        and stoch_k > stoch_d
    )
    close_above_ema20 = (
        latest_close_value is not None
        and ema_20 is not None
        and latest_close_value > ema_20
    )

    components = {
        "rsi_pullback_uptrend": {
            "passed": rsi_pullback,
            "weight": component_weight,
            "value": rsi_14,
        },
        "macd_hist_turning_positive": {
            "passed": macd_turn_positive,
            "weight": component_weight,
            "value": macd_hist,
            "previous": prev_macd_hist,
        },
        "stoch_k_cross_above_d_from_oversold": {
            "passed": stoch_cross_from_oversold,
            "weight": component_weight,
            "value_k": stoch_k,
            "value_d": stoch_d,
            "previous_k": prev_stoch_k,
            "previous_d": prev_stoch_d,
        },
        "close_above_ema20": {
            "passed": close_above_ema20,
            "weight": component_weight,
            "close": latest_close_value,
            "ema_20": ema_20,
        },
    }
    score = round(sum(item["weight"] for item in components.values() if item["passed"]), 2)
    return SwingScoreResult(score=score, breakdown=components)


def _as_float(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None
    return float(value)
