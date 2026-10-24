"""
Backfill lịch sử giá cho một thị trường.

Dùng một lần để nạp N năm dữ liệu vào DuckDB.
Idempotent — chạy lại an toàn, tự resume từ ngày cuối đã có trong DB.

Usage:
    # Backfill VN 10 năm (toàn bộ symbols từ vnstock)
    python scripts/backfill_history.py --market VN --years 10

    # Backfill US 5 năm
    python scripts/backfill_history.py --market US --years 5

    # Một ticker cụ thể
    python scripts/backfill_history.py --market VN --ticker VCB --years 10

    # Force re-fetch (bỏ qua resume)
    python scripts/backfill_history.py --market VN --years 5 --force

    # Giới hạn số lượng symbols (test nhanh)
    python scripts/backfill_history.py --market VN --years 1 --limit 20
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

# Thêm project root vào sys.path để import app.*
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.constants import MARKET_BENCHMARKS, Market
from app.core.logging import logger
from app.ingestion.price_ingestion import PriceIngestion
from app.storage.database import db_session
from app.storage.repositories.symbol_repo import SymbolRepository
from app.storage.schema import init_schema


# ── Provider factory ──────────────────────────────────────────────────────────

def _get_provider(market: str):
    if market == Market.VN:
        from app.providers.vn.vnstock_provider import VnstockProvider
        return VnstockProvider()
    else:
        from app.providers.global_markets.yfinance_provider import YfinanceProvider
        return YfinanceProvider()


def _get_symbols(market: str, provider, limit: int | None) -> list[dict]:
    """Lấy danh sách symbols — từ provider hoặc từ bảng symbol trong DB."""
    logger.info(f"[backfill] Đang lấy danh sách symbols cho market={market} ...")
    symbols = provider.fetch_symbols(market)

    if not symbols:
        logger.error(f"[backfill] Không lấy được symbols cho {market}")
        return []

    if limit:
        symbols = symbols[:limit]
        logger.info(f"[backfill] Giới hạn {limit} symbols (--limit)")

    logger.info(f"[backfill] {len(symbols)} symbols sẽ được backfill")
    return symbols


# ── Main ──────────────────────────────────────────────────────────────────────

# Delay mặc định theo rate limit tier (vnstock — chỉ áp cho market VN)
_DEFAULT_DELAY: dict[str, float] = {
    "guest":     3.5,   # 20 req/phút
    "community": 1.0,   # 60 req/phút
    "sponsor":   0.3,   # 180+ req/phút
}

# yfinance không có API key tier — delay cố định nhẹ để tránh Yahoo throttle.
_YFINANCE_DELAY = 0.5


def _resolve_delay(market: str, cli_delay: float | None) -> float:
    if cli_delay is not None:
        return cli_delay
    if market != Market.VN:
        return _YFINANCE_DELAY
    from app.core.config import settings  # noqa: PLC0415
    return _DEFAULT_DELAY["community"] if settings.vnstock_api_key else _DEFAULT_DELAY["guest"]


def run(
    market: str,
    years: int,
    ticker: str | None,
    force: bool,
    limit: int | None,
    delay: float | None,
    end: str | None = None,
) -> int:
    """
    Chạy backfill. Trả về exit code (0 = thành công).
    """
    end_date = date.fromisoformat(end) if end else date.today()
    start_date = date(end_date.year - years, end_date.month, end_date.day)

    # Tính delay: CLI override > yfinance cố định (non-VN) > vnstock tier theo API key
    request_delay = _resolve_delay(market, delay)

    logger.info("=" * 60)
    logger.info(f"[backfill] market={market}  years={years}  {start_date} → {end_date}")
    logger.info(f"[backfill] delay={request_delay}s/ticker")
    if ticker:
        logger.info(f"[backfill] single ticker mode: {ticker}")
    if force:
        logger.warning("[backfill] --force: bỏ qua resume, fetch lại toàn bộ")
    logger.info("=" * 60)

    provider = _get_provider(market)

    with db_session() as conn:
        # Đảm bảo schema đã tồn tại
        init_schema(conn)

        ingestion = PriceIngestion(conn, provider)

        if ticker:
            # ── Single ticker mode ─────────────────────────────────────────
            # Upsert symbol trước nếu chưa có
            symbol_info = {
                "ticker": ticker.upper(),
                "market": market,
                "benchmark": MARKET_BENCHMARKS.get(market, ""),
            }
            ingestion.ensure_symbols([symbol_info])

            result = ingestion.ingest_ticker(
                ticker.upper(), start_date, end_date, force=force
            )

            if result.status == "error":
                logger.error(f"[backfill] FAILED: {ticker} — {result.error_msg}")
                return 1

            logger.info(
                f"[backfill] DONE: {ticker} — {result.rows_added} rows ({result.status})"
            )
            return 0

        else:
            # ── Batch mode ─────────────────────────────────────────────────
            symbols = _get_symbols(market, provider, limit)
            if not symbols:
                return 1

            if market == Market.VN:
                # Upsert tất cả symbols vào DB trước
                n_symbols = ingestion.ensure_symbols(symbols)
                logger.info(f"[backfill] Đã upsert {n_symbols} symbols vào DB")
                tickers = [s["ticker"] for s in symbols]
            else:
                # Global: bảng `symbol` là nguồn universe (scripts/sync_universe.py mở
                # rộng theo rổ chỉ số). List curated của provider chỉ là seed — chỉ thêm
                # mã CHƯA có, để không bật lại mã đã active=false (vd Yahoo 404).
                symbol_repo = SymbolRepository(conn)
                seed = [s for s in symbols if symbol_repo.get(s["ticker"]) is None]
                if seed:
                    ingestion.ensure_symbols(seed)
                    logger.info(f"[backfill] Seed {len(seed)} symbols mới vào DB")
                tickers = symbol_repo.get_tickers(market)
                if limit:
                    tickers = tickers[:limit]
                logger.info(f"[backfill] {len(tickers)} ticker active từ bảng symbol")
            summary = ingestion.ingest_batch(
                tickers, start_date, end_date,
                force=force,
                request_delay=request_delay,
            )

            logger.info("=" * 60)
            logger.info(f"[backfill] KẾT QUẢ:")
            logger.info(f"  Tổng symbols   : {summary.total}")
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
        description="Backfill lịch sử giá vào QuantX DuckDB",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--market",
        required=True,
        choices=[m.value for m in Market],
        help="Thị trường: VN | US | HK | SG | JP",
    )
    parser.add_argument(
        "--years",
        type=int,
        default=10,
        help="Số năm lịch sử cần lấy (mặc định: 10)",
    )
    parser.add_argument(
        "--ticker",
        default=None,
        help="Chỉ backfill một ticker cụ thể (không bắt buộc)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        default=False,
        help="Fetch lại toàn bộ, bỏ qua resume từ last_date",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Giới hạn số symbols (hữu ích khi test)",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=None,
        help=(
            "Giây chờ giữa mỗi request (mặc định: 3.5 cho Guest). "
            "Community API key: 1.0 | Sponsor: 0.3"
        ),
    )
    parser.add_argument(
        "--end",
        default=None,
        help="Ngày kết thúc YYYY-MM-DD (mặc định: hôm nay). Cap dữ liệu tại mốc này.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    exit_code = run(
        market=args.market,
        years=args.years,
        ticker=args.ticker,
        force=args.force,
        limit=args.limit,
        delay=args.delay,
        end=args.end,
    )
    sys.exit(exit_code)
