"""
Prototype scorer v2 (z-score DIST + LOWVOL) → backtest quintile portfolio, trả lời 4 câu hỏi
mà IC KHÔNG trả lời được (IC đẹp ≠ scorer dùng được):

    Q1. TOP-quintile spread trên OOS — chỗ ta thực sự giao dịch, không phải toàn phân phối.
    Q2. TURNOVER — top-quintile đổi mã nhanh không? phí 45bps round-trip (35 hoa hồng + 10 thuế bán) ăn bao nhiêu?
    Q3. ALPHA vs EQUAL-WEIGHT UNIVERSE (benchmark công bằng, KHÔNG phải VNINDEX cap-weight) SAU phí.
    Q4. TÍNH CÁCH bull/bear — return top-quintile ở UP vs DOWN month.

Thiết kế: rebalance HẰNG THÁNG, giữ 21 phiên (~1 tháng, non-overlapping → turnover & phí well-defined).
Universe pass hard-filter. Score = z(DIST) + z(LOWVOL) cross-sectional mỗi ngày (winsorize 1/99).
So v2 với OLD composite (baseline) + equal-weight universe (fair benchmark) + VNINDEX.
⚠️ Đọc OOS 2026 riêng — factor chọn trên 2024-25, khoe equity đẹp trên đó là in-sample lần 2.

Usage: python scripts/prototype_v2.py
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.logging import logger
from app.storage.database import db_session

LIQ_THR = 2_000_000.0
ANN = np.sqrt(252)
BENCH = "VNINDEX"
HOLD = 21                       # phiên giữ = 1 tháng, khớp rebalance
ROUND_TRIP_COST = 0.45          # % : 0.35 hoa hồng + 0.10 thuế bán (VN)
QUINTILE = 5


def _zscore(s):
    s = pd.to_numeric(s, errors="coerce").astype(float)
    lo, hi = s.quantile(0.01), s.quantile(0.99)
    s = s.clip(lo, hi)
    sd = s.std()
    return (s - s.mean()) / sd if sd and sd > 0 else s * 0.0


def _old_composite(d):
    rsi = pd.to_numeric(d["rsi_14"], errors="coerce")
    adx = pd.to_numeric(d["adx_14"], errors="coerce")
    rs = pd.to_numeric(d["rs_score_6m"], errors="coerce")
    close = pd.to_numeric(d["adj_close"], errors="coerce")
    ema20 = pd.to_numeric(d["ema_20"], errors="coerce")
    swing = 25.0 * (((rsi >= 40) & (rsi <= 60)).astype(float)
                    + d["macd_hist_cross_positive"].fillna(False).astype(float)
                    + d["stoch_oversold_cross"].fillna(False).astype(float)
                    + (close > ema20).astype(float))
    position = 25.0 * (d["trend_alignment_flag"].fillna(False).astype(float)
                       + (adx > 25).astype(float) + (rs > 0).astype(float))
    return 0.40 * swing + 0.60 * position


def _score_v2(d):
    return _zscore(pd.to_numeric(d["distance_52w_high"], errors="coerce")) \
        + _zscore(-pd.to_numeric(d["volatility_60d"], errors="coerce"))


def _filter_pass(d):
    av = pd.to_numeric(d["avg_value_20d"], errors="coerce")
    dist = pd.to_numeric(d["distance_52w_high"], errors="coerce")
    cd = pd.to_numeric(d["current_drawdown"], errors="coerce")
    ema200 = pd.to_numeric(d["ema_200"], errors="coerce")
    close = pd.to_numeric(d["adj_close"], errors="coerce")
    vol = pd.to_numeric(d["volatility_60d"], errors="coerce")
    dq = d["data_quality_flag"].fillna(False).astype(bool)
    ar = d["abnormal_return_flag"].fillna(False).astype(bool)
    avf = d["abnormal_volume_flag"].fillna(False).astype(bool)
    fail = ((av.notna() & (av < LIQ_THR)) | dq
            | (dist.notna() & close.notna() & ema200.notna() & (dist < -0.40) & (close < ema200))
            | (cd.notna() & (cd < -0.50)) | (vol.notna() & (vol * ANN > 0.80)) | (ar & avf))
    return ~fail


def run(start, end):
    with db_session() as conn:
        cal = [r[0] for r in conn.execute(
            "SELECT DISTINCT trade_date FROM price_daily WHERE ticker=? ORDER BY trade_date", [BENCH]
        ).fetchall()]
        seen = {}
        for i, d in enumerate(cal):
            if start <= d <= end:
                seen.setdefault((d.year, d.month), i)
        idxs = [i for i in sorted(seen.values()) if i + HOLD < len(cal)]
        bench_px = {r[0]: float(r[1]) for r in conn.execute(
            "SELECT trade_date, adj_close FROM price_daily WHERE ticker=?", [BENCH]).fetchall()}
        logger.info(f"[v2] {len(idxs)} tháng rebalance {cal[idxs[0]]}→{cal[idxs[-1]]}, hold={HOLD}p")

        prev_top: set = set()
        rows = []   # per month: dict
        for i in idxs:
            t = cal[i]
            tgt = cal[i + HOLD]
            ind = conn.execute("""
                SELECT id.*, p.adj_close FROM indicator_daily id
                JOIN symbol sym ON id.ticker=sym.ticker AND sym.market='VN'
                JOIN price_daily p ON p.ticker=id.ticker AND p.trade_date=id.calc_date
                WHERE id.calc_date=?""", [str(t)]).df()
            if ind.empty:
                continue
            ind = ind.set_index("ticker")
            ind = ind[_filter_pass(ind)]
            if len(ind) < 30:
                continue

            base = pd.to_numeric(ind["adj_close"], errors="coerce")
            fwd_px = conn.execute(
                "SELECT ticker, adj_close FROM price_daily WHERE trade_date=?", [str(tgt)]
            ).df().set_index("ticker")["adj_close"]
            fwd_px = pd.to_numeric(fwd_px, errors="coerce").reindex(base.index)
            ret = (fwd_px / base - 1.0) * 100.0
            # guard data-error extreme (mã penny adj_close≈0 → return nổ) + winsorize đuôi 1/99 per-date
            ret = ret.where(base > 0.1)
            lo, hi = ret.quantile(0.01), ret.quantile(0.99)
            ret = ret.clip(lo, hi)

            df = pd.DataFrame({"ret": ret})
            df["v2"] = _score_v2(ind)
            df["old"] = _old_composite(ind)
            df = df.dropna(subset=["ret"])

            def _quintile_ret(score_col):
                s = df[[score_col, "ret"]].dropna()
                if len(s) < QUINTILE * 5:
                    return np.nan, np.nan, set()
                q = pd.qcut(s[score_col].rank(method="first"), QUINTILE, labels=False)
                top = s[q == QUINTILE - 1]
                bot = s[q == 0]
                return float(top["ret"].mean()), float(bot["ret"].mean()), set(top.index)

            v2_top, v2_bot, top_set = _quintile_ret("v2")
            old_top, old_bot, _ = _quintile_ret("old")
            ew_all = float(df["ret"].mean())     # equal-weight universe = fair benchmark

            # turnover Q5 vs tháng trước
            if prev_top and top_set:
                turnover = 1.0 - len(top_set & prev_top) / len(top_set)
            else:
                turnover = np.nan
            prev_top = top_set

            bench_ret = (bench_px[tgt] / bench_px[t] - 1.0) * 100.0 if (t in bench_px and tgt in bench_px) else np.nan
            rows.append(dict(
                month=t, period=("2026-OOS" if t.year == 2026 else "2024-25-IS"),
                regime=("UP" if bench_ret > 0 else "DOWN"),
                v2_top=v2_top, v2_bot=v2_bot, old_top=old_top,
                ew_all=ew_all, bench=bench_ret, turnover=turnover, n=len(df),
            ))

        _report(pd.DataFrame(rows))
    return 0


def _agg(df, col):
    return np.nanmean(df[col]) if len(df) else np.nan


def _report(df):
    if df.empty:
        print("Không có dữ liệu.")
        return
    cost_per_month = _agg(df, "turnover") * ROUND_TRIP_COST   # % drag / tháng
    print("\n" + "=" * 96)
    print(f"PROTOTYPE v2 (z DIST + z LOWVOL) — quintile portfolio, rebalance hằng tháng, giữ {HOLD}p")
    print(f"phí round-trip = {ROUND_TRIP_COST}% (35bps hoa hồng + 10bps thuế bán VN)")
    print("=" * 96)

    print("\n【Q1+Q3】 RETURN THÁNG TRUNG BÌNH (%) theo period — cột ta GIAO DỊCH = v2_top")
    print(f"{'period':<14}{'n_th':>5}{'v2_TOP':>9}{'v2_bot':>9}{'v2_spread':>11}{'EW_univ':>9}"
          f"{'alpha*':>9}{'net_top':>9}{'VNINDEX':>9}")
    for period in ["2024-25-IS", "2026-OOS", None]:
        sub = df if period is None else df[df["period"] == period]
        if sub.empty:
            continue
        label = period or "ALL"
        vt, vb, ea, bn = _agg(sub, "v2_top"), _agg(sub, "v2_bot"), _agg(sub, "ew_all"), _agg(sub, "bench")
        spread = vt - vb
        alpha = vt - ea                         # alpha vs equal-weight universe (fair)
        net = vt - cost_per_month               # top return sau phí turnover
        print(f"{label:<14}{len(sub):>5}{vt:>+9.2f}{vb:>+9.2f}{spread:>+11.2f}{ea:>+9.2f}"
              f"{alpha:>+9.2f}{net:>+9.2f}{bn:>+9.2f}")
    print("  *alpha = v2_top − equal-weight universe (KHÔNG phải VNINDEX). net_top = v2_top − phí turnover.")

    print("\n【Q2】 TURNOVER & phí")
    print(f"  turnover top-quintile TB = {_agg(df,'turnover')*100:.0f}%/tháng  "
          f"→ phí ≈ {cost_per_month:.2f}%/tháng (≈ {cost_per_month*12:.1f}%/năm)")
    if cost_per_month > abs(_agg(df, "v2_top") - _agg(df, "ew_all")):
        print("  ⚠️  PHÍ > ALPHA thô → turnover ĂN HẾT edge. v2 KHÔNG dùng được ở tần suất này.")
    else:
        print("  ✓  phí < alpha thô → còn edge sau phí (xem net_top).")

    print("\n【Q4】 TÍNH CÁCH bull/bear (v2_top return TB theo regime)")
    for reg in ["UP", "DOWN"]:
        sub = df[df["regime"] == reg]
        if sub.empty:
            continue
        print(f"  {reg:<5} ({len(sub)} tháng): v2_top={_agg(sub,'v2_top'):+.2f}%  "
              f"EW_univ={_agg(sub,'ew_all'):+.2f}%  alpha={_agg(sub,'v2_top')-_agg(sub,'ew_all'):+.2f}%")
    print("  → nếu alpha dương ở CẢ up & down = quality tilt thật; nếu chỉ down = defensive.")

    print("\n【baseline】 v2_top vs OLD_top (v2 có hơn scorer cũ không?)")
    for period in ["2024-25-IS", "2026-OOS", None]:
        sub = df if period is None else df[df["period"] == period]
        if sub.empty:
            continue
        print(f"  {(period or 'ALL'):<12}: v2_top={_agg(sub,'v2_top'):+.2f}%  old_top={_agg(sub,'old_top'):+.2f}%  "
              f"Δ={_agg(sub,'v2_top')-_agg(sub,'old_top'):+.2f}%")
    print("=" * 96)
    print("ĐỌC: v2 dùng được CHỈ KHI — OOS v2_top spread dương + net_top (sau phí) > EW_univ + alpha dương cả 2 regime.")
    print("Nếu OOS spread sụp hoặc net_top < EW_univ → IC đẹp nhưng KHÔNG tradeable, quay lại thiết kế.")
    print("=" * 96 + "\n")


def parse_args():
    p = argparse.ArgumentParser(description="Prototype scorer v2 quintile backtest", epilog=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--start", type=lambda s: datetime.strptime(s, "%Y-%m-%d").date(), default=date(2024, 1, 1))
    p.add_argument("--end", type=lambda s: datetime.strptime(s, "%Y-%m-%d").date(), default=date(2026, 12, 31))
    return p.parse_args()


if __name__ == "__main__":
    a = parse_args()
    sys.exit(run(a.start, a.end))
