"""
6 hard filter — chốt biên và chốt điều kiện AND.

Đây là tầng quyết định mã nào bị loại THẲNG khỏi BUY/WATCH, chạy TRƯỚC scoring.
Sai một dấu `<` thành `<=` là loại oan/giữ oan hàng trăm mã mà không ném lỗi
(lần chạy 2026-08-03: filter loại 1.297 mã vì liquidity, 486 vì volatility).

Hai chỗ dễ hỏng nhất được khoá riêng:
  - filter 3 và filter 6 là AND của HAI điều kiện, không phải OR.
  - volatility so sánh sau khi ANNUALIZE (× √252), không so daily trực tiếp.
"""
from __future__ import annotations

import numpy as np
import pytest

from app.scoring.risk_filter import (
    ANN_VOL_60D_LIMIT,
    TRADING_DAYS_PER_YEAR,
    apply_hard_filters,
)


def _clean() -> dict[str, object]:
    """Row indicator sạch — không fail filter nào."""
    return {
        "avg_value_20d": 5_000_000.0,
        "distance_52w_high": -0.10,
        "current_drawdown": -0.15,
        "ema_200": 60.0,
        "volatility_60d": 0.02,          # daily → ann ≈ 0.32
        "data_quality_flag": False,
        "abnormal_return_flag": False,
        "abnormal_volume_flag": False,
    }


def _run(overrides: dict[str, object] | None = None, *, close: float | None = 70.0,
         threshold: float | None = 2_000_000.0):
    row = _clean()
    row.update(overrides or {})
    return apply_hard_filters(row, latest_close=close, liquidity_threshold=threshold)


def test_row_sach_thi_pass() -> None:
    result = _run()
    assert result.passed is True
    assert result.failures == []


# ── Filter 1: liquidity ──────────────────────────────────────────────────────

def test_thanh_khoan_duoi_nguong_bi_loai() -> None:
    assert _run({"avg_value_20d": 1_999_999.0}).failures == ["liquidity_below_threshold"]


def test_thanh_khoan_bang_dung_nguong_van_pass() -> None:
    """So sánh là `<`, không phải `<=` — đúng bằng ngưỡng thì qua."""
    assert _run({"avg_value_20d": 2_000_000.0}).passed is True


def test_threshold_none_thi_bo_qua_filter_thanh_khoan() -> None:
    """Market chưa cấu hình ngưỡng → không được loại oan cả sàn."""
    assert _run({"avg_value_20d": 1.0}, threshold=None).passed is True


# ── Filter 2: data quality ───────────────────────────────────────────────────

def test_data_quality_flag_loai_thang() -> None:
    assert "data_quality_flag" in _run({"data_quality_flag": True}).failures


# ── Filter 3: severe downtrend (AND) ─────────────────────────────────────────

def test_severe_downtrend_can_ca_hai_dieu_kien() -> None:
    """Rơi sâu từ đỉnh NHƯNG vẫn trên EMA200 → chưa loại (đang hồi)."""
    assert _run({"distance_52w_high": -0.55}, close=70.0).passed is True


def test_duoi_ema200_nhung_gan_dinh_thi_khong_loai() -> None:
    assert _run({"distance_52w_high": -0.10}, close=50.0).passed is True


def test_ca_hai_dieu_kien_cung_dung_thi_loai() -> None:
    result = _run({"distance_52w_high": -0.55}, close=50.0)
    assert "severe_downtrend" in result.failures
    assert result.details["close_below_ema200"] is True


def test_thieu_close_thi_khong_loai_theo_downtrend() -> None:
    """Không có giá để so với EMA200 → không đủ căn cứ, không loại."""
    assert _run({"distance_52w_high": -0.55}, close=None).passed is True


# ── Filter 4: current drawdown ───────────────────────────────────────────────

def test_drawdown_duoi_50pct_bi_loai() -> None:
    assert "current_drawdown_below_50pct" in _run({"current_drawdown": -0.51}).failures


def test_drawdown_dung_50pct_van_pass() -> None:
    assert _run({"current_drawdown": -0.50}).passed is True


# ── Filter 5: annualized volatility ──────────────────────────────────────────

def test_volatility_so_sanh_sau_khi_annualize() -> None:
    """
    Cột `volatility_60d` là độ lệch chuẩn THEO NGÀY. Ngưỡng 80% là THEO NĂM.
    Quên nhân √252 thì gần như không mã nào bị loại.
    """
    daily_vua_qua = (ANN_VOL_60D_LIMIT / np.sqrt(TRADING_DAYS_PER_YEAR)) * 1.01
    daily_vua_duoi = (ANN_VOL_60D_LIMIT / np.sqrt(TRADING_DAYS_PER_YEAR)) * 0.99

    qua = _run({"volatility_60d": daily_vua_qua})
    duoi = _run({"volatility_60d": daily_vua_duoi})

    assert "annualized_volatility_above_80pct" in qua.failures
    assert duoi.passed is True
    assert qua.details["ann_volatility_60d"] == pytest.approx(
        daily_vua_qua * np.sqrt(TRADING_DAYS_PER_YEAR)
    )


def test_daily_vol_5pct_chua_bi_loai() -> None:
    """0.05 × √252 ≈ 0.79 — sát ngưỡng nhưng vẫn dưới."""
    assert _run({"volatility_60d": 0.05}).passed is True


# ── Filter 6: abnormal return AND volume ─────────────────────────────────────

def test_abnormal_can_ca_return_lan_volume() -> None:
    assert _run({"abnormal_return_flag": True}).passed is True
    assert _run({"abnormal_volume_flag": True}).passed is True

    ca_hai = _run({"abnormal_return_flag": True, "abnormal_volume_flag": True})
    assert "abnormal_return_and_volume_today" in ca_hai.failures


# ── NULL/NaN + tích luỹ nhiều lỗi ────────────────────────────────────────────

def test_nan_va_none_khong_lam_vo_va_khong_loai_oan() -> None:
    """
    Mã mới list thiếu rolling 252d → NaN. NaN không được coi là "vi phạm",
    và tuyệt đối không được ném exception giữa vòng chấm 1.500 mã.
    """
    row = dict.fromkeys(_clean(), None)
    assert apply_hard_filters(
        row, latest_close=None, liquidity_threshold=2_000_000.0
    ).passed is True

    nan_row = {k: np.nan for k in _clean()}
    assert apply_hard_filters(
        nan_row, latest_close=np.nan, liquidity_threshold=2_000_000.0
    ).passed is True


def test_row_rong_khong_vo() -> None:
    assert apply_hard_filters({}, latest_close=None, liquidity_threshold=None).passed


def test_nhieu_filter_fail_thi_liet_ke_du() -> None:
    """`failures` là telemetry — phải giữ đủ lý do, không dừng ở cái đầu tiên."""
    result = _run(
        {
            "avg_value_20d": 1.0,
            "data_quality_flag": True,
            "distance_52w_high": -0.60,
            "current_drawdown": -0.70,
            "volatility_60d": 0.30,
            "abnormal_return_flag": True,
            "abnormal_volume_flag": True,
        },
        close=10.0,
    )
    assert result.passed is False
    assert set(result.failures) == {
        "liquidity_below_threshold",
        "data_quality_flag",
        "severe_downtrend",
        "current_drawdown_below_50pct",
        "annualized_volatility_above_80pct",
        "abnormal_return_and_volume_today",
    }
