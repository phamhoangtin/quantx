from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core.config import settings
from app.core.constants import Recommendation, SCORE_BUY, SCORE_WATCH
from app.scoring.position_scorer import PositionScoreResult
from app.scoring.swing_scorer import SwingScoreResult


@dataclass
class SignalResult:
    ticker: str
    market: str
    swing_score: float
    position_score: float
    composite_score: float
    recommendation: str
    breakdown: dict[str, Any]


def compute_composite(
    ticker: str,
    market: str,
    swing_result: SwingScoreResult,
    position_result: PositionScoreResult,
) -> SignalResult:
    swing_score = round(swing_result.score, 2)
    position_score = round(position_result.score, 2)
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

    return SignalResult(
        ticker=ticker,
        market=market,
        swing_score=swing_score,
        position_score=position_score,
        composite_score=composite_score,
        recommendation=recommendation,
        breakdown={
            "weights": {
                "swing": settings.swing_weight,
                "position": settings.position_weight,
            },
            "contributions": {
                "swing": round(settings.swing_weight * swing_score, 2),
                "position": round(settings.position_weight * position_score, 2),
            },
            "swing": swing_result.breakdown,
            "position": position_result.breakdown,
        },
    )
