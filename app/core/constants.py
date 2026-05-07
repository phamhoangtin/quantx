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
    Market.US: "SPY",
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
    "ema_fast": 20,
    "ema_medium": 50,
    "ema_slow": 200,
    "rsi_period": 14,
    "macd_fast": 12,
    "macd_slow": 26,
    "macd_signal": 9,
    "stoch_k": 14,
    "stoch_d": 3,
    "bb_period": 20,
    "bb_std": 2.0,
    "atr_period": 14,
    "adx_period": 14,
    "cci_period": 20,
    "mfi_period": 14,
    "rs_period": 126,   # ~6 months trading days
    "williams_r_period": 14,
    "obv_signal": 10,
}

# Scoring thresholds
SCORE_BUY = 70.0
SCORE_WATCH = 50.0

# Default data sources per market
MARKET_DEFAULT_SOURCE: dict[str, str] = {
    Market.VN: "vnstock",
    Market.US: "yfinance",
    Market.HK: "yfinance",
    Market.SG: "yfinance",
    Market.JP: "yfinance",
}

# yfinance ticker suffix per market (for non-US exchanges)
YFINANCE_SUFFIX: dict[str, str] = {
    Market.US: "",
    Market.HK: ".HK",
    Market.SG: ".SI",
    Market.JP: ".T",
}
