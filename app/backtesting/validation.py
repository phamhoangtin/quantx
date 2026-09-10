"""
OOS A/B validation harness.

Sinh signals đã FREEZE tại as-of date (2026-05-07), rồi đo forward return trên holdout
data (giá sau as-of, đồng bộ riêng — không recompute indicator). 4 kiểu A/B × N horizon × M commission:

    (a) cohort_vs_bench : rổ BUY/WATCH vs VNINDEX
    (b) buy_vs_avoid    : rổ BUY vs rổ AVOID (+ mỗi cái vs bench)
    (c) score_decile    : chia universe theo composite_score → forward return có tăng theo điểm?
    (d) config_variant  : re-weight composite in-memory (không re-score) → cohort thay thế vs base

Verdict chủ yếu đọc cross-sectional forward-return + hit-rate (compute_metrics là secondary
vì window ngắn 10-46 phiên nhiễu).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd

from app.core.config import settings
from app.core.constants import MARKET_RISK_FREE_RATES, SCORE_BUY, SCORE_WATCH
from app.core.logging import logger
from app.backtesting.engine import build_price_matrix, simulate_equal_weight_basket, BasketResult
from app.backtesting import report as _report
from app.storage.repositories.backtest_repo import BacktestRepository, BacktestRun
from app.storage.repositories.signal_repo import SignalRepository

BENCHMARK = "VNINDEX"


@dataclass
class ValidationOutput:
    summary_rows: list[dict] = field(default_factory=list)
    runs: list[BacktestRun] = field(default_factory=list)


def run_validation(
    conn,
    *,
    market: str = "VN",
    as_of: date = date(2026, 5, 7),
    today: date | None = None,
    horizons: tuple[int, ...] = (10, 21, 46),
    commissions_bps: tuple[float, ...] = (0.0, 35.0),
    initial_capital: float | None = None,
    variant_weights: tuple[float, float] | None = None,
    arms: tuple[str, ...] = ("a", "b", "c", "d"),
    limit: int | None = None,
    persist: bool = True,
) -> ValidationOutput:
    today = today or date.today()
    initial_capital = initial_capital or settings.backtest_initial_capital
    rf = MARKET_RISK_FREE_RATES.get(market, settings.us_risk_free_rate)

    signal_repo = SignalRepository(conn)
    bt_repo = BacktestRepository(conn)

    # ── Pre-flight ────────────────────────────────────────────
    _preflight(conn, market, as_of, max(horizons))

    cohort = signal_repo.get_cohort(as_of, market)   # tất cả recommendation
    if cohort.empty:
        raise RuntimeError(
            f"Không có signal cho {as_of} (market={market}). "
            f"Chạy calc_indicators + run_scoring --date {as_of} trước."
        )
    if limit:
        cohort = cohort.head(limit)
    cohort = cohort.copy()
    cohort["composite_score"] = cohort["composite_score"].astype(float)
    cohort["swing_score"] = cohort["swing_score"].astype(float)
    cohort["position_score"] = cohort["position_score"].astype(float)

    logger.info(
        f"[validation] as_of={as_of} cohort={len(cohort)} "
        f"({dict(cohort['recommendation'].value_counts())})"
    )

    # ── Price matrix 1 lần cho toàn cohort + benchmark ────────
    tickers = list(cohort["ticker"]) + [BENCHMARK]
    matrix = build_price_matrix(conn, tickers, str(as_of), str(today))
    if matrix.empty or BENCHMARK not in matrix.columns:
        raise RuntimeError(f"Price matrix rỗng hoặc thiếu {BENCHMARK} forward data.")
    logger.info(f"[validation] price matrix: {matrix.shape[0]} phiên × {matrix.shape[1]} cột")

    out = ValidationOutput()

    for horizon in horizons:
        for commission in commissions_bps:
            ctx = _Ctx(
                matrix=matrix, cohort=cohort, horizon=horizon, commission=commission,
                initial_capital=initial_capital, rf=rf, as_of=as_of, market=market,
                variant_weights=variant_weights,
            )
            # benchmark basket (VNINDEX) — dùng chung cho mọi arm ở horizon/commission này
            bench = _basket(ctx, [BENCHMARK])
            bench_ret = bench.stats.get("total_return")
            ctx.bench = bench
            ctx.bench_ret = bench_ret

            if "a" in arms:
                _arm_cohort_vs_bench(ctx, out)
            if "b" in arms:
                _arm_buy_vs_avoid(ctx, out)
            if "c" in arms:
                _arm_score_decile(ctx, out)
            if "d" in arms:
                _arm_config_variant(ctx, out)

    if persist:
        for run in out.runs:
            bt_repo.insert(run)
        logger.info(f"[validation] persisted {len(out.runs)} rows vào backtest_run")

    return out


# ── Context & helpers ─────────────────────────────────────────

@dataclass
class _Ctx:
    matrix: pd.DataFrame
    cohort: pd.DataFrame
    horizon: int
    commission: float
    initial_capital: float
    rf: float
    as_of: date
    market: str
    variant_weights: tuple[float, float] | None = None
    bench: BasketResult | None = None
    bench_ret: float | None = None


def _basket(ctx: _Ctx, tickers: list[str]) -> BasketResult:
    cols = [t for t in tickers if t in ctx.matrix.columns]
    sub = ctx.matrix[cols] if cols else ctx.matrix.iloc[:, :0]
    return simulate_equal_weight_basket(
        sub, hold_days=ctx.horizon, initial_capital=ctx.initial_capital,
        commission_bps=ctx.commission, risk_free_rate=ctx.rf,
    )


def _emit(ctx: _Ctx, out: ValidationOutput, *, arm: str, strategy: str,
          basket: BasketResult, tickers: list[str], extra_params: dict | None = None,
          extra_summary: dict | None = None) -> None:
    from app.backtesting.metrics import forward_return_stats
    fwd = forward_return_stats(basket.per_ticker_return, ctx.bench_ret)
    params = {
        "arm": arm, "horizon_days": ctx.horizon, "commission_bps": ctx.commission,
        "as_of": str(ctx.as_of), "benchmark": BENCHMARK, "benchmark_ret": ctx.bench_ret,
        "cohort_size": basket.n_assets, "n_dropped": basket.n_dropped,
        "realized_horizon": basket.realized_horizon, "engine": basket.engine,
        "fwd_stats": fwd, "tickers": tickers[:200],
    }
    if extra_params:
        params.update(extra_params)

    run = _report.build_run_payload(
        strategy_name=strategy, market=ctx.market, as_of=ctx.as_of,
        end_date=basket.end_date or ctx.as_of, params=params,
        basket=basket, fwd_stats=fwd, initial_capital=ctx.initial_capital,
    )
    out.runs.append(run)
    out.summary_rows.append(_report.build_summary_row(
        arm=strategy, horizon=ctx.horizon, commission_bps=ctx.commission,
        basket=basket, fwd_stats=fwd, benchmark_return=ctx.bench_ret,
        extra=extra_summary,
    ))


# ── Arms ──────────────────────────────────────────────────────

def _arm_cohort_vs_bench(ctx: _Ctx, out: ValidationOutput) -> None:
    sel = ctx.cohort[ctx.cohort["recommendation"].isin(["BUY", "WATCH"])]
    tickers = list(sel["ticker"])
    if not tickers:
        logger.warning(f"[validation] arm a (H={ctx.horizon}): BUY/WATCH rỗng — skip")
        return
    basket = _basket(ctx, tickers)
    _emit(ctx, out, arm="a", strategy="AB:cohort_vs_bench", basket=basket, tickers=tickers)


def _arm_buy_vs_avoid(ctx: _Ctx, out: ValidationOutput) -> None:
    for rec in ("BUY", "AVOID"):
        sel = ctx.cohort[ctx.cohort["recommendation"] == rec]
        tickers = list(sel["ticker"])
        if not tickers:
            logger.warning(f"[validation] arm b (H={ctx.horizon}): {rec} rỗng — skip")
            continue
        basket = _basket(ctx, tickers)
        _emit(ctx, out, arm="b", strategy=f"AB:buy_vs_avoid:{rec.lower()}",
              basket=basket, tickers=tickers)


def _arm_score_decile(ctx: _Ctx, out: ValidationOutput) -> None:
    from app.backtesting.metrics import _f
    df = ctx.cohort.copy()
    if len(df) < 10:
        logger.warning(f"[validation] arm c (H={ctx.horizon}): <10 mã — skip decile")
        return

    # rank-then-qcut để survive ties (nhiều AVOID composite=0)
    ranked = df["composite_score"].rank(method="first")
    q = min(10, ranked.nunique())
    try:
        df["decile"] = pd.qcut(ranked, q=q, labels=False)
    except ValueError:
        logger.warning(f"[validation] arm c (H={ctx.horizon}): qcut lỗi — skip")
        return

    # per-ticker forward return cho toàn universe (1 basket, lấy per_ticker_return)
    all_basket = _basket(ctx, list(df["ticker"]))
    ret = all_basket.per_ticker_return
    df = df.set_index("ticker")
    df["fwd_ret"] = ret.reindex(df.index)

    decile_table = []
    for d in sorted(df["decile"].dropna().unique()):
        grp = df[df["decile"] == d]
        decile_table.append({
            "decile": int(d),
            "n": int(len(grp)),
            "mean_composite": _f(grp["composite_score"].mean()),
            "mean_fwd_ret": _f(grp["fwd_ret"].mean()),
            "median_fwd_ret": _f(grp["fwd_ret"].median()),
        })

    top = decile_table[-1]["mean_fwd_ret"]
    bottom = decile_table[0]["mean_fwd_ret"]
    spread = None if (top is None or bottom is None) else round(top - bottom, 4)
    monotonic = _is_monotonic([d["mean_fwd_ret"] for d in decile_table])

    _emit(ctx, out, arm="c", strategy="AB:score_decile", basket=all_basket,
          tickers=list(df.index),
          extra_params={"decile_table": decile_table, "top_minus_bottom": spread,
                        "monotonic_increasing": monotonic, "n_deciles": q},
          extra_summary={"top_minus_bottom": spread, "monotonic": monotonic})


def _arm_config_variant(ctx: _Ctx, out: ValidationOutput) -> None:
    if not ctx.variant_weights:
        return   # chỉ chạy khi user cấp --variant-weights
    w_s, w_p = ctx.variant_weights
    df = ctx.cohort.copy()
    df["composite2"] = w_s * df["swing_score"] + w_p * df["position_score"]

    def _rec(v):
        if v >= SCORE_BUY:
            return "BUY"
        if v >= SCORE_WATCH:
            return "WATCH"
        return "AVOID"

    df["rec2"] = df["composite2"].apply(_rec)
    sel = df[df["rec2"].isin(["BUY", "WATCH"])]
    tickers = list(sel["ticker"])
    if not tickers:
        logger.warning(
            f"[validation] arm d (H={ctx.horizon}, w={ctx.variant_weights}): "
            f"alt BUY/WATCH rỗng — skip"
        )
        return
    basket = _basket(ctx, tickers)
    _emit(ctx, out, arm="d", strategy="AB:config_variant", basket=basket, tickers=tickers,
          extra_params={"variant_weights": [w_s, w_p],
                        "base_weights": [settings.swing_weight, settings.position_weight]},
          extra_summary={"variant_weights": f"{w_s}/{w_p}"})


def _is_monotonic(vals: list) -> bool:
    clean = [v for v in vals if v is not None]
    return len(clean) >= 2 and all(clean[i] <= clean[i + 1] for i in range(len(clean) - 1))


def _preflight(conn, market: str, as_of: date, max_horizon: int) -> None:
    # look-ahead guard: indicator không được vượt as_of
    row = conn.execute(
        "SELECT MAX(calc_date) FROM indicator_daily WHERE calc_date > ?", [str(as_of)]
    ).fetchone()
    if row and row[0]:
        raise RuntimeError(
            f"LOOK-AHEAD: indicator_daily có calc_date={row[0]} > as_of={as_of}. "
            f"Signals đã bị nhiễm forward data — không validate được."
        )
    # benchmark phải có đủ forward rows
    n = conn.execute(
        "SELECT COUNT(*) FROM price_daily WHERE ticker=? AND trade_date>?",
        [BENCHMARK, str(as_of)],
    ).fetchone()[0]
    if n < max_horizon:
        raise RuntimeError(
            f"{BENCHMARK} chỉ có {n} forward rows < max horizon {max_horizon}. "
            f"Chạy sync_prices_vn.py trước."
        )
