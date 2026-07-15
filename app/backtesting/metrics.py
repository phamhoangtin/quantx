"""
Performance metrics cho backtest / OOS validation.

Native pandas/numpy — dùng làm fallback khi vectorbt lỗi, và cho các metric
cross-sectional (forward_return_stats) mà pf.stats() không cung cấp.

Quy ước:
    - equity_curve: pd.Series index=date (ASC), value=giá trị danh mục (float), bắt đầu tại initial_capital.
    - Tất cả % trả về ở đơn vị phần trăm (vd 12.5 = +12.5%), KHÔNG phải fraction.
    - periods_per_year=252 (trading days VN/global).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def compute_metrics(
    equity_curve: pd.Series,
    *,
    risk_free_rate: float = 0.048,
    periods_per_year: int = 252,
    benchmark_curve: pd.Series | None = None,
) -> dict:
    """
    Tính metric danh mục từ equity curve.

    Lưu ý: với window ngắn (10-46 phiên) Sharpe/Sortino/CAGR annualized rất nhiễu
    — dùng làm secondary, verdict A/B chủ yếu đọc forward_return_stats.
    """
    ec = pd.Series(equity_curve).astype(float).dropna()
    n = len(ec)
    if n < 2 or ec.iloc[0] == 0:
        return _empty_metrics()

    rets = ec.pct_change().dropna()
    total_return = (ec.iloc[-1] / ec.iloc[0] - 1.0) * 100.0

    # CAGR annualized (nhiễu cho window ngắn)
    n_periods = n - 1
    if n_periods > 0 and ec.iloc[-1] > 0:
        cagr = ((ec.iloc[-1] / ec.iloc[0]) ** (periods_per_year / n_periods) - 1.0) * 100.0
    else:
        cagr = None

    rf_daily = risk_free_rate / periods_per_year
    std = rets.std()
    if std and std > 0:
        sharpe = (rets.mean() - rf_daily) / std * np.sqrt(periods_per_year)
    else:
        sharpe = None

    downside = rets[rets < rf_daily]
    dstd = downside.std()
    if dstd and dstd > 0:
        sortino = (rets.mean() - rf_daily) / dstd * np.sqrt(periods_per_year)
    else:
        sortino = None

    running_max = ec.cummax()
    drawdown = (ec / running_max - 1.0)
    max_drawdown = drawdown.min() * 100.0

    volatility = std * np.sqrt(periods_per_year) * 100.0 if std else None

    out = {
        "total_return": _f(total_return),
        "cagr": _f(cagr),
        "sharpe": _f(sharpe),
        "sortino": _f(sortino),
        "max_drawdown": _f(max_drawdown),
        "volatility": _f(volatility),
        "n_periods": int(n_periods),
        "excess_return": None,
    }

    if benchmark_curve is not None:
        bc = pd.Series(benchmark_curve).astype(float).dropna()
        if len(bc) >= 2 and bc.iloc[0] != 0:
            bench_ret = (bc.iloc[-1] / bc.iloc[0] - 1.0) * 100.0
            out["excess_return"] = _f(total_return - bench_ret)

    return out


def forward_return_stats(
    per_ticker_return: pd.Series,
    benchmark_return: float | None = None,
) -> dict:
    """
    Thống kê cross-sectional của forward return theo từng mã trong cohort.

    Args:
        per_ticker_return: Series index=ticker, value=holding-period return (%) — CÓ THỂ chứa NaN (mã bị loại).
        benchmark_return: return (%) của benchmark cùng horizon (để tính hit-rate).

    Returns:
        count, mean, median, std, pct_positive (=win_rate %), hit_rate_vs_bench (%),
        p25, p75. Tất cả return ở đơn vị %.
    """
    s = pd.Series(per_ticker_return).astype(float).dropna()
    count = int(len(s))
    if count == 0:
        return {
            "count": 0, "mean": None, "median": None, "std": None,
            "pct_positive": None, "hit_rate_vs_bench": None, "p25": None, "p75": None,
        }

    pct_positive = float((s > 0).mean() * 100.0)
    if benchmark_return is not None:
        hit_rate = float((s > benchmark_return).mean() * 100.0)
    else:
        hit_rate = None

    return {
        "count": count,
        "mean": _f(s.mean()),
        "median": _f(s.median()),
        "std": _f(s.std()) if count > 1 else None,
        "pct_positive": _f(pct_positive),
        "hit_rate_vs_bench": _f(hit_rate),
        "p25": _f(s.quantile(0.25)),
        "p75": _f(s.quantile(0.75)),
    }


def _empty_metrics() -> dict:
    return {
        "total_return": None, "cagr": None, "sharpe": None, "sortino": None,
        "max_drawdown": None, "volatility": None, "n_periods": 0, "excess_return": None,
    }


def _f(x) -> float | None:
    """Cast sang float sạch, trả None nếu NaN/None."""
    if x is None:
        return None
    try:
        xf = float(x)
    except (TypeError, ValueError):
        return None
    if pd.isna(xf):
        return None
    return xf
