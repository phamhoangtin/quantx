"""
Factor combination study — build composite MỚI từ factor mạnh (z-score liên tục) & đo IC
với KỶ LUẬT HOÀI NGHI:

    (a) Ma trận tương quan factor TRƯỚC khi gộp → loại trùng lặp (không đếm 1 thứ 2 lần).
    (b) Split in-sample (2024-2025 build) vs OUT-OF-SAMPLE (2026 test) → IC in-sample là TRẦN
        TRÊN lạc quan; con số thật là OOS.
    (c) Low-vol GIỮ vai trò filter (universe vẫn pass hard-filter), THÊM vai trò factor.

Không binary 0/25 nữa — dùng z-score cross-sectional (winsorize 1/99) rồi trung bình có trọng số.
So mọi composite mới với composite CŨ (reconstructed, ~0.045 @H46).

Usage:
    python scripts/factor_combine.py
    python scripts/factor_combine.py --horizons 21,46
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

# Candidate factor — ALIGNED sao cho "cao hơn = kỳ vọng return cao hơn"
def _candidate_factors(d: pd.DataFrame) -> pd.DataFrame:
    f = pd.DataFrame(index=d.index)
    vol = pd.to_numeric(d["volatility_60d"], errors="coerce")
    atr = pd.to_numeric(d["atr_pct"], errors="coerce")
    ema50 = pd.to_numeric(d["ema_50"], errors="coerce")
    ema200 = pd.to_numeric(d["ema_200"], errors="coerce")
    f["LOWVOL"] = -vol
    f["LOWATR"] = -atr
    f["DIST"] = pd.to_numeric(d["distance_52w_high"], errors="coerce")
    f["RS"] = pd.to_numeric(d["rs_score_6m"], errors="coerce")
    f["RSRANK"] = pd.to_numeric(d["rs_rank_6m"], errors="coerce")
    f["TREND"] = ema50 / ema200 - 1.0
    f["ADX"] = pd.to_numeric(d["adx_14"], errors="coerce")
    return f


def _zscore(s: pd.Series) -> pd.Series:
    s = pd.to_numeric(s, errors="coerce").astype(float)
    lo, hi = s.quantile(0.01), s.quantile(0.99)
    s = s.clip(lo, hi)
    mu, sd = s.mean(), s.std()
    if sd and sd > 0:
        return (s - mu) / sd
    return s * 0.0


def _old_composite(d: pd.DataFrame) -> pd.Series:
    rsi = pd.to_numeric(d["rsi_14"], errors="coerce")
    adx = pd.to_numeric(d["adx_14"], errors="coerce")
    rs = pd.to_numeric(d["rs_score_6m"], errors="coerce")
    close = pd.to_numeric(d["adj_close"], errors="coerce")
    ema20 = pd.to_numeric(d["ema_20"], errors="coerce")
    swing = 25.0 * (
        ((rsi >= 40) & (rsi <= 60)).astype(float)
        + d["macd_hist_cross_positive"].fillna(False).astype(float)
        + d["stoch_oversold_cross"].fillna(False).astype(float)
        + (close > ema20).astype(float)
    )
    position = 25.0 * (
        d["trend_alignment_flag"].fillna(False).astype(float)
        + (adx > 25).astype(float)
        + (rs > 0).astype(float)
    )
    return 0.40 * swing + 0.60 * position


def _composites(z: pd.DataFrame, old: pd.Series) -> dict[str, pd.Series]:
    """Định nghĩa composite mới từ z-score. Bỏ stoch, giảm swing, thêm low-vol + distance."""
    return {
        "OLD_composite":        old,                                     # tham chiếu (binary)
        "single_LOWVOL":        z["LOWVOL"],                             # 1 factor
        "single_DIST":          z["DIST"],
        "v2_lowvol_dist_rs":    (z["LOWVOL"] + z["DIST"] + z["RS"]) / 3, # 3 factor phân biệt
        "v3_+trend":            (z["LOWVOL"] + z["DIST"] + z["RS"] + z["TREND"]) / 4,
        "v4_volheavy":          0.50 * z["LOWVOL"] + 0.25 * z["DIST"] + 0.25 * z["RS"],
        "v5_lowvol_dist":       (z["LOWVOL"] + z["DIST"]) / 2,          # chỉ 2 factor mạnh nhất
    }


def _hard_filter_pass(d: pd.DataFrame) -> pd.Series:
    av = pd.to_numeric(d["avg_value_20d"], errors="coerce")
    dist = pd.to_numeric(d["distance_52w_high"], errors="coerce")
    cd = pd.to_numeric(d["current_drawdown"], errors="coerce")
    ema200 = pd.to_numeric(d["ema_200"], errors="coerce")
    close = pd.to_numeric(d["adj_close"], errors="coerce")
    vol = pd.to_numeric(d["volatility_60d"], errors="coerce")
    dq = d["data_quality_flag"].fillna(False).astype(bool)
    ar = d["abnormal_return_flag"].fillna(False).astype(bool)
    avf = d["abnormal_volume_flag"].fillna(False).astype(bool)
    fail = (
        (av.notna() & (av < LIQ_THR)) | dq
        | (dist.notna() & close.notna() & ema200.notna() & (dist < -0.40) & (close < ema200))
        | (cd.notna() & (cd < -0.50))
        | (vol.notna() & (vol * ANN > 0.80))
        | (ar & avf)
    )
    return ~fail


def _spearman(a: pd.Series, b: pd.Series) -> float | None:
    df = pd.concat([a, b], axis=1).dropna()
    if len(df) < 20 or df.iloc[:, 0].nunique() < 2 or df.iloc[:, 1].nunique() < 2:
        return None
    ic = df.iloc[:, 0].corr(df.iloc[:, 1], method="spearman")
    return None if pd.isna(ic) else float(ic)


def _calendar(conn):
    return [r[0] for r in conn.execute(
        "SELECT DISTINCT trade_date FROM price_daily WHERE ticker='VNINDEX' ORDER BY trade_date"
    ).fetchall()]


def _monthly_idx(cal, start, need):
    seen = {}
    for i, d in enumerate(cal):
        if d < start:
            continue
        k = (d.year, d.month)
        if k not in seen:
            seen[k] = i
    return [i for i in sorted(seen.values()) if i + need < len(cal)]


def run(start: date, horizons: list[int]) -> int:
    with db_session() as conn:
        cal = _calendar(conn)
        idxs = _monthly_idx(cal, start, max(horizons))
        logger.info(f"[factor] {len(idxs)} as-of {cal[idxs[0]]}→{cal[idxs[-1]]}, horizons={horizons}")

        corr_accum = []                         # list ma trận corr từng ngày
        # ic[(comp, horizon, period)] = list[float]
        ic: dict = {}
        FACS = ["LOWVOL", "LOWATR", "DIST", "RS", "RSRANK", "TREND", "ADX"]

        for i in idxs:
            t = cal[i]
            period = "2024-2025" if t.year in (2024, 2025) else "2026"
            ind = conn.execute("""
                SELECT id.*, p.adj_close FROM indicator_daily id
                JOIN symbol sym ON id.ticker=sym.ticker AND sym.market='VN'
                JOIN price_daily p ON p.ticker=id.ticker AND p.trade_date=id.calc_date
                WHERE id.calc_date=?""", [str(t)]).df()
            if ind.empty:
                continue
            ind = ind.set_index("ticker")
            ind = ind[_hard_filter_pass(ind)]
            if len(ind) < 30:
                continue

            raw = _candidate_factors(ind)
            corr_accum.append(raw[FACS].corr(method="spearman"))
            z = raw.apply(_zscore)
            comps = _composites(z, _old_composite(ind))
            base_px = pd.to_numeric(ind["adj_close"], errors="coerce")

            for h in horizons:
                tgt = cal[i + h]
                fwd = conn.execute(
                    "SELECT ticker, adj_close FROM price_daily WHERE trade_date=?", [str(tgt)]
                ).df().set_index("ticker")["adj_close"]
                fwd = pd.to_numeric(fwd, errors="coerce").reindex(base_px.index)
                ret = (fwd / base_px - 1.0) * 100.0
                for name, series in comps.items():
                    v = _spearman(series, ret)
                    if v is not None:
                        for p in ("ALL", period):
                            ic.setdefault((name, h, p), []).append(v)

        _report_corr(corr_accum, FACS)
        _report_ic(ic, horizons, list(_composites(pd.DataFrame({c: [0.0] for c in FACS}), pd.Series([0.0])).keys()))
    return 0


def _report_corr(corr_accum, facs):
    avg = sum(corr_accum) / len(corr_accum)
    print("\n" + "=" * 70)
    print("MA TRẬN TƯƠNG QUAN FACTOR (Spearman, trung bình các ngày, đã align hướng)")
    print("→ |corr|≥0.6 = trùng lặp, KHÔNG cộng cả hai vào composite")
    print("=" * 70)
    print("        " + "".join(f"{c[:6]:>8}" for c in facs))
    for r in facs:
        print(f"{r:<8}" + "".join(f"{avg.loc[r, c]:>+8.2f}" for c in facs))
    print("=" * 70)


def _report_ic(ic, horizons, comp_names):
    print("\n" + "=" * 88)
    print("IC CỦA COMPOSITE MỚI vs CŨ  |  in-sample (2024-25) vs OUT-OF-SAMPLE (2026)")
    print("⚠️ IC 2024-25 là TRẦN TRÊN lạc quan (chọn factor trên chính data này). OOS 2026 mới là thật.")
    print("=" * 88)
    for h in horizons:
        print(f"\n── HORIZON {h} phiên " + "─" * 40)
        print(f"{'composite':<22}{'IC_all':>9}{'IR_all':>8}   {'IC_2024-25':>11}   {'IC_2026(OOS)':>13}{'%+_OOS':>8}")
        for name in comp_names:
            allv = np.array(ic.get((name, h, "ALL"), []))
            isv = np.array(ic.get((name, h, "2024-2025"), []))
            oosv = np.array(ic.get((name, h, "2026"), []))
            if allv.size == 0:
                continue
            ir = allv.mean() / allv.std(ddof=1) if allv.size > 1 and allv.std(ddof=1) > 0 else np.nan
            is_ic = isv.mean() if isv.size else np.nan
            oos_ic = oosv.mean() if oosv.size else np.nan
            oos_pos = (oosv > 0).mean() * 100 if oosv.size else np.nan
            flag = ""
            old_all = np.mean(ic.get(("OLD_composite", h, "ALL"), [np.nan]))
            if name != "OLD_composite" and not np.isnan(old_all) and allv.mean() > old_all + 0.01:
                flag = " ↑ hơn CŨ"
            print(f"{name:<22}{allv.mean():>+9.4f}{ir:>8.2f}   {is_ic:>+11.4f}   "
                  f"{oos_ic:>+13.4f}{oos_pos:>7.0f}%{flag}")
    print("\n" + "=" * 88)
    print("Đọc: composite mới CHỈ đáng tin nếu IC_2026(OOS) giữ dương & gần IC_2024-25 (không sụp).")
    print("Nếu OOS sụp về ~0 → factor selection bị overfit. Nếu OOS giữ → có hệ thống dùng được.")
    print("=" * 88 + "\n")


def parse_args():
    p = argparse.ArgumentParser(description="Factor combination + OOS IC", epilog=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--start", type=lambda s: datetime.strptime(s, "%Y-%m-%d").date(), default=date(2024, 1, 1))
    p.add_argument("--horizons", default="21,46")
    return p.parse_args()


if __name__ == "__main__":
    a = parse_args()
    sys.exit(run(a.start, [int(x) for x in a.horizons.split(",")]))
