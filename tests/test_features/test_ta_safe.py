"""
Regression cho 2 lỗi làm gãy `calc_indicators.py` ngày 2026-08-04 (395/1541 mã fail).

Lỗi: pandas-ta trả `None` khi chuỗi ngắn hơn lookback. Gán None vào DataFrame tạo
cột object → `TypeError: '>' not supported between instances of 'float' and 'NoneType'`
ở trend.py, và `AttributeError: 'NoneType' object has no attribute 'columns'` khi bóc
cột của macd/stoch/bbands/adx.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.features._ta_safe import nan_series, safe_column, safe_series
from app.features.momentum import calc_momentum
from app.features.trend import calc_trend
from app.features.volatility import calc_volatility


def _price_df(rows: int) -> pd.DataFrame:
    """OHLCV tổng hợp, giá đi lên đều — đủ hợp lệ để pandas-ta ăn."""
    close = np.linspace(10.0, 20.0, rows)
    return pd.DataFrame(
        {
            "trade_date": pd.date_range("2025-01-01", periods=rows, freq="B").date,
            "open": close,
            "high": close * 1.02,
            "low": close * 0.98,
            "close": close,
            "adj_close": close,
            "volume": np.full(rows, 100_000.0),
        }
    )


class TestSafeHelpers:
    def test_safe_series_none_thanh_nan(self) -> None:
        index = pd.RangeIndex(5)
        result = safe_series(None, index)
        assert len(result) == 5
        assert result.isna().all()
        assert result.dtype == "float64"

    def test_safe_series_giu_nguyen_ket_qua_that(self) -> None:
        original = pd.Series([1.0, 2.0, 3.0])
        assert safe_series(original, original.index) is original

    def test_safe_column_frame_none(self) -> None:
        result = safe_column(None, "ADX_", pd.RangeIndex(3))
        assert result.isna().all()

    def test_safe_column_khong_khop_prefix(self) -> None:
        """pandas-ta đổi tên cột giữa các version — không được ném StopIteration."""
        frame = pd.DataFrame({"MACD_12_26_9": [1.0, 2.0]})
        result = safe_column(frame, "ADX_", frame.index)
        assert result.isna().all()

    def test_safe_column_boc_dung_cot(self) -> None:
        frame = pd.DataFrame({"ADX_14": [10.0, 20.0], "DMP_14": [1.0, 2.0]})
        result = safe_column(frame, "ADX_", frame.index)
        assert result.tolist() == [10.0, 20.0]

    def test_nan_series_khop_index_goc(self) -> None:
        index = pd.Index([5, 9, 13])
        assert nan_series(index).index.equals(index)


class TestChuoiNganKhongVo:
    """Đúng kịch bản đã gãy: warmup nạp được ít bar hơn lookback dài nhất."""

    @pytest.mark.parametrize("rows", [5, 30, 186])
    def test_calc_trend_chuoi_ngan(self, rows: int) -> None:
        result = calc_trend(_price_df(rows))
        assert len(result) == rows
        # ema_200 chưa xác định được nhưng KHÔNG được là object/None
        assert result["ema_200"].dtype.kind == "f"
        # state flag phải là NA, không phải False bịa ra
        assert result["trend_alignment_flag"].isna().all()

    @pytest.mark.parametrize("rows", [5, 30, 186])
    def test_calc_momentum_chuoi_ngan(self, rows: int) -> None:
        result = calc_momentum(_price_df(rows))
        assert len(result) == rows
        for column in ("macd_line", "macd_signal", "macd_hist", "stoch_k", "stoch_d"):
            assert result[column].dtype.kind == "f"

    @pytest.mark.parametrize("rows", [5, 30, 186])
    def test_calc_volatility_chuoi_ngan(self, rows: int) -> None:
        result = calc_volatility(_price_df(rows))
        assert len(result) == rows
        for column in ("bb_upper", "bb_middle", "bb_lower", "atr_14"):
            assert result[column].dtype.kind == "f"

    def test_chuoi_du_dai_van_tinh_that(self) -> None:
        """Chốt chặn: fix không được biến mọi thứ thành NaN."""
        result = calc_trend(_price_df(300))
        assert result["ema_200"].notna().any()
        assert result["adx_14"].notna().any()
