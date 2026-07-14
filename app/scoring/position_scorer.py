"""
Position scorer — long-term quality 1-3 tháng (4 binary × 25pt).

Variant branching theo `market_config.scoring_variant`:

    'income' (VN):
        ema_alignment    : ema_20 > ema_50 > ema_200
        adx_strong       : adx_14 > 25
        rs_positive      : rs_score_6m > 0
        income           : yield_vs_rfr > 0

    'growth' (US/HK/SG/JP):
        ema_alignment    : ema_20 > ema_50 > ema_200
        adx_strong       : adx_14 > 25
        rs_strong        : rs_score_6m > 0 AND rs_rank_6m >= 70
        risk_acceptable  : volatility_60d < 0.60 (ann) AND distance_52w_high > -0.25

Variant không hợp lệ → fallback về 'income' và log warning.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd


COMPONENT_WEIGHT = 25.0
ADX_THRESHOLD = 25.0
GROWTH_RS_RANK_MIN = 70
GROWTH_VOL_MAX_ANNUAL = 0.60
GROWTH_DISTANCE_52W_HIGH_MIN = -0.25

VALID_VARIANTS = {"income", "growth"}


@dataclass
class PositionScoreResult:
    score: float
    variant: str
    components: dict[str, dict[str, Any]]


def compute_position_score(
    latest_indicator: dict[str, Any],
    *,
    variant: str,
) -> PositionScoreResult:
    if variant not in VALID_VARIANTS:
        variant = "income"

    ema_20 = _as_float(latest_indicator.get("ema_20"))
    ema_50 = _as_float(latest_indicator.get("ema_50"))
    ema_200 = _as_float(latest_indicator.get("ema_200"))
    adx_14 = _as_float(latest_indicator.get("adx_14"))
    rs_score_6m = _as_float(latest_indicator.get("rs_score_6m"))

    ema_alignment = (
        ema_20 is not None
        and ema_50 is not None
        and ema_200 is not None
        and ema_20 > ema_50 > ema_200
    )
    adx_strong = adx_14 is not None and adx_14 > ADX_THRESHOLD

    components: dict[str, dict[str, Any]] = {
        "ema_alignment": {
            "passed": bool(ema_alignment),
            "weight": COMPONENT_WEIGHT,
            "ema_20": ema_20,
            "ema_50": ema_50,
            "ema_200": ema_200,
        },
        "adx_strong": {
            "passed": bool(adx_strong),
            "weight": COMPONENT_WEIGHT,
            "adx_14": adx_14,
        },
    }

    if variant == "income":
        yield_vs_rfr = _as_float(latest_indicator.get("yield_vs_rfr"))
        components["rs_positive"] = {
            "passed": rs_score_6m is not None and rs_score_6m > 0.0,
            "weight": COMPONENT_WEIGHT,
            "rs_score_6m": rs_score_6m,
        }
        components["income_yield_vs_rfr_positive"] = {
            "passed": yield_vs_rfr is not None and yield_vs_rfr > 0.0,
            "weight": COMPONENT_WEIGHT,
            "yield_vs_rfr": yield_vs_rfr,
        }
    else:  # variant == "growth"
        rs_rank_6m = _as_float(latest_indicator.get("rs_rank_6m"))
        ann_vol_20d = _as_float(latest_indicator.get("ann_volatility_20d"))
        # volatility_60d trong indicator_daily là daily-stdev. Annualize để compare 60%.
        daily_vol_60d = _as_float(latest_indicator.get("volatility_60d"))
        ann_vol_60d = (
            daily_vol_60d * np.sqrt(252.0) if daily_vol_60d is not None else None
        )
        distance_52w_high = _as_float(latest_indicator.get("distance_52w_high"))

        rs_strong = (
            rs_score_6m is not None and rs_score_6m > 0.0
            and rs_rank_6m is not None and rs_rank_6m >= GROWTH_RS_RANK_MIN
        )
        risk_acceptable = (
            ann_vol_60d is not None and ann_vol_60d < GROWTH_VOL_MAX_ANNUAL
            and distance_52w_high is not None
            and distance_52w_high > GROWTH_DISTANCE_52W_HIGH_MIN
        )

        components["rs_strong"] = {
            "passed": bool(rs_strong),
            "weight": COMPONENT_WEIGHT,
            "rs_score_6m": rs_score_6m,
            "rs_rank_6m": rs_rank_6m,
        }
        components["risk_acceptable"] = {
            "passed": bool(risk_acceptable),
            "weight": COMPONENT_WEIGHT,
            "ann_volatility_60d": ann_vol_60d,
            "ann_volatility_20d": ann_vol_20d,
            "distance_52w_high": distance_52w_high,
        }

    score = round(
        sum(item["weight"] for item in components.values() if item["passed"]),
        2,
    )
    return PositionScoreResult(score=score, variant=variant, components=components)


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    return float(value)
