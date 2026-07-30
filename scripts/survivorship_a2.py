"""
Phase A2 — Survivorship stress test.

Câu hỏi: mã VN sau này HUỶ NIÊM YẾT (chết) có bị v2 (z DIST + z LOWVOL) cho điểm THẤP
(tức v2 TRÁNH chúng) ở thời điểm TRƯỚC khi chết không?

Nếu CÓ → (1) bằng chứng downside-avoidance THẬT của v2 (tránh mã sắp sập = đúng mục tiêu defensive),
         (2) ĐỊNH LƯỢNG resonance bias: mã chết = đáy v2, nên khi chúng vắng mặt trong DB lịch sử,
             benchmark equal-weight bị nâng giả tạo → v2 alpha bị thổi phồng khi chạy full multi-year.

Cách: fetch giá mã delisted (vnstock lấy được, đã chứng minh). Tại T = 126 phiên TRƯỚC ngày chết,
tính vol_60d + distance_52w_high của mã chết, rồi so với cross-section SURVIVOR (indicator_daily)
tại cùng ngày → percentile v2 của mã chết trong nhóm survivor. Kỳ vọng: percentile THẤP (đáy).

Usage: python scripts/survivorship_a2.py
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings
from app.core.logging import logger
from app.providers.vn.vnstock_provider import VnstockProvider
from app.storage.database import db_session

# Ứng viên mã VN từng gặp rắc rối / huỷ niêm yết 2018-2023 (nhóm FLC + khác).
# Lọc thực tế bằng last-trade-date < 2025 (mã còn sống sẽ bị bỏ).
CANDIDATES = [
    "FLC", "ROS", "HAI", "AMD", "KLF", "ART", "GAB",          # nhóm FLC
    "HVG", "JVC", "TTF", "VHG", "PPI", "KSA", "DVD", "MTM",
    "ATA", "PXS", "VNH", "KSS", "PVA", "HHS", "TSC", "FTM",
    "POM", "HBC", "LDG", "IBC", "APH", "TGG", "DAH", "TNI",
    "PXI", "HAR", "AGM", "TCM", "SJF", "RIC", "PSH", "TDH",
]
LOOKBACK_BEFORE_DEATH = 126     # phiên trước ngày chết để chấm (mã còn GD bình thường)
VOL_WIN = 60


def _vol_and_dist(px: pd.Series, at_idx: int) -> tuple[float | None, float | None]:
    """vol_60d (daily std) + distance_52w_high tại vị trí at_idx trong chuỗi giá."""
    if at_idx < VOL_WIN or at_idx >= len(px):
        return None, None
    window = px.iloc[at_idx - VOL_WIN + 1: at_idx + 1]
    rets = window.pct_change().dropna()
    vol = float(rets.std()) if len(rets) > 5 else None
    lookback_hi = px.iloc[max(0, at_idx - 252): at_idx + 1].max()
    dist = float(px.iloc[at_idx] / lookback_hi - 1.0) if lookback_hi else None
    return vol, dist


def run() -> int:
    prov = VnstockProvider(api_key=getattr(settings, "vnstock_api_key", None))
    with db_session() as conn:
        results = []
        for tk in CANDIDATES:
            try:
                df = prov.fetch_ohlcv(tk, date(2017, 1, 1), date(2024, 12, 31))
            except Exception as exc:  # noqa: BLE001
                logger.debug(f"[a2] {tk} fetch lỗi: {exc}")
                continue
            if df.empty or len(df) < 200:
                continue
            df = df.sort_values("trade_date").reset_index(drop=True)
            last_date = df["trade_date"].iloc[-1]
            # chỉ giữ mã THỰC SỰ chết (ngừng GD trước 2025)
            if last_date >= date(2025, 1, 1):
                continue
            px = pd.to_numeric(df["adj_close"], errors="coerce").astype(float)
            death_idx = len(px) - 1
            score_idx = death_idx - LOOKBACK_BEFORE_DEATH
            if score_idx < VOL_WIN:
                continue
            vol, dist = _vol_and_dist(px, score_idx)
            if vol is None or dist is None:
                continue
            T = df["trade_date"].iloc[score_idx]

            pct = _survivor_percentile(conn, T, vol, dist)
            if pct is None:
                continue
            results.append(dict(ticker=tk, death=last_date, score_date=T,
                                vol=vol, dist=dist, **pct))

        _report(results)
    return 0


def _survivor_percentile(conn, T: date, dead_vol: float, dead_dist: float) -> dict | None:
    """So mã chết với cross-section survivor tại calc_date gần nhất <= T."""
    row = conn.execute(
        "SELECT MAX(calc_date) FROM indicator_daily WHERE calc_date <= ?", [str(T)]
    ).fetchone()
    if not row or not row[0]:
        return None
    cd = row[0]
    surv = conn.execute("""
        SELECT id.volatility_60d, id.distance_52w_high
        FROM indicator_daily id JOIN symbol sym ON id.ticker=sym.ticker AND sym.market='VN'
        WHERE id.calc_date = ? AND id.volatility_60d IS NOT NULL AND id.distance_52w_high IS NOT NULL
    """, [str(cd)]).df()
    if len(surv) < 50:
        return None
    v = pd.to_numeric(surv["volatility_60d"], errors="coerce").astype(float)
    d = pd.to_numeric(surv["distance_52w_high"], errors="coerce").astype(float)

    # percentile trong survivor
    vol_pct = float((v < dead_vol).mean() * 100)     # cao = mã chết vol CAO hơn đa số
    dist_pct = float((d < dead_dist).mean() * 100)   # thấp = mã chết xa đỉnh hơn đa số

    # v2 z-score (dùng mean/std survivor), rồi percentile của mã chết trong survivor v2
    vm, vs = v.mean(), v.std()
    dm, ds = d.mean(), d.std()
    if not (vs > 0 and ds > 0):
        return None
    surv_v2 = ((d - dm) / ds) + (-(v - vm) / vs)
    dead_v2 = ((dead_dist - dm) / ds) + (-(dead_vol - vm) / vs)
    v2_pct = float((surv_v2 < dead_v2).mean() * 100)  # thấp = mã chết ở ĐÁY v2 (bị tránh)
    return dict(calc_date=cd, vol_pct=vol_pct, dist_pct=dist_pct, v2_pct=v2_pct)


def _report(results: list[dict]) -> None:
    if not results:
        print("Không có mã chết nào đủ điều kiện.")
        return
    df = pd.DataFrame(results)
    print("\n" + "=" * 92)
    print(f"A2 SURVIVORSHIP STRESS TEST — {len(df)} mã đã HUỶ NIÊM YẾT, chấm điểm {LOOKBACK_BEFORE_DEATH} phiên TRƯỚC khi chết")
    print("percentile trong nhóm SURVIVOR (0=đáy, 100=đỉnh). v2 thích low-vol+near-high → mã tốt = v2_pct CAO")
    print("=" * 92)
    print(f"{'ticker':<8}{'death':<12}{'score_date':<12}{'vol_pct':>9}{'dist_pct':>10}{'v2_pct':>9}")
    for _, r in df.sort_values("v2_pct").iterrows():
        print(f"{r['ticker']:<8}{str(r['death']):<12}{str(r['score_date']):<12}"
              f"{r['vol_pct']:>8.0f}%{r['dist_pct']:>9.0f}%{r['v2_pct']:>8.0f}%")
    print("-" * 92)
    print(f"MEDIAN:  vol_pct={df['vol_pct'].median():.0f}% (cao=vol lớn)  "
          f"dist_pct={df['dist_pct'].median():.0f}% (thấp=xa đỉnh)  "
          f"v2_pct={df['v2_pct'].median():.0f}%")
    below40 = (df["v2_pct"] < 40).mean() * 100
    below20 = (df["v2_pct"] < 20).mean() * 100
    print(f"  % mã chết ở nhóm v2 thấp: <40%ile = {below40:.0f}%   <20%ile (đáy) = {below20:.0f}%")
    print("=" * 92)
    med_v2 = df["v2_pct"].median()
    if med_v2 < 40:
        print(f"✅ KẾT LUẬN: mã chết CÓ v2 thấp (median {med_v2:.0f}%ile) → v2 TRÁNH chúng.")
        print("   → (1) downside-avoidance THẬT (defensive tilt được xác nhận độc lập).")
        print("   → (2) resonance bias CÓ THẬT: chạy full multi-year survivor-only sẽ thổi phồng v2.")
        print("        Bắt buộc thêm mã delisted vào universe khi backtest 2016-2023 (nhánh A1).")
    else:
        print(f"~ mã chết KHÔNG rõ ở đáy v2 (median {med_v2:.0f}%ile) → resonance bias nhẹ hơn lo ngại.")
    print("=" * 92 + "\n")


if __name__ == "__main__":
    sys.exit(run())
