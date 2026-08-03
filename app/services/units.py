"""
Chuẩn hoá đơn vị tiền ở SERVING LAYER.

DB lưu giá VN theo nghìn-VND (convention của vnstock). Frontend không nên biết
điều đó — nên serving layer nhân `PRICE_SCALE[market]` lúc trả ra, và CHỈ ở đó.

Nguyên tắc: scale đúng cột mang đơn vị TIỀN, không đụng gì khác.
    scale được   : giá, đường trung bình giá, band, ATR, VWAP, đỉnh/đáy 52w,
                   giá trị giao dịch (avg_value = giá × khối lượng)
    KHÔNG scale  : ratio, %, rank, flag, volume (số cổ phiếu), returns,
                   RSI/ADX/Stoch/CCI/MFI, bb_pct_b, bb_width, atr_pct,
                   volatility, drawdown, distance_*, rs_*

Chỗ này KHÔNG được dùng trong pipeline tính toán (calc_indicators, scoring,
backtest) — những chỗ đó phải giữ nguyên nghìn-VND để khớp với dữ liệu đã lưu
và với `market_config.liquidity_threshold`.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.core.constants import DEFAULT_PRICE_SCALE, PRICE_SCALE

# Cột `indicator_daily` mang đơn vị tiền → phải scale.
#
# ─────────────────────────────────────────────────────────────────────────────
# TIÊU CHÍ: scale theo BẢN CHẤT ĐƠN VỊ của con số, KHÔNG theo vị trí hiển thị.
#
# Hỏi đúng một câu: "đổi đơn vị tiền thì con số này có đổi theo không?"
#   có  → là tiền → vào danh sách  (giá, MA, band, ATR, VWAP, đỉnh/đáy, avg_value)
#   không → ratio/%/rank/đếm       (RSI, ADX, bb_pct_b, atr_pct, volume, returns)
#
# KHÔNG được quyết định dựa trên "nó nằm cạnh cột nào trên màn hình". Nhóm hiển
# thị là chuyện của frontend và sẽ đổi; đơn vị của dữ liệu thì không.
# ─────────────────────────────────────────────────────────────────────────────
#
# Lưu ý tên cột thật trong schema: đỉnh/đáy 52 tuần là `rolling_high_252d` /
# `rolling_low_252d` (không phải `high_52w`/`low_52w`).
MONEY_INDICATOR_COLUMNS: frozenset[str] = frozenset({
    # Trend — đường trung bình giá
    "ema_20", "ema_50", "ema_200",
    "sma_50", "sma_200",
    # Momentum — MACD là HIỆU CỦA HAI EMA GIÁ → mang đơn vị giá.
    # (`macd_hist` = macd_line - macd_signal, cũng vậy.)
    "macd_line", "macd_signal", "macd_hist",
    # Volatility — band + biên độ tuyệt đối.
    # `bb_middle` là SMA20 của giá, cùng đơn vị với upper/lower.
    "bb_upper", "bb_middle", "bb_lower",
    "atr_14",
    # Volume — VWAP là giá; avg_value là TIỀN (giá × khối lượng)
    "vwap_20d",
    "avg_value_20d", "avg_value_60d",
    # Risk — đỉnh/đáy 252 phiên là mức giá
    "rolling_high_252d", "rolling_low_252d",
})

# Cột giá trong 1 bar OHLCV.
MONEY_PRICE_COLUMNS: tuple[str, ...] = (
    "open", "high", "low", "close", "adj_close", "prev_close",
)


def get_price_scale(market: str | None) -> int:
    """Hệ số nhân cho market. Market lạ/None → 1 (không scale)."""
    if market is None:
        return DEFAULT_PRICE_SCALE
    return PRICE_SCALE.get(market.upper(), DEFAULT_PRICE_SCALE)


def to_number(value: Any) -> Any:
    """
    Decimal → float; giữ nguyên mọi thứ khác.

    DuckDB trả `Decimal` cho cột DECIMAL. Nếu để nguyên, FastAPI serialize thành
    **chuỗi** JSON ("74.9963") chứ không phải số — FE nhận string, và mọi phép
    scale ở đây cũng trượt vì `isinstance(Decimal, float)` là False.
    """
    if isinstance(value, Decimal):
        return float(value)
    return value


def scale_money(value: Any, scale: int) -> Any:
    """
    Nhân giá trị tiền. None giữ nguyên None.

    Luôn chuẩn hoá Decimal → float, kể cả khi scale = 1, để kiểu trả về đồng
    nhất giữa các market (VN vs US) và JSON luôn là số.
    """
    value = to_number(value)
    if value is None or scale == 1:
        return value
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return value
    return value * scale


def scale_price_row(
    row: dict[str, Any] | None,
    scale: int,
    columns: tuple[str, ...] = MONEY_PRICE_COLUMNS,
) -> dict[str, Any] | None:
    """Scale các cột giá trong 1 bar OHLCV. `volume` KHÔNG đụng tới."""
    if row is None:
        return None
    return {
        k: (scale_money(v, scale) if k in columns else to_number(v))
        for k, v in row.items()
    }


def scale_indicator_row(
    row: dict[str, Any] | None, scale: int
) -> dict[str, Any] | None:
    """
    Scale đúng các cột tiền trong 1 row `indicator_daily`.

    Cột không phải tiền vẫn được Decimal → float (không đổi giá trị) để JSON
    trả số thay vì chuỗi.
    """
    if row is None:
        return None
    return {
        k: (scale_money(v, scale) if k in MONEY_INDICATOR_COLUMNS else to_number(v))
        for k, v in row.items()
    }
