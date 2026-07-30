"""
IC per-component analysis — diagnostic RẺ NHẤT & QUYẾT ĐỊNH NHẤT cho scorer.

Trả lời: "Từng component (và composite) có sức dự báo forward return không?"
KHÔNG cần data mới, KHÔNG re-run scorer, KHÔNG ghi DB. Tái tạo mọi component trực tiếp từ
indicator_daily (đã có mọi ngày), tính Spearman IC cross-sectional mỗi as-of date, tổng hợp.

Nguyên tắc (theo phản biện quant):
    - Universe = chỉ mã PASS hard-filter (loại nhiễu composite=0).           [--universe filtered]
    - Score LIÊN TỤC (raw factor + component binary + composite), KHÔNG nhãn BUY/WATCH.
    - As-of cách nhau ~1 tháng (~21 phiên). CẢNH BÁO overlap: horizon 46 > spacing → chuỗi IC
      bị autocorrelation, t-stat naive bị thổi phồng → ưu tiên đọc IC-IR & %(IC>0), KHÔNG chỉ t-stat.
    - Cửa sổ mặc định 2024-2026 (survivorship tối thiểu — xem docs/ab_testing_context.md §11).

Usage:
    python scripts/analyze_ic.py
    python scripts/analyze_ic.py --start 2024-01-01 --horizons 10,21,46 --universe filtered
    python scripts/analyze_ic.py --universe all       # so sánh (gồm cả mã fail filter)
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

LIQUIDITY_THRESHOLD_VN = 2_000_000.0   # nghìn-VND
ANN = np.sqrt(252)

# Component binary (tái tạo từ indicator_daily) — key: (mô tả, hàm build từ DataFrame)
BINARY_COMPONENTS = {
    "c_rsi_pullback":  lambda d: ((d["rsi_14"] >= 40) & (d["rsi_14"] <= 60)).astype(float),
    "c_macd_cross":    lambda d: d["macd_hist_cross_positive"].fillna(False).astype(float),
    "c_stoch_cross":   lambda d: d["stoch_oversold_cross"].fillna(False).astype(float),
    "c_close_ema20":   lambda d: (d["adj_close"] > d["ema_20"]).astype(float),
    "c_ema_align":     lambda d: d["trend_alignment_flag"].fillna(False).astype(float),
    "c_adx_strong":    lambda d: (d["adx_14"] > 25).astype(float),
    "c_rs_positive":   lambda d: (d["rs_score_6m"] > 0).astype(float),
}

# Raw continuous factor (giàu thông tin rank hơn binary)
RAW_FACTORS = [
    "rsi_14", "adx_14", "macd_hist", "stoch_k", "rs_score_6m", "rs_rank_6m",
    "return_1m", "return_3m", "distance_52w_high", "volatility_60d", "atr_pct", "bb_pct_b",
]


def _hard_filter_pass(d: pd.DataFrame) -> pd.Series:
    """Vectorized 6 hard filters — trả Series bool (True = PASS). Khớp risk_filter.apply_hard_filters."""
    av = pd.to_numeric(d["avg_value_20d"], errors="coerce")
    dist = pd.to_numeric(d["distance_52w_high"], errors="coerce")
    cd = pd.to_numeric(d["current_drawdown"], errors="coerce")
    ema200 = pd.to_numeric(d["ema_200"], errors="coerce")
    close = pd.to_numeric(d["adj_close"], errors="coerce")
    vol = pd.to_numeric(d["volatility_60d"], errors="coerce")
    dq = d["data_quality_flag"].fillna(False).astype(bool)
    ar = d["abnormal_return_flag"].fillna(False).astype(bool)
    avf = d["abnormal_volume_flag"].fillna(False).astype(bool)

    f1 = av.notna() & (av < LIQUIDITY_THRESHOLD_VN)
    f2 = dq
    f3 = dist.notna() & close.notna() & ema200.notna() & (dist < -0.40) & (close < ema200)
    f4 = cd.notna() & (cd < -0.50)
    f5 = vol.notna() & (vol * ANN > 0.80)
    f6 = ar & avf
    fail = f1 | f2 | f3 | f4 | f5 | f6
    return ~fail


def _reconstruct_composite(d: pd.DataFrame) -> pd.DataFrame:
    """swing/position/composite tái tạo (income component = 0 vì dividend rỗng — đúng scorer hiện tại)."""
    swing = 25.0 * (
        BINARY_COMPONENTS["c_rsi_pullback"](d) + BINARY_COMPONENTS["c_macd_cross"](d)
        + BINARY_COMPONENTS["c_stoch_cross"](d) + BINARY_COMPONENTS["c_close_ema20"](d)
    )
    position = 25.0 * (
        BINARY_COMPONENTS["c_ema_align"](d) + BINARY_COMPONENTS["c_adx_strong"](d)
        + BINARY_COMPONENTS["c_rs_positive"](d)  # + income(=0)
    )
    out = pd.DataFrame(index=d.index)
    out["swing_total"] = swing
    out["position_total"] = position
    out["composite"] = 0.40 * swing + 0.60 * position
    return out


def _trading_calendar(conn) -> list[date]:
    rows = conn.execute(
        "SELECT DISTINCT trade_date FROM price_daily WHERE ticker='VNINDEX' ORDER BY trade_date"
    ).fetchall()
    return [r[0] for r in rows]


def _monthly_as_of(cal: list[date], start: date, last_idx_needed: int) -> list[int]:
    """Chỉ số (trong cal) của phiên GD ĐẦU mỗi tháng, từ start; chỉ giữ as-of còn đủ forward window."""
    idx_by_month: dict[tuple[int, int], int] = {}
    for i, d in enumerate(cal):
        if d < start:
            continue
        key = (d.year, d.month)
        if key not in idx_by_month:
            idx_by_month[key] = i
    return [i for i in sorted(idx_by_month.values()) if i + last_idx_needed < len(cal)]


def _spearman_ic(factor: pd.Series, fwd: pd.Series) -> float | None:
    df = pd.concat([factor, fwd], axis=1).dropna()
    if len(df) < 20 or df.iloc[:, 0].nunique() < 2 or df.iloc[:, 1].nunique() < 2:
        return None
    ic = df.iloc[:, 0].corr(df.iloc[:, 1], method="spearman")
    return None if pd.isna(ic) else float(ic)


def run(start: date, horizons: list[int], universe: str) -> int:
    with db_session() as conn:
        cal = _trading_calendar(conn)
        cal_idx = {d: i for i, d in enumerate(cal)}
        as_of_idx = _monthly_as_of(cal, start, max(horizons))
        as_of_dates = [cal[i] for i in as_of_idx]
        logger.info(f"[ic] {len(as_of_dates)} as-of date (hằng tháng) {as_of_dates[0]} → {as_of_dates[-1]}")
        logger.info(f"[ic] horizons={horizons} universe={universe} spacing≈21 phiên")

        # ic_records[(factor, horizon)] = list[float]
        ic_records: dict[tuple[str, int], list[float]] = {}
        coverage: dict[int, list[int]] = {h: [] for h in horizons}

        factor_names = list(BINARY_COMPONENTS) + ["swing_total", "position_total", "composite"] + RAW_FACTORS

        for i in as_of_idx:
            t = cal[i]
            ind = conn.execute("""
                SELECT id.*, p.adj_close
                FROM indicator_daily id
                JOIN symbol sym ON id.ticker = sym.ticker AND sym.market = 'VN'
                JOIN price_daily p ON p.ticker = id.ticker AND p.trade_date = id.calc_date
                WHERE id.calc_date = ?
            """, [str(t)]).df()
            if ind.empty:
                continue
            ind = ind.set_index("ticker")

            if universe == "filtered":
                ind = ind[_hard_filter_pass(ind)]
            if len(ind) < 20:
                continue

            # factor matrix
            feats = pd.DataFrame(index=ind.index)
            for name, fn in BINARY_COMPONENTS.items():
                feats[name] = fn(ind)
            comp = _reconstruct_composite(ind)
            for col in comp.columns:
                feats[col] = comp[col]
            for rf in RAW_FACTORS:
                feats[rf] = pd.to_numeric(ind[rf], errors="coerce")

            base_px = pd.to_numeric(ind["adj_close"], errors="coerce")

            for h in horizons:
                tgt = cal[i + h]
                fwd_px = conn.execute(
                    "SELECT ticker, adj_close FROM price_daily WHERE trade_date = ?", [str(tgt)]
                ).df().set_index("ticker")["adj_close"]
                fwd_px = pd.to_numeric(fwd_px, errors="coerce").reindex(base_px.index)
                fwd_ret = (fwd_px / base_px - 1.0) * 100.0
                coverage[h].append(int(fwd_ret.notna().sum()))

                for fac in factor_names:
                    ic = _spearman_ic(feats[fac], fwd_ret)
                    if ic is not None:
                        ic_records.setdefault((fac, h), []).append(ic)

        _report(ic_records, horizons, coverage, len(as_of_dates), factor_names)
    return 0


def _report(ic_records, horizons, coverage, n_dates, factor_names) -> None:
    print("\n" + "=" * 100)
    print(f"IC PER-COMPONENT  |  n_as_of≈{n_dates}  |  metric=Spearman rank IC (cross-sectional/ngày)")
    print("cột: mean_IC = trung bình IC | IC-IR = mean/std (ổn định) | %+ = %(IC>0) | t = naive t-stat")
    print("⚠️  t-stat cho horizon≥21 bị overlap → thổi phồng; TIN IC-IR & %+ hơn.")
    print("=" * 100)
    for h in horizons:
        cov = coverage.get(h, [])
        avg_cov = int(np.mean(cov)) if cov else 0
        print(f"\n── HORIZON {h} phiên  (avg universe/ngày ≈ {avg_cov} mã) " + "─" * 30)
        print(f"{'factor':<20}{'mean_IC':>9}{'IC-IR':>8}{'%+':>6}{'t':>7}{'n':>5}   verdict")
        rows = []
        for fac in factor_names:
            ics = ic_records.get((fac, h))
            if not ics:
                continue
            arr = np.array(ics)
            mean_ic = arr.mean()
            std_ic = arr.std(ddof=1) if len(arr) > 1 else np.nan
            icir = mean_ic / std_ic if std_ic and not np.isnan(std_ic) and std_ic > 0 else np.nan
            pct_pos = (arr > 0).mean() * 100
            tstat = mean_ic / std_ic * np.sqrt(len(arr)) if std_ic and std_ic > 0 else np.nan
            rows.append((fac, mean_ic, icir, pct_pos, tstat, len(arr)))
        rows.sort(key=lambda r: abs(r[1]), reverse=True)
        for fac, mean_ic, icir, pct_pos, tstat, n in rows:
            verdict = _verdict(mean_ic, icir, pct_pos)
            print(f"{fac:<20}{mean_ic:>+9.4f}{icir:>8.2f}{pct_pos:>5.0f}%{tstat:>7.2f}{n:>5}   {verdict}")
    print("\n" + "=" * 100)
    print("Đọc: |mean_IC|≥0.02 + IC-IR≥0.3 + %+ lệch khỏi 50 = có tín hiệu. IC≈0 = component vô dụng.")
    print("Dấu ÂM cũng là tín hiệu (đảo chiều). rs_rank/rs_score & momentum thường là ứng viên mạnh nhất.")
    print("=" * 100 + "\n")


def _verdict(mean_ic, icir, pct_pos) -> str:
    if abs(mean_ic) >= 0.02 and (not np.isnan(icir)) and abs(icir) >= 0.3 and abs(pct_pos - 50) >= 15:
        return "★ tín hiệu" + (" (ĐẢO CHIỀU)" if mean_ic < 0 else "")
    if abs(mean_ic) >= 0.015 and (not np.isnan(icir)) and abs(icir) >= 0.2:
        return "· yếu" + (" (âm)" if mean_ic < 0 else "")
    return "≈ noise"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="IC per-component diagnostic", epilog=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--start", type=lambda s: datetime.strptime(s, "%Y-%m-%d").date(), default=date(2024, 1, 1))
    p.add_argument("--horizons", default="10,21,46")
    p.add_argument("--universe", choices=["filtered", "all"], default="filtered")
    return p.parse_args()


if __name__ == "__main__":
    a = parse_args()
    sys.exit(run(a.start, [int(x) for x in a.horizons.split(",")], a.universe))
