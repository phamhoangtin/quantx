"""
Daily sync giá VN — kéo delta từ last_date đã có tới hôm nay.

Idempotent/resume-friendly: PriceIngestion tự resume từ last_date mỗi ticker nên chỉ
fetch các phiên mới. Load ticker từ bảng `symbol` (KHÔNG dùng provider.fetch_symbols —
lỗi 'data' trên vnstock 4.x). VNINDEX nằm sẵn trong symbol table nên được sync cùng.

Usage:
    python scripts/sync_prices_vn.py --market VN
    python scripts/sync_prices_vn.py --market VN --delay 1.0     # Community key
    python scripts/sync_prices_vn.py --market VN --ticker FPT
    python scripts/sync_prices_vn.py --market VN --limit 5       # smoke test

⚠️  LOOK-AHEAD GUARD: Sync này CHỈ nên chạy SAU khi đã sinh & freeze signals tại as-of
    date. Forward return chỉ đọc raw adj_close nên sync an toàn — NHƯNG nếu sau đó chạy
    lại calc_indicators, indicator sẽ vượt as-of date → hỏng điểm freeze (look-ahead).
    Script cảnh báo nếu phát hiện indicator_daily đã có calc_date > FREEZE_DATE.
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
from app.providers.vn.vnstock_provider import VnstockProvider
from app.storage.database import db_session
from app.storage.repositories.symbol_repo import SymbolRepository
from app.storage.schema import init_schema

# Ngày freeze signal cho OOS validation — cảnh báo nếu indicator vượt mốc này.
FREEZE_DATE = "2026-05-07"

_DEFAULT_DELAY: dict[str, float] = {
    "guest":     3.5,   # 20 req/phút
    "community": 1.0,   # 60 req/phút
}


def _look_ahead_guard(conn) -> None:
    """In cảnh báo nếu indicator_daily đã có calc_date > FREEZE_DATE."""
    row = conn.execute(
        "SELECT MAX(calc_date) FROM indicator_daily WHERE calc_date > ?",
        [FREEZE_DATE],
    ).fetchone()
    if row and row[0]:
        logger.warning(
            f"[sync] ⚠️  indicator_daily có calc_date={row[0]} > freeze {FREEZE_DATE}! "
            f"Nếu bạn đã chạy calc_indicators sau khi sync forward data → điểm freeze "
            f"bị look-ahead. Không score lại trên data forward."
        )


def run(
    market: str = "VN",
    ticker: str | None = None,
    limit: int | None = None,
    force: bool = False,
    delay: float | None = None,
    end: str | None = None,
    tickers_file: str | None = None,
) -> int:
    end_date = date.fromisoformat(end) if end else date.today()
    # start rộng — resume per-ticker sẽ tự cắt về last_date+1, chỉ fetch phiên mới.
    start_date = date(2000, 1, 1)

    if delay is not None:
        request_delay = delay
    else:
        from app.core.config import settings  # noqa: PLC0415
        tier = "community" if settings.vnstock_api_key else "guest"
        request_delay = _DEFAULT_DELAY[tier]

    logger.info("=" * 60)
    logger.info(f"[sync] market={market}  end={end_date}  delay={request_delay}s/ticker")
    if force:
        logger.warning("[sync] --force: bỏ qua resume, fetch lại toàn bộ")
    logger.info("=" * 60)

    provider = VnstockProvider()

    with db_session() as conn:
        init_schema(conn)
        _look_ahead_guard(conn)

        ingestion = PriceIngestion(conn, provider)

        if ticker:
            result = ingestion.ingest_ticker(
                ticker.upper(), start_date, end_date, force=force,
            )
            logger.info(
                f"[sync] {ticker}: {result.rows_added} rows ({result.status})"
            )
            return 1 if result.status == "error" else 0

        if tickers_file:
            with open(tickers_file, encoding="utf-8") as fh:
                tickers = [ln.strip() for ln in fh if ln.strip()]
            logger.info(f"[sync] {len(tickers)} ticker từ {tickers_file}")
        else:
            tickers = SymbolRepository(conn).get_tickers(market)
            logger.info(f"[sync] {len(tickers)} ticker sẽ sync (từ bảng symbol)")
        if limit:
            tickers = tickers[:limit]

        summary = ingestion.ingest_batch(
            tickers, start_date, end_date,
            force=force, request_delay=request_delay,
        )

        logger.info("=" * 60)
        logger.info("[sync] KẾT QUẢ:")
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
        description="Daily sync giá VN vào QuantX DuckDB",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--market", default="VN", choices=[m.value for m in Market])
    parser.add_argument("--ticker", default=None, help="Chỉ sync 1 ticker")
    parser.add_argument("--limit", type=int, default=None, help="Giới hạn số ticker (smoke test)")
    parser.add_argument("--force", action="store_true", default=False, help="Bỏ qua resume")
    parser.add_argument("--delay", type=float, default=None, help="Giây chờ/request (auto theo API key)")
    parser.add_argument("--end", default=None, help="Ngày kết thúc YYYY-MM-DD (mặc định: hôm nay)")
    parser.add_argument(
        "--tickers-file", default=None,
        help="File danh sách ticker (mỗi dòng 1 mã) — thay cho load từ bảng symbol",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    sys.exit(run(
        market=args.market, ticker=args.ticker, limit=args.limit,
        force=args.force, delay=args.delay, end=args.end,
        tickers_file=args.tickers_file,
    ))
