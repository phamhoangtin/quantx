from __future__ import annotations

from enum import Enum


class Market(str, Enum):
    VN = "VN"
    US = "US"
    HK = "HK"
    SG = "SG"
    JP = "JP"


class Recommendation(str, Enum):
    BUY = "BUY"
    WATCH = "WATCH"
    AVOID = "AVOID"


MARKET_BENCHMARKS: dict[str, str] = {
    Market.VN: "VNINDEX",
    Market.US: "SPY.US",
    Market.HK: "^HSI",
    Market.SG: "^STI",
    Market.JP: "^N225",
}

# Risk-free rates (decimal) — mirrors market_config seed data
MARKET_RISK_FREE_RATES: dict[str, float] = {
    Market.VN: 0.048,
    Market.US: 0.043,
    Market.HK: 0.042,
    Market.SG: 0.037,
    Market.JP: 0.001,
}

# pandas-ta indicator params
INDICATOR_PARAMS: dict[str, int | float] = {
    # Trend
    "ema_fast": 20,
    "ema_medium": 50,
    "ema_slow": 200,
    "sma_medium": 50,
    "sma_slow": 200,
    "adx_period": 14,
    # Momentum
    "rsi_period": 14,
    "macd_fast": 12,
    "macd_slow": 26,
    "macd_signal": 9,
    "stoch_k": 14,
    "stoch_d": 3,
    "stoch_oversold_lookback": 3,   # min(stoch_k_last_3d) < 20 cho event flag
    "stoch_oversold_threshold": 20,
    "cci_period": 20,
    # Volatility
    "bb_period": 20,
    "bb_std": 2.0,
    "atr_period": 14,
    "vol_short_window": 20,
    "vol_long_window": 60,
    "trading_days_per_year": 252,
    # Volume
    "mfi_period": 14,
    "vwap_window": 20,
    "vol_avg_short": 20,
    "vol_avg_long": 60,
    # Returns / RS
    "return_1w": 5,
    "return_1m": 21,
    "return_3m": 63,
    "return_6m": 126,
    "return_1y": 252,
    "rs_short_period": 63,    # 3m
    "rs_long_period": 126,    # 6m
    # Risk
    "rolling_high_low_window": 252,    # 52w
    "abnormal_return_threshold": 0.10,  # |return_1d| > 10% → flag
    "abnormal_volume_multiplier": 5.0,  # volume > 5x avg_volume_20d
    "max_gap_pct": 0.20,                # |gap| > 20% → data_quality_flag
}

# Scoring thresholds
SCORE_BUY = 70.0
SCORE_WATCH = 50.0

# ─────────────────────────────────────────────────────────────────────────────
# VN PRICE UNIT — DB lưu nghìn-VND, serving layer chuẩn hoá về VND
#
# vnstock trả giá VN theo đơn vị nghìn-VND (FPT close = 71.6 nghĩa là 71.600 đ).
# Toàn bộ DB (price_daily, indicator_daily, market_config.liquidity_threshold)
# giữ nguyên convention đó — KHÔNG đụng cột DB, vì indicator đang freeze cho
# validation và scale lại sẽ phá backtest.
#
# Serving layer (FastAPI) nhân hệ số này lúc TRẢ RA, để frontend không phải
# biết convention nào hết. Xem AGENTS.md decision "VN price unit".
#
# CHỈ áp cho cột mang đơn vị TIỀN. Không áp cho ratio/%/rank/volume/returns.
# ─────────────────────────────────────────────────────────────────────────────
PRICE_SCALE: dict[str, int] = {
    "VN": 1000,   # nghìn-VND → VND
    "US": 1,
    "HK": 1,
    "SG": 1,
    "JP": 1,
}
DEFAULT_PRICE_SCALE = 1   # market lạ/None → không scale (an toàn hơn đoán)

# Portfolio core/sleeve — trần vốn sleeve (soft walls, xem AGENTS.md)
# sleeve_pct = sleeve_MV / total_MV tính live theo giá hiện tại.
SLEEVE_CAP_WARN = 0.10   # > 10% → cảnh báo (vàng)
SLEEVE_CAP_HARD = 0.15   # > 15% → cờ đỏ cứng

# Holding-period alarm cho sleeve: swing kỳ vọng 1-4 tuần, giữ quá ngưỡng này
# mà chưa thoát = "bag, không phải swing". Chỉ áp cho bucket='sleeve' đang mở.
SLEEVE_HOLDING_ALARM_DAYS = 40

# Default data sources per market
MARKET_DEFAULT_SOURCE: dict[str, str] = {
    Market.VN: "vnstock",
    Market.US: "yfinance",
    Market.HK: "yfinance",
    Market.SG: "yfinance",
    Market.JP: "yfinance",
}

# Hậu tố sàn gắn vào `symbol.ticker` cho mọi mã global. `symbol.ticker` là khoá duy
# nhất TOÀN hệ thống, mã VN để trần → mã global bắt buộc có hậu tố, nếu không mã US
# đè lên mã VN cùng tên (CAT, ABT, UPS, ... 49 mã S&P 500).
# .HK/.SI/.T trùng luôn hậu tố Yahoo; `.US` thì KHÔNG — YfinanceProvider cắt đi trước khi gọi.
US_TICKER_SUFFIX = ".US"
TICKER_SUFFIX: dict[str, str] = {
    Market.US: US_TICKER_SUFFIX,
    Market.HK: ".HK",
    Market.SG: ".SI",
    Market.JP: ".T",
}
