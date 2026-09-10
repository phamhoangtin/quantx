"""
Position scorer — nhánh `growth` (US/HK/SG/JP).

`growth` chưa từng có test. Nó là mirror của `income` nhưng 2 component cuối khác:
  - rs_strong      : rs_score_6m > 0 AND rs_rank_6m >= 70   (AND, không phải OR)
  - risk_acceptable: (volatility_60d × √252) < 0.60 AND distance_52w_high > -0.25

Khoá: biên `>` / `>=` / `<` (đúng ngưỡng phải xử lý đúng chiều), volatility so
SAU khi annualize, variant lạ → fallback 'income', NaN/None không làm vỡ.
"""
from __future__ import annotations

import numpy as np
import pytest

from app.scoring.position_scorer import (
    ADX_THRESHOLD,
    GROWTH_DISTANCE_52W_HIGH_MIN,
    GROWTH_RS_RANK_MIN,
    GROWTH_VOL_MAX_ANNUAL,
    compute_position_score,
)

# volatility_60d (daily) mà annualize xong = 0.30 < 0.60 → risk_acceptable pass phần vol
_DAILY_VOL_OK = 0.30 / np.sqrt(252.0)
# annualize xong = 0.70 > 0.60 → fail
_DAILY_VOL_HIGH = 0.70 / np.sqrt(252.0)


def _growth_clean() -> dict[str, object]:
    """Row cho 'growth' pass cả 4 component → score 100."""
    return {
        "ema_20": 30.0,
        "ema_50": 25.0,
        "ema_200": 20.0,
        "adx_14": 30.0,
        "rs_score_6m": 0.05,
        "rs_rank_6m": 85.0,
        "ann_volatility_20d": 0.28,
        "volatility_60d": _DAILY_VOL_OK,
        "distance_52w_high": -0.05,
    }


def _score(overrides: dict[str, object] | None = None, *, variant: str = "growth"):
    row = _growth_clean()
    if overrides:
        row.update(overrides)
    return compute_position_score(row, variant=variant)


# ── Happy path ────────────────────────────────────────────────────────────

def test_growth_all_pass_scores_100():
    res = _score()
    assert res.variant == "growth"
    assert res.score == 100.0
    assert set(res.components) == {
        "ema_alignment", "adx_strong", "rs_strong", "risk_acceptable"
    }
    assert all(c["passed"] for c in res.components.values())


def test_growth_component_keys_not_income_keys():
    res = _score()
    assert "rs_positive" not in res.components
    assert "income_yield_vs_rfr_positive" not in res.components


# ── ema_alignment ────────────────────────────────────────────────────────

def test_ema_alignment_strict_gt_equal_fails():
    # ema_20 == ema_50 → không phải '>' → fail
    res = _score({"ema_20": 25.0, "ema_50": 25.0})
    assert res.components["ema_alignment"]["passed"] is False
    assert res.score == 75.0


def test_ema_alignment_needs_full_stack():
    res = _score({"ema_50": 19.0})  # ema_50 < ema_200 → gãy
    assert res.components["ema_alignment"]["passed"] is False


# ── adx_strong ───────────────────────────────────────────────────────────

def test_adx_threshold_is_strict_gt():
    at = _score({"adx_14": ADX_THRESHOLD})       # == 25 → fail
    assert at.components["adx_strong"]["passed"] is False
    above = _score({"adx_14": ADX_THRESHOLD + 0.01})
    assert above.components["adx_strong"]["passed"] is True


# ── rs_strong (AND của 2 điều kiện) ──────────────────────────────────────

def test_rs_strong_needs_both_score_and_rank():
    only_score = _score({"rs_score_6m": 0.05, "rs_rank_6m": 50.0})
    assert only_score.components["rs_strong"]["passed"] is False

    only_rank = _score({"rs_score_6m": -0.01, "rs_rank_6m": 90.0})
    assert only_rank.components["rs_strong"]["passed"] is False


def test_rs_rank_boundary_is_gte():
    at = _score({"rs_rank_6m": float(GROWTH_RS_RANK_MIN)})   # == 70 → pass
    assert at.components["rs_strong"]["passed"] is True
    below = _score({"rs_rank_6m": float(GROWTH_RS_RANK_MIN) - 0.1})
    assert below.components["rs_strong"]["passed"] is False


def test_rs_score_boundary_is_strict_gt_zero():
    zero = _score({"rs_score_6m": 0.0})
    assert zero.components["rs_strong"]["passed"] is False


# ── risk_acceptable (annualize + AND) ────────────────────────────────────

def test_volatility_compared_after_annualization():
    # daily 0.30/√252 → ann 0.30 < 0.60 → pass
    assert _score({"volatility_60d": _DAILY_VOL_OK}).components["risk_acceptable"]["passed"] is True
    # daily 0.70/√252 → ann 0.70 > 0.60 → fail
    high = _score({"volatility_60d": _DAILY_VOL_HIGH})
    assert high.components["risk_acceptable"]["passed"] is False
    # nếu KHÔNG annualize thì 0.70/√252 ≈ 0.044 < 0.60 và test này sẽ sai chiều


def test_risk_acceptable_needs_both_vol_and_distance():
    bad_dist = _score({"distance_52w_high": GROWTH_DISTANCE_52W_HIGH_MIN - 0.01})
    assert bad_dist.components["risk_acceptable"]["passed"] is False


def test_distance_52w_high_boundary_is_strict_gt():
    at = _score({"distance_52w_high": GROWTH_DISTANCE_52W_HIGH_MIN})  # == -0.25 → fail
    assert at.components["risk_acceptable"]["passed"] is False


def test_ann_vol_limit_boundary_is_strict_lt():
    exactly = _score({"volatility_60d": GROWTH_VOL_MAX_ANNUAL / np.sqrt(252.0)})
    assert exactly.components["risk_acceptable"]["passed"] is False  # == 0.60 → fail


# ── variant fallback + robustness ───────────────────────────────────────

def test_invalid_variant_falls_back_to_income():
    res = compute_position_score(_growth_clean(), variant="momentum")
    assert res.variant == "income"
    # income đọc rs_positive + yield_vs_rfr; row growth không có yield_vs_rfr
    assert "rs_positive" in res.components
    assert res.components["income_yield_vs_rfr_positive"]["passed"] is False


@pytest.mark.parametrize("bad", [None, np.nan])
def test_missing_values_do_not_raise(bad):
    row = {k: bad for k in _growth_clean()}
    res = compute_position_score(row, variant="growth")
    assert res.score == 0.0
    assert all(c["passed"] is False for c in res.components.values())


def test_partial_row_missing_rs_rank():
    res = _score({"rs_rank_6m": None})
    assert res.components["rs_strong"]["passed"] is False
    assert res.components["ema_alignment"]["passed"] is True  # phần còn lại vẫn chấm
