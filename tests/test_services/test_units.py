"""
Chốt ranh giới "cột nào là TIỀN" của serving layer.

DB giữ giá VN theo nghìn-VND; `app/services/units.py` là chỗ DUY NHẤT quy về VND
lúc trả ra. Hai kiểu sai đều im lặng và đều lệch 1000 lần:

    scale thiếu  → FE hiện 71.6 đ thay vì 71.600 đ
    scale thừa   → `atr_pct` 0.03 thành 30.0, `bb_pct_b` 0.5 thành 500

Test này khoá danh sách cột theo BẢN CHẤT ĐƠN VỊ, không theo vị trí hiển thị —
đúng tiêu chí ghi trong docstring của `units.py`.
"""
from __future__ import annotations

from decimal import Decimal

from app.services.units import (
    MONEY_INDICATOR_COLUMNS,
    get_price_scale,
    scale_indicator_row,
    scale_money,
    scale_price_row,
    to_number,
)


# ── get_price_scale ──────────────────────────────────────────────────────────

def test_vn_nhan_1000_cac_market_khac_giu_nguyen() -> None:
    assert get_price_scale("VN") == 1000
    for market in ("US", "HK", "SG", "JP"):
        assert get_price_scale(market) == 1


def test_market_la_hoac_none_khong_scale() -> None:
    """Đoán bừa hệ số cho market lạ nguy hiểm hơn là không scale."""
    assert get_price_scale(None) == 1
    assert get_price_scale("XX") == 1


def test_market_khong_phan_biet_hoa_thuong() -> None:
    assert get_price_scale("vn") == 1000


# ── Decimal → float (bug JSON trả chuỗi) ─────────────────────────────────────

def test_decimal_luon_thanh_float_ke_ca_khi_scale_1() -> None:
    """
    DuckDB trả Decimal cho cột DECIMAL; FastAPI serialize Decimal thành CHUỖI.
    Kiểu trả về phải đồng nhất giữa VN (scale 1000) và US (scale 1).
    """
    assert isinstance(to_number(Decimal("74.9963")), float)

    us = scale_money(Decimal("74.9963"), 1)
    assert isinstance(us, float) and us == 74.9963

    vn = scale_money(Decimal("71.6"), 1000)
    assert isinstance(vn, float) and vn == 71600.0


def test_none_giu_nguyen_none_khong_thanh_0() -> None:
    """0 là giá trị có nghĩa (MACD hist) — None phải ở lại None."""
    assert scale_money(None, 1000) is None
    assert scale_price_row(None, 1000) is None
    assert scale_indicator_row(None, 1000) is None


def test_bool_va_chuoi_khong_bi_nhan() -> None:
    """`True * 1000` = 1000 — flag phải miễn nhiễm."""
    assert scale_money(True, 1000) is True
    assert scale_money("BUY", 1000) == "BUY"


# ── OHLCV ────────────────────────────────────────────────────────────────────

def test_bar_ohlcv_scale_gia_nhung_khong_dung_volume() -> None:
    """`volume` là SỐ CỔ PHIẾU, không phải tiền."""
    row = scale_price_row(
        {
            "trade_date": "2026-08-03",
            "open": 70.0, "high": 72.0, "low": 69.5,
            "close": 71.6, "adj_close": 71.6,
            "volume": 1_234_500,
        },
        1000,
    )

    assert row["close"] == 71_600.0
    assert row["adj_close"] == 71_600.0
    assert row["open"] == 70_000.0
    assert row["volume"] == 1_234_500, "volume bị scale = sai đơn vị"
    assert row["trade_date"] == "2026-08-03"


# ── indicator_daily ──────────────────────────────────────────────────────────

def _indicator_row() -> dict[str, object]:
    return {
        # tiền
        "ema_20": 70.0, "ema_50": 68.0, "ema_200": 65.0,
        "sma_50": 68.5, "sma_200": 64.0,
        "macd_line": 1.2, "macd_signal": 1.0, "macd_hist": 0.2,
        "bb_upper": 75.0, "bb_middle": 70.0, "bb_lower": 65.0,
        "atr_14": 2.5, "vwap_20d": 70.3,
        "avg_value_20d": 5_000_000.0, "avg_value_60d": 4_800_000.0,
        "rolling_high_252d": 80.0, "rolling_low_252d": 50.0,
        # KHÔNG phải tiền
        "rsi_14": 55.0, "adx_14": 27.0, "stoch_k": 80.0, "cci_20": 120.0,
        "mfi_14": 60.0, "bb_pct_b": 0.5, "bb_width": 0.14, "atr_pct": 0.035,
        "volatility_60d": 0.02, "current_drawdown": -0.12,
        "distance_52w_high": -0.10, "rs_score_6m": 0.08, "rs_rank_6m": 72.0,
        "avg_volume_20d": 1_000_000.0, "return_1m": 0.05,
        "data_quality_flag": False,
    }


def test_chi_scale_cot_tien_trong_indicator_row() -> None:
    row = _indicator_row()
    scaled = scale_indicator_row(dict(row), 1000)

    for col, value in row.items():
        if col in MONEY_INDICATOR_COLUMNS:
            assert scaled[col] == value * 1000, f"{col} là tiền, phải scale"
        else:
            assert scaled[col] == value, f"{col} KHÔNG phải tiền, không được scale"


def test_cac_cot_de_nham_lan_nhat() -> None:
    """
    Bẫy thật: `atr_14` là tiền còn `atr_pct` là %; `bb_upper` là tiền còn
    `bb_pct_b`/`bb_width` là ratio. Chúng nằm cạnh nhau trên màn hình nhưng
    khác đơn vị.
    """
    assert "atr_14" in MONEY_INDICATOR_COLUMNS
    assert "atr_pct" not in MONEY_INDICATOR_COLUMNS
    assert "bb_middle" in MONEY_INDICATOR_COLUMNS
    assert "bb_pct_b" not in MONEY_INDICATOR_COLUMNS
    assert "bb_width" not in MONEY_INDICATOR_COLUMNS


def test_macd_la_tien_vi_la_hieu_hai_ema_gia() -> None:
    """MACD = EMA12 − EMA26 của GIÁ → mang đơn vị giá, kể cả histogram."""
    for col in ("macd_line", "macd_signal", "macd_hist"):
        assert col in MONEY_INDICATOR_COLUMNS

    scaled = scale_indicator_row({"macd_hist": -0.35}, 1000)
    assert scaled["macd_hist"] == -350.0


def test_avg_value_la_tien_avg_volume_thi_khong() -> None:
    """`avg_value` = giá × khối lượng (tiền); `avg_volume` = số cổ phiếu."""
    assert "avg_value_20d" in MONEY_INDICATOR_COLUMNS
    assert "avg_volume_20d" not in MONEY_INDICATOR_COLUMNS


def test_us_khong_doi_gia_tri_nhung_van_doi_kieu() -> None:
    row = scale_indicator_row({"ema_20": Decimal("184.25"), "rsi_14": Decimal("55")}, 1)
    assert row["ema_20"] == 184.25 and isinstance(row["ema_20"], float)
    assert row["rsi_14"] == 55.0 and isinstance(row["rsi_14"], float)
