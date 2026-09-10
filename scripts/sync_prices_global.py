"""
Daily sync giá global (US / HK / SG / JP) — kéo delta từ last_date đã có tới hôm nay.

Idempotent/resume-friendly: PriceIngestion tự resume từ last_date mỗi ticker nên chỉ
fetch các phiên mới. Load ticker từ bảng `symbol` (KHÔNG refetch từ provider) — index
benchmark (^HSI/^STI/^N225/SPY) nằm sẵn trong symbol table nên được sync cùng.

Nguồn dữ liệu: yfinance (EOD OHLCV auto-adjust). Ticker trong `symbol` đã kèm suffix
sàn (.HK/.SI/.T) từ lúc backfill nên truyền thẳng cho yfinance.

Usage:
    python scripts/sync_prices_global.py --market US
    python scripts/sync_prices_global.py --market HK --ticker 0700.HK
    python scripts/sync_prices_global.py --market JP --limit 5      # smoke test
    python scripts/sync_prices_global.py --market SG --delay 1.0
"""
from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.constants import Market
from app.core.logging import logger
from app.ingestion.price_ingestion import PriceIngestion
from app.providers.global_markets.yfinance_provider import YfinanceProvider
from app.storage.database import db_session
from app.storage.repositories.symbol_repo import SymbolRepository
from app.storage.schema import init_schema

_GLOBAL_MARKETS = [Market.US.value, Market.HK.value, Market.SG.value, Market.JP.value]
_DEFAULT_DELAY = 0.5   # yfinance — delay nhẹ tránh Yahoo throttle


def run(
    market: str,
    ticker: str | None = None,
    limit: int | None = None,
    force: bool = False,
    delay: float | None = None,
    end: str | None = None,
) -> int:
    if market == Market.VN:
        logger.error("[sync-global] market=VN không thuộc script này — dùng sync_prices_vn.py")
        return 1

    end_date = date.fromisoformat(end) if end else date.today()
    # start rộng — resume per-ticker sẽ tự cắt về last_date+1, chỉ fetch phiên mới.
    start_date = date(2000, 1, 1)
    request_delay = delay if delay is not None else _DEFAULT_DELAY

    logger.info("=" * 60)
    logger.info(f"[sync-global] market={market}  end={end_date}  delay={request_delay}s/ticker")
    if force:
        logger.warning("[sync-global] --force: bỏ qua resume, fetch lại toàn bộ")
    logger.info("=" * 60)

    provider = YfinanceProvider()

    with db_session() as conn:
        init_schema(conn)

        ingestion = PriceIngestion(conn, provider)

        if ticker:
            result = ingestion.ingest_ticker(
                ticker.upper(), start_date, end_date, force=force,
            )
            logger.info(f"[sync-global] {ticker}: {result.rows_added} rows ({result.status})")
            return 1 if result.status == "error" else 0

        tickers = SymbolRepository(conn).get_tickers(market)
        if limit:
            tickers = tickers[:limit]
        logger.info(f"[sync-global] {len(tickers)} ticker sẽ sync (từ bảng symbol)")

        summary = ingestion.ingest_batch(
            tickers, start_date, end_date,
            force=force, request_delay=request_delay,
        )

        logger.info("=" * 60)
        logger.info("[sync-global] KẾT QUẢ:")
        logger.info(f"  Tổng           : {summary.total}")
        logger.info(f"  Thành công     : {summary.ok}")
        logger.info(f"  Đã có / skip   : {summary.skipped}")
        logger.info(f"  Lỗi            : {summary.errors}")
        logger.info(f"  Rows đã thêm   : {summary.rows_added:,}")
        if summary.failed_tickers:
            logger.warning(f"  Tickers lỗi    : {', '.join(summary.failed_tickers[:20])}")
        logger.info("=" * 60)

        return 1 if summary.errors > 0 and summary.ok == 0 else 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Daily sync giá global (US/HK/SG/JP) vào QuantX DuckDB",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--market", required=True, choices=_GLOBAL_MARKETS)
    parser.add_argument("--ticker", default=None, help="Chỉ sync 1 ticker (kèm suffix, vd 0700.HK)")
    parser.add_argument("--limit", type=int, default=None, help="Giới hạn số ticker (smoke test)")
    parser.add_argument("--force", action="store_true", default=False, help="Bỏ qua resume")
    parser.add_argument("--delay", type=float, default=None, help="Giây chờ/request (mặc định 0.5)")
    parser.add_argument("--end", default=None, help="Ngày kết thúc YYYY-MM-DD (mặc định: hôm nay)")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    sys.exit(run(
        market=args.market, ticker=args.ticker, limit=args.limit,
        force=args.force, delay=args.delay, end=args.end,
    ))
