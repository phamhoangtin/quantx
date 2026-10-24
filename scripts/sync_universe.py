"""
Mở rộng universe global (US / HK / SG / JP) theo rổ chỉ số, lấy từ moomoo OpenD.

Chỉ ghi bảng `symbol` — KHÔNG kéo giá. Sau đó chạy backfill (đọc ticker từ `symbol`):
    tools/run_global_pipeline.sh US

Idempotent: chạy lại chỉ thêm mã mới + cập nhật tên. Mã đã `active=false` (vd Yahoo
404) được giữ nguyên, không bật lại.

`symbol.ticker` là khoá duy nhất TOÀN hệ thống. Mã global đều kèm hậu tố sàn
(.US/.HK/.SI/.T) nên không đụng mã VN; nếu vẫn gặp ticker đã thuộc sàn khác thì BỎ QUA
chứ không ghi đè.

Cần OpenD chạy + đã đăng nhập (MOOMOO_HOST/MOOMOO_PORT trong .env).

Usage:
    python scripts/sync_universe.py --market US --dry-run
    python scripts/sync_universe.py --market HK --plates HK.800000,HK.800700
    python scripts/sync_universe.py --market JP --list-plates nikkei   # dò mã rổ
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.constants import Market
from app.core.logging import logger
from app.providers.global_markets.moomoo_provider import MoomooError, MoomooProvider
from app.storage.database import db_session
from app.storage.repositories.symbol_repo import Symbol, SymbolRepository
from app.storage.schema import init_schema

_GLOBAL_MARKETS = [Market.US.value, Market.HK.value, Market.SG.value, Market.JP.value]


def run(
    market: str,
    plates: list[str] | None = None,
    list_plates: str | None = None,
    dry_run: bool = False,
) -> int:
    provider = MoomooProvider()

    try:
        if list_plates is not None:
            df = provider.list_plates(market, list_plates)
            logger.info(f"[universe] {market}: {len(df)} plate khớp '{list_plates}'\n{df.to_string()}")
            return 0
        rows = provider.fetch_symbols(market, plates)
    except MoomooError as exc:
        logger.error(f"[universe] {exc}")
        return 1

    with db_session() as conn:
        init_schema(conn)
        repo = SymbolRepository(conn)

        new, updated, kept_inactive, collisions = [], [], [], []
        for r in rows:
            existing = repo.get(r["ticker"])
            if existing is None:
                new.append(r)
            elif existing.market != market:
                collisions.append(f"{r['ticker']}({existing.market})")
            elif not existing.active:
                kept_inactive.append(r["ticker"])
            else:
                updated.append(r)

        logger.info(
            f"[universe] {market}: moomoo trả {len(rows)} mã → "
            f"{len(new)} mới, {len(updated)} đã có, {len(kept_inactive)} inactive giữ nguyên"
        )
        if collisions:
            logger.warning(
                f"[universe] BỎ QUA {len(collisions)} mã trùng ticker với sàn khác: "
                f"{', '.join(collisions)}"
            )
        if new:
            logger.info(f"[universe] mã mới (20 đầu): {', '.join(r['ticker'] for r in new[:20])}")

        if dry_run:
            logger.warning("[universe] --dry-run: không ghi DB")
            return 0

        repo.upsert_many([
            Symbol(
                ticker=r["ticker"], market=r["market"], name=r["name"] or None,
                sector=r["sector"] or None, benchmark=r["benchmark"] or None,
            )
            for r in new + updated
        ])
        logger.info(f"[universe] {market}: giờ có {repo.count(market)} mã active")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Mở rộng universe global theo rổ chỉ số (moomoo OpenD)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--market", required=True, choices=_GLOBAL_MARKETS)
    parser.add_argument(
        "--plates", default=None,
        help="Mã rổ/index moomoo, cách nhau dấu phẩy (mặc định: DEFAULT_INDEX_PLATES)",
    )
    parser.add_argument(
        "--list-plates", nargs="?", const="", default=None, metavar="KEYWORD",
        help="Chỉ liệt kê plate của sàn (lọc theo KEYWORD), không ghi DB",
    )
    parser.add_argument("--dry-run", action="store_true", default=False, help="Không ghi DB")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    sys.exit(run(
        market=args.market,
        plates=[p.strip() for p in args.plates.split(",") if p.strip()] if args.plates else None,
        list_plates=args.list_plates,
        dry_run=args.dry_run,
    ))
