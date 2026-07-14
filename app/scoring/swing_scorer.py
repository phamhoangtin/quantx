"""
Swing scorer — short-term timing 1-4 tuần (4 binary × 25pt).

Spec (AGENTS.md Plan v2):
    rsi_pullback              : rsi_14 ∈ [40, 60]
    macd_hist_cross_positive  : đọc state column event flag (đã tính ở momentum.py)
    stoch_oversold_cross      : đọc state column event flag (đã tính ở momentum.py)
    close_above_ema20         : close > ema_20

Lý do dùng event flag từ indicator_daily thay vì recompute:
    - Indicator pipeline đã tính `macd_hist_cross_positive` so với row trước.
    - Tránh bug "đọc nhầm state cho event" (xem AGENTS.md Decisions).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


COMPONENT_WEIGHT = 25.0


@dataclass
class SwingScoreResult:
    score: float
    components: dict[str, dict[str, Any]]


def compute_swing_score(
    latest_indicator: dict[str, Any],
    latest_close: float | None,
) -> SwingScoreResult:
    rsi_14 = _as_float(latest_indicator.get("rsi_14"))
    ema_20 = _as_float(latest_indicator.get("ema_20"))
    macd_hist = _as_float(latest_indicator.get("macd_hist"))
    macd_cross = _as_bool(latest_indicator.get("macd_hist_cross_positive"))
    stoch_cross = _as_bool(latest_indicator.get("stoch_oversold_cross"))
    stoch_k = _as_float(latest_indicator.get("stoch_k"))
    stoch_d = _as_float(latest_indicator.get("stoch_d"))
    latest_close_value = _as_float(latest_close)

    rsi_pullback = rsi_14 is not None and 40.0 <= rsi_14 <= 60.0
    macd_event = bool(macd_cross)
    stoch_event = bool(stoch_cross)
    close_above_ema20 = (
        latest_close_value is not None
        and ema_20 is not None
        and latest_close_value > ema_20
    )

    components: dict[str, dict[str, Any]] = {
        "rsi_pullback": {
            "passed": bool(rsi_pullback),
            "weight": COMPONENT_WEIGHT,
            "rsi_14": rsi_14,
        },
        "macd_hist_cross_positive": {
            "passed": macd_event,
            "weight": COMPONENT_WEIGHT,
            "macd_hist": macd_hist,
        },
        "stoch_oversold_cross": {
            "passed": stoch_event,
            "weight": COMPONENT_WEIGHT,
            "stoch_k": stoch_k,
            "stoch_d": stoch_d,
        },
        "close_above_ema20": {
            "passed": bool(close_above_ema20),
            "weight": COMPONENT_WEIGHT,
            "close": latest_close_value,
            "ema_20": ema_20,
        },
    }
    score = round(
        sum(item["weight"] for item in components.values() if item["passed"]),
        2,
    )
    return SwingScoreResult(score=score, components=components)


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
