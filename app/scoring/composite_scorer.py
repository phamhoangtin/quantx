"""
Composite scorer — kết hợp swing + position score, ghi `score_components` JSON.

`score_components` (xem AGENTS.md):

    {
      "swing":     {<component_name>: {passed, weight, ...}, "total": float},
      "position":  {<component_name>: {passed, weight, ...}, "total": float, "variant": "income"|"growth"},
      "filters_passed":   bool,
      "filter_failures":  list[str],
      "filter_details":   dict,
      "hurst": null  // sẽ fill sau ở run_scoring.py cho BUY/WATCH list
    }

LLM explainer dùng JSON này để giải thích "tại sao mã được chọn".
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core.config import settings
from app.core.constants import Recommendation, SCORE_BUY, SCORE_WATCH
from app.scoring.position_scorer import PositionScoreResult
from app.scoring.risk_filter import FilterResult
from app.scoring.swing_scorer import SwingScoreResult


@dataclass
class SignalResult:
    ticker: str
    market: str
    swing_score: float
    position_score: float
    composite_score: float
    recommendation: str
    score_components: dict[str, Any]


def compute_composite(
    *,
    ticker: str,
    market: str,
    swing_result: SwingScoreResult,
    position_result: PositionScoreResult,
    filter_result: FilterResult,
) -> SignalResult:
    """
    Kết hợp swing + position. Nếu hard filter fail → composite_score = 0,
    recommendation = AVOID, scores breakdown vẫn ghi đầy đủ để debug.
    """
    swing_score = round(swing_result.score, 2)
    position_score = round(position_result.score, 2)

    if not filter_result.passed:
        composite_score = 0.0
        recommendation = Recommendation.AVOID.value
    else:
        composite_score = round(
            settings.swing_weight * swing_score + settings.position_weight * position_score,
            2,
        )
        if composite_score >= SCORE_BUY:
            recommendation = Recommendation.BUY.value
        elif composite_score >= SCORE_WATCH:
            recommendation = Recommendation.WATCH.value
        else:
            recommendation = Recommendation.AVOID.value

    score_components: dict[str, Any] = {
        "swing": {
            **swing_result.components,
            "total": swing_score,
        },
        "position": {
            **position_result.components,
            "total": position_score,
            "variant": position_result.variant,
        },
        "weights": {
            "swing": settings.swing_weight,
            "position": settings.position_weight,
        },
        "filters_passed": filter_result.passed,
        "filter_failures": filter_result.failures,
        "filter_details": filter_result.details,
        "hurst": None,
    }

    return SignalResult(
        ticker=ticker,
        market=market,
        swing_score=swing_score,
        position_score=position_score,
        composite_score=composite_score,
        recommendation=recommendation,
        score_components=score_components,
    )
