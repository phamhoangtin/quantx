from __future__ import annotations

import pandas as pd

from app.features.dividend_filter import calc_dividend_filter
from app.features.momentum import calc_momentum
from app.features.relative_strength import calc_relative_strength
from app.features.trend import calc_trend
from app.features.volatility import calc_volatility
from app.features.volume import calc_volume
from app.storage.repositories.indicator_repo import INDICATOR_COLUMNS


_COLUMN_LIMITS: dict[str, float] = {
    "ema_20": 1_000_000_000_000.0,
    "ema_50": 1_000_000_000_000.0,
    "ema_200": 1_000_000_000_000.0,
    "adx_14": 10_000.0,
    "rsi_14": 10_000.0,
    "macd_line": 1_000_000_000_000.0,
    "macd_signal": 1_000_000_000_000.0,
    "macd_hist": 1_000_000_000_000.0,
    "stoch_k": 10_000.0,
    "stoch_d": 10_000.0,
    "cci_20": 1_000_000.0,
    "williams_r": 10_000.0,
    "bb_upper": 1_000_000_000_000.0,
    "bb_middle": 1_000_000_000_000.0,
    "bb_lower": 1_000_000_000_000.0,
    "bb_pct_b": 10_000.0,
    "atr_14": 1_000_000_000_000.0,
    "obv": 9_000_000_000_000_000_000.0,
    "vwap": 1_000_000_000_000.0,
    "mfi_14": 10_000.0,
    "rs_score_6m": 1_000_000.0,
    "rs_rank": 10_000_000.0,
    "dividend_yield": 10_000.0,
    "yield_vs_rfr": 10_000.0,
}


def build_indicator_frame(
    price_df: pd.DataFrame,
    *,
    benchmark_df: pd.DataFrame | None = None,
    dividend_df: pd.DataFrame | None = None,
    risk_free_rate: float = 0.0,
) -> pd.DataFrame:
    """
    Từ OHLCV daily -> DataFrame đúng schema indicator_daily.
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
    working_df = calc_relative_strength(working_df, benchmark_df=benchmark_df)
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

    for column, limit in _COLUMN_LIMITS.items():
        if column not in sanitized_df.columns:
            continue
        series = pd.to_numeric(sanitized_df[column], errors="coerce")
        sanitized_df[column] = series.mask(series.abs() > limit, pd.NA)

    for column in ["golden_cross", "death_cross"]:
        if column in sanitized_df.columns:
            sanitized_df[column] = sanitized_df[column].fillna(False).astype(bool)

    return sanitized_df
