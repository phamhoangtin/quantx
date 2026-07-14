"""
Feature pipeline — orchestrate v2 indicators (~50 cột).

Mọi indicator dùng `adj_close` xuyên suốt (trừ volume metrics dùng raw close
để giữ ý nghĩa "tiền tệ" cho liquidity threshold). Warmup 400d phải được làm
phía script gọi (calc_indicators.py) — pipeline chỉ tính trên data đã pass vào.
"""
from __future__ import annotations

import pandas as pd

from app.features.dividend_filter import calc_dividend_filter
from app.features.momentum import calc_momentum
from app.features.relative_strength import calc_returns_and_rs
from app.features.risk import calc_risk
from app.features.trend import calc_trend
from app.features.volatility import calc_volatility
from app.features.volume import calc_volume
from app.storage.repositories.indicator_repo import (
    BOOLEAN_COLUMNS,
    INDICATOR_COLUMNS,
)


# Cap để loại các giá trị bất thường (overflow / divide-by-zero artifacts)
_NUMERIC_LIMITS: dict[str, float] = {
    # Trend
    "ema_20": 1e12, "ema_50": 1e12, "ema_200": 1e12,
    "sma_50": 1e12, "sma_200": 1e12,
    "adx_14": 1e4,
    # Momentum
    "rsi_14": 1e4,
    "macd_line": 1e12, "macd_signal": 1e12, "macd_hist": 1e12,
    "stoch_k": 1e4, "stoch_d": 1e4,
    "cci_20": 1e6,
    # Volatility
    "bb_upper": 1e12, "bb_middle": 1e12, "bb_lower": 1e12,
    "bb_pct_b": 1e4, "bb_width": 1e4,
    "atr_14": 1e12, "atr_pct": 1e4,
    "volatility_20d": 1e4, "volatility_60d": 1e4, "ann_volatility_20d": 1e4,
    # Volume
    "obv": 9e18,
    "vwap_20d": 1e12,
    "mfi_14": 1e4,
    "avg_volume_20d": 1e18, "avg_volume_60d": 1e18,
    "avg_value_20d": 1e18, "avg_value_60d": 1e18,
    "volume_ratio_20d": 1e6,
    # Returns / RS
    "return_1w": 1e6, "return_1m": 1e6, "return_3m": 1e6,
    "return_6m": 1e6, "return_1y": 1e6,
    "rs_score_3m": 1e6, "rs_score_6m": 1e6,
    # Risk
    "rolling_high_252d": 1e12, "rolling_low_252d": 1e12,
    "distance_52w_high": 1e4, "distance_52w_low": 1e4,
    "current_drawdown": 1e4, "max_drawdown_252d": 1e4,
    "gap_pct": 1e4,
    # Dividend
    "dividend_yield": 1e4, "yield_vs_rfr": 1e4,
}


def build_indicator_frame(
    price_df: pd.DataFrame,
    *,
    benchmark_df: pd.DataFrame | None = None,
    dividend_df: pd.DataFrame | None = None,
    risk_free_rate: float = 0.0,
) -> pd.DataFrame:
    """
    OHLCV daily -> DataFrame đúng schema indicator_daily v2.
    """
    if price_df.empty:
        return pd.DataFrame(columns=["calc_date", *INDICATOR_COLUMNS])

    working_df = price_df.copy()
    working_df["trade_date"] = pd.to_datetime(working_df["trade_date"])
    working_df = working_df.sort_values("trade_date").reset_index(drop=True)

    for column in ["open", "high", "low", "close", "adj_close", "volume"]:
        working_df[column] = pd.to_numeric(working_df[column], errors="coerce")

    working_df = calc_trend(working_df)
    working_df = calc_momentum(working_df)
    working_df = calc_volatility(working_df)
    working_df = calc_volume(working_df)
    working_df = calc_returns_and_rs(working_df, benchmark_df=benchmark_df)
    working_df = calc_risk(working_df)
    working_df = calc_dividend_filter(
        working_df,
        dividend_df=dividend_df,
        risk_free_rate=risk_free_rate,
    )

    indicator_df = working_df.rename(columns={"trade_date": "calc_date"})[
        ["calc_date", *INDICATOR_COLUMNS]
    ].copy()
    indicator_df["calc_date"] = pd.to_datetime(indicator_df["calc_date"]).dt.date
    indicator_df = _sanitize_indicator_frame(indicator_df)
    return indicator_df


def _sanitize_indicator_frame(indicator_df: pd.DataFrame) -> pd.DataFrame:
    sanitized_df = indicator_df.copy()
    sanitized_df = sanitized_df.replace([float("inf"), float("-inf")], pd.NA)

    for column, limit in _NUMERIC_LIMITS.items():
        if column not in sanitized_df.columns:
            continue
        series = pd.to_numeric(sanitized_df[column], errors="coerce")
        sanitized_df[column] = series.mask(series.abs() > limit, pd.NA)

    for column in BOOLEAN_COLUMNS:
        if column not in sanitized_df.columns:
            continue
        # Giữ NA cho boolean (DuckDB hiểu NA = NULL); chỉ cast khi có giá trị thật
        sanitized_df[column] = sanitized_df[column].astype("boolean")

    return sanitized_df
