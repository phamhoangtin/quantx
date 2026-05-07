from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


@dataclass
class PositionScoreResult:
    score: float
    breakdown: dict[str, Any]


def compute_position_score(latest_indicator: dict[str, Any]) -> PositionScoreResult:
    component_weight = 25.0

    ema_20 = _as_float(latest_indicator.get("ema_20"))
    ema_50 = _as_float(latest_indicator.get("ema_50"))
    ema_200 = _as_float(latest_indicator.get("ema_200"))
    adx_14 = _as_float(latest_indicator.get("adx_14"))
    rs_score_6m = _as_float(latest_indicator.get("rs_score_6m"))
    yield_vs_rfr = _as_float(latest_indicator.get("yield_vs_rfr"))

    components = {
        "ema_alignment": {
            "passed": (
                ema_20 is not None
                and ema_50 is not None
                and ema_200 is not None
                and ema_20 > ema_50 > ema_200
            ),
            "weight": component_weight,
            "ema_20": ema_20,
            "ema_50": ema_50,
            "ema_200": ema_200,
        },
        "adx_above_25": {
            "passed": adx_14 is not None and adx_14 > 25.0,
            "weight": component_weight,
            "value": adx_14,
        },
        "positive_rs_score_6m": {
            "passed": rs_score_6m is not None and rs_score_6m > 0.0,
            "weight": component_weight,
            "value": rs_score_6m,
        },
        "yield_vs_rfr_positive": {
            "passed": yield_vs_rfr is not None and yield_vs_rfr > 0.0,
            "weight": component_weight,
            "value": yield_vs_rfr,
        },
    }

    score = round(sum(item["weight"] for item in components.values() if item["passed"]), 2)
    return PositionScoreResult(score=score, breakdown=components)


def _as_float(value: Any) -> float | None:
    if value is None or pd.isna(value):
        return None
    return float(value)
