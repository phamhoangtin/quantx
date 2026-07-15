"""
OOS A/B validation CLI — chấm điểm bộ signal đã freeze (as-of) trên holdout data.

Usage:
    python scripts/run_validation.py --market VN --as-of 2026-05-07
    python scripts/run_validation.py --market VN --arms a,c --horizons 21
    python scripts/run_validation.py --market VN --variant-weights 0.5,0.5
    python scripts/run_validation.py --market VN --limit 30 --no-persist --dry-run

Yêu cầu (theo thứ tự):
    1. calc_indicators.py --market VN
    2. run_scoring.py --market VN --date <as-of>       (FREEZE)
    3. sync_prices_vn.py --market VN                    (forward data)
    4. run_validation.py                                (script này)
"""
from __future__ import annotations

import argparse
import sys
import warnings
from datetime import date, datetime
from pathlib import Path

# nanmean/empty-slice trên rổ rỗng (cohort không có mã) là benign — im lặng cho output sạch.
warnings.filterwarnings("ignore", category=RuntimeWarning)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings
from app.core.logging import logger
from app.backtesting.validation import run_validation
from app.storage.database import db_session
from app.storage.schema import init_schema


def _parse_date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def _fmt(v, nd=2) -> str:
    if v is None:
        return "  —  "
    try:
        return f"{float(v):+.{nd}f}"
    except (TypeError, ValueError):
        return str(v)


def _print_summary(rows: list[dict]) -> None:
    if not rows:
        logger.warning("[validation] không có kết quả nào.")
        return
    header = (
        f"{'strategy':<26}{'H':>4}{'fee':>5}{'n':>5}{'drop':>5}"
        f"{'mean%':>9}{'med%':>9}{'win%':>7}{'hit%':>7}{'bench%':>9}{'excess%':>9}{'eng':>5}"
    )
    print("\n" + "=" * len(header))
    print(header)
    print("-" * len(header))
    for r in rows:
        print(
            f"{r['arm']:<26}{r['horizon']:>4}{int(r['commission_bps']):>5}"
            f"{r['cohort_size']:>5}{r['n_dropped']:>5}"
            f"{_fmt(r['mean_fwd_ret']):>9}{_fmt(r['median_fwd_ret']):>9}"
            f"{_fmt(r['pct_positive'],0):>7}{_fmt(r['hit_rate_vs_bench'],0):>7}"
            f"{_fmt(r['benchmark_ret']):>9}{_fmt(r['excess_ret']):>9}{r['engine']:>5}"
        )
        if "top_minus_bottom" in r and r["top_minus_bottom"] is not None:
            print(f"    └─ decile top−bottom={_fmt(r['top_minus_bottom'])}%  "
                  f"monotonic={r.get('monotonic')}")
    print("=" * len(header) + "\n")


def run(args: argparse.Namespace) -> int:
    horizons = tuple(int(x) for x in args.horizons.split(",")) if args.horizons \
        else tuple(int(x) for x in settings.backtest_holding_periods.split(","))
    commissions = tuple(float(x) for x in args.commissions.split(",")) if args.commissions \
        else tuple(float(x) for x in settings.backtest_commission_bps.split(","))
    arms = tuple(a.strip() for a in args.arms.split(",")) if args.arms else ("a", "b", "c", "d")

    variant_weights = None
    if args.variant_weights:
        parts = [float(x) for x in args.variant_weights.split(",")]
        variant_weights = (parts[0], parts[1])

    logger.info("=" * 60)
    logger.info(f"[validation] market={args.market} as_of={args.as_of} "
                f"horizons={horizons} commissions={commissions} arms={arms}")
    if variant_weights:
        logger.info(f"[validation] variant_weights={variant_weights}")
    logger.info("=" * 60)

    with db_session() as conn:
        init_schema(conn)
        out = run_validation(
            conn, market=args.market, as_of=args.as_of,
            horizons=horizons, commissions_bps=commissions,
            variant_weights=variant_weights, arms=arms,
            limit=args.limit, persist=not args.no_persist,
        )

    _print_summary(out.summary_rows)
    logger.info(f"[validation] done: {len(out.summary_rows)} kết quả, "
                f"persisted={'no' if args.no_persist else len(out.runs)}")
    return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="OOS A/B validation cho StockLens signals",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__,
    )
    p.add_argument("--market", default="VN")
    p.add_argument("--as-of", type=_parse_date, default=date(2026, 5, 7))
    p.add_argument("--horizons", default=None, help="csv phiên, vd 10,21,46")
    p.add_argument("--commissions", default=None, help="csv bps, vd 0,35")
    p.add_argument("--arms", default=None, help="csv a,b,c,d")
    p.add_argument("--variant-weights", default=None, help="w_swing,w_position cho arm d, vd 0.5,0.5")
    p.add_argument("--limit", type=int, default=None, help="giới hạn cohort (smoke test)")
    p.add_argument("--no-persist", action="store_true", default=False)
    p.add_argument("--dry-run", action="store_true", default=False, help="alias --no-persist")
    return p.parse_args()


if __name__ == "__main__":
    a = parse_args()
    if a.dry_run:
        a.no_persist = True
    sys.exit(run(a))
