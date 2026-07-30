"""
Regime-conditional IC — GATE test: tách ALPHA khỏi DEFENSIVE BETA.

Vấn đề: OOS 2026 (5 tháng) toàn down-market → low-vol thắng & momentum thua CÓ THỂ chỉ do regime,
không phải alpha thật. Test này chia 29 as-of month thành UP vs DOWN theo forward VNINDEX return
(căn ĐÚNG horizon), rồi tính IC riêng từng regime cho low-vol, momentum, OLD composite, v5.

Đọc kết quả:
    - LOWVOL IC UP mạnh dương  → ALPHA thật (thắng cả bull) → xứng làm trụ.
    - LOWVOL IC UP ≈0/âm, chỉ dương ở DOWN → DEFENSIVE BETA (chỉ thắng khi thị trường rơi).
    - MOM/OLD IC UP dương khoẻ → "OLD failed OOS" chỉ do regime → nên REGIME-SWITCH, đừng vứt momentum.

+ Spot-check confound VN: low-vol top-quintile có phải toàn mã thanh khoản mỏng (giá đứng → vol giả thấp)?

Deterministic, dùng đúng 29 as-of month (hằng tháng 2024-2026), universe pass hard-filter.

Usage:
    python scripts/regime_ic.py --horizons 21,46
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


def _factors(d):
    """Trả dict factor (Spearman IC bất biến với monotonic transform nên single-factor dùng raw)."""
    f = {}
    f["LOWVOL"] = -pd.to_numeric(d["volatility_60d"], errors="coerce")
    f["DIST"] = pd.to_numeric(d["distance_52w_high"], errors="coerce")
    f["MOM_rs6m"] = pd.to_numeric(d["rs_score_6m"], errors="coerce")
    f["OLD_composite"] = _old_composite(d)
    f["v5_lowvol_dist"] = _zscore(-pd.to_numeric(d["volatility_60d"], errors="coerce")) \
        + _zscore(pd.to_numeric(d["distance_52w_high"], errors="coerce"))
    return f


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


def _spearman(a, b):
    df = pd.concat([a, b], axis=1).dropna()
    if len(df) < 20 or df.iloc[:, 0].nunique() < 2 or df.iloc[:, 1].nunique() < 2:
        return None
    ic = df.iloc[:, 0].corr(df.iloc[:, 1], method="spearman")
    return None if pd.isna(ic) else float(ic)


def run(start, horizons):
    with db_session() as conn:
        cal = [r[0] for r in conn.execute(
            "SELECT DISTINCT trade_date FROM price_daily WHERE ticker=? ORDER BY trade_date", [BENCH]
        ).fetchall()]
        seen = {}
        for i, d in enumerate(cal):
            if d >= start:
                seen.setdefault((d.year, d.month), i)
        idxs = [i for i in sorted(seen.values()) if i + max(horizons) < len(cal)]
        logger.info(f"[regime] {len(idxs)} as-of {cal[idxs[0]]}→{cal[idxs[-1]]} horizons={horizons}")

        bench_px = {r[0]: float(r[1]) for r in conn.execute(
            "SELECT trade_date, adj_close FROM price_daily WHERE ticker=?", [BENCH]
        ).fetchall()}

        # ic[(factor,h,regime)] = list; liq[h] = list of (lowvol_q_medval, univ_medval)
        ic: dict = {}
        liq: list = []

        for i in idxs:
            t = cal[i]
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

            facs = _factors(ind)
            base_px = pd.to_numeric(ind["adj_close"], errors="coerce")

            # liquidity confound: low-vol top-quintile vs universe (median avg_value_20d)
            vol = pd.to_numeric(ind["volatility_60d"], errors="coerce")
            av = pd.to_numeric(ind["avg_value_20d"], errors="coerce")
            thr20 = vol.quantile(0.20)
            lowvol_grp = av[vol <= thr20]
            if len(lowvol_grp) >= 5:
                liq.append((float(lowvol_grp.median()), float(av.median())))

            for h in horizons:
                tgt = cal[i + h]
                fwd_px = conn.execute(
                    "SELECT ticker, adj_close FROM price_daily WHERE trade_date=?", [str(tgt)]
                ).df().set_index("ticker")["adj_close"]
                fwd_px = pd.to_numeric(fwd_px, errors="coerce").reindex(base_px.index)
                ret = (fwd_px / base_px - 1.0) * 100.0

                # regime theo forward VNINDEX return cùng cửa sổ [t, t+h]
                if t not in bench_px or tgt not in bench_px:
                    continue
                bench_ret = bench_px[tgt] / bench_px[t] - 1.0
                regime = "UP" if bench_ret > 0 else "DOWN"

                for name, series in facs.items():
                    v = _spearman(series, ret)
                    if v is not None:
                        ic.setdefault((name, h, regime), []).append(v)

        _report(ic, horizons, liq)
    return 0


def _report(ic, horizons, liq):
    factors = ["LOWVOL", "DIST", "MOM_rs6m", "OLD_composite", "v5_lowvol_dist"]
    print("\n" + "=" * 92)
    print("REGIME-CONDITIONAL IC  —  tách ALPHA (thắng cả UP) khỏi DEFENSIVE BETA (chỉ thắng DOWN)")
    print("=" * 92)
    for h in horizons:
        # đếm regime
        n_up = len(ic.get(("LOWVOL", h, "UP"), []))
        n_dn = len(ic.get(("LOWVOL", h, "DOWN"), []))
        print(f"\n── HORIZON {h} phiên   (UP months={n_up}, DOWN months={n_dn}) " + "─" * 24)
        print(f"{'factor':<18}{'IC_UP':>9}{'IC_DOWN':>10}{'Δ(up-dn)':>10}   verdict")
        for fac in factors:
            up = np.array(ic.get((fac, h, "UP"), []))
            dn = np.array(ic.get((fac, h, "DOWN"), []))
            ic_up = up.mean() if up.size else np.nan
            ic_dn = dn.mean() if dn.size else np.nan
            delta = ic_up - ic_dn if not (np.isnan(ic_up) or np.isnan(ic_dn)) else np.nan
            print(f"{fac:<18}{ic_up:>+9.4f}{ic_dn:>+10.4f}{delta:>+10.4f}   {_verdict(fac, ic_up, ic_dn)}")

    print("\n" + "-" * 92)
    print("SPOT-CHECK confound thanh khoản (low-vol có phải toàn mã mỏng → vol giả thấp?):")
    if liq:
        arr = np.array(liq)
        lv_med = np.median(arr[:, 0]); uv_med = np.median(arr[:, 1])
        ratio = lv_med / uv_med if uv_med else np.nan
        print(f"  median avg_value_20d: low-vol top-quintile = {lv_med:,.0f} nghìn-VND | "
              f"universe = {uv_med:,.0f} | tỷ lệ = {ratio:.2f}×")
        if ratio < 0.5:
            print("  ⚠️  low-vol quintile thanh khoản THẤP hơn nhiều → NGHI staleness/giá đứng làm vol giả thấp.")
        elif ratio > 1.5:
            print("  ✓  low-vol quintile thanh khoản CAO hơn → KHÔNG phải confound mỏng (yên tâm).")
        else:
            print("  ~  thanh khoản tương đương → confound mỏng không rõ rệt.")
    print("=" * 92)
    print("Gate: nếu LOWVOL IC_UP vẫn mạnh dương → alpha, redesign có cơ sở.")
    print("      nếu LOWVOL chỉ dương ở DOWN & MOM dương ở UP → REGIME-SWITCH (low-vol risk-off, mom risk-on).")
    print("=" * 92 + "\n")


def _verdict(fac, ic_up, ic_dn):
    if np.isnan(ic_up) or np.isnan(ic_dn):
        return "n/a"
    strong = 0.03
    if fac in ("LOWVOL", "v5_lowvol_dist"):
        if ic_up >= strong and ic_dn >= strong:
            return "★ ALPHA (thắng cả 2 regime)"
        if ic_up < 0.01 <= ic_dn:
            return "⚠ DEFENSIVE BETA (chỉ DOWN)"
        if ic_up >= strong:
            return "· dương UP (tốt)"
        return "~ yếu/hỗn hợp"
    else:  # momentum family
        if ic_up >= strong and ic_dn < 0:
            return "↔ REGIME victim (mạnh UP, gãy DOWN)"
        if ic_up >= strong:
            return "· dương UP"
        return "~ yếu"


def parse_args():
    p = argparse.ArgumentParser(description="Regime-conditional IC gate test", epilog=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--start", type=lambda s: datetime.strptime(s, "%Y-%m-%d").date(), default=date(2024, 1, 1))
    p.add_argument("--horizons", default="21,46")
    return p.parse_args()


if __name__ == "__main__":
    a = parse_args()
    sys.exit(run(a.start, [int(x) for x in a.horizons.split(",")]))
