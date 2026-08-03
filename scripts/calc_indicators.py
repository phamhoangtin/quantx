"""
Tính technical indicators cho toàn bộ symbols và lưu vào indicator_daily.

Idempotent:
- Chỉ tính lại các ngày mới hơn last calc_date trong indicator_daily
- Vẫn load thêm một đoạn lịch sử làm warm-up cho EMA/RS/ATR

Usage:
    ./.venv_quantx/bin/python scripts/calc_indicators.py --market VN
    ./.venv_quantx/bin/python scripts/calc_indicators.py --market VN --ticker ACB
    ./.venv_quantx/bin/python scripts/calc_indicators.py --market VN --limit 20
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.constants import MARKET_RISK_FREE_RATES, Market
from app.core.logging import logger
from app.features.pipeline import build_indicator_frame
from app.storage.database import db_session
from app.storage.repositories.indicator_repo import IndicatorRepository
from app.storage.repositories.price_repo import PriceRepository
from app.storage.repositories.symbol_repo import Symbol, SymbolRepository
from app.storage.schema import init_schema


# 400 PHIÊN giao dịch (không phải ngày lịch) — đủ cho EMA200/SMA200/rs_score_6m/Hurst.
WARMUP_BARS = 400


@dataclass
class IndicatorRunSummary:
    total: int = 0
    processed: int = 0
    skipped: int = 0
    errors: int = 0
    rows_upserted: int = 0


def run(
    market: str,
    ticker: str | None = None,
    limit: int | None = None,
    force: bool = False,
) -> int:
    summary = IndicatorRunSummary()
    affected_start: date | None = None
    affected_end: date | None = None

    with db_session() as conn:
        init_schema(conn)

        price_repo = PriceRepository(conn)
        indicator_repo = IndicatorRepository(conn)
        symbol_repo = SymbolRepository(conn)

        symbols = _select_symbols(symbol_repo, market, ticker=ticker, limit=limit)
        summary.total = len(symbols)
        benchmark_cache: dict[str, pd.DataFrame] = {}

        logger.info("=" * 60)
        logger.info(f"[indicators] market={market} symbols={summary.total} force={force}")
        logger.info("=" * 60)

        for index, symbol in enumerate(symbols, start=1):
            logger.info(f"[indicators] [{index}/{summary.total}] {symbol.ticker} ...")
            try:
                rows, range_start, range_end = _process_symbol(
                    symbol=symbol,
                    price_repo=price_repo,
                    indicator_repo=indicator_repo,
                    benchmark_cache=benchmark_cache,
                    force=force,
                )
            except Exception as exc:
                summary.errors += 1
                logger.exception(f"[indicators] {symbol.ticker}: failed ({exc})")
                continue

            if rows == 0:
                summary.skipped += 1
                continue

            summary.processed += 1
            summary.rows_upserted += rows
            if range_start and (affected_start is None or range_start < affected_start):
                affected_start = range_start
            if range_end and (affected_end is None or range_end > affected_end):
                affected_end = range_end

        if affected_start and affected_end:
            logger.info(
                f"[indicators] updating rs_rank for {market}: {affected_start} -> {affected_end}"
            )
            indicator_repo.update_rs_ranks(market, start=affected_start, end=affected_end)

    logger.info("=" * 60)
    logger.info(
        f"[indicators] done: processed={summary.processed}, skipped={summary.skipped}, "
        f"errors={summary.errors}, rows_upserted={summary.rows_upserted:,}"
    )
    logger.info("=" * 60)
    return 1 if summary.errors > 0 and summary.processed == 0 else 0


def _process_symbol(
    *,
    symbol: Symbol,
    price_repo: PriceRepository,
    indicator_repo: IndicatorRepository,
    benchmark_cache: dict[str, pd.DataFrame],
    force: bool,
) -> tuple[int, date | None, date | None]:
    last_calc_date = None if force else indicator_repo.get_last_date(symbol.ticker)
    latest_price_df = price_repo.get_df(symbol.ticker)
    if latest_price_df.empty:
        logger.warning(f"[indicators] {symbol.ticker}: no price data")
        return 0, None, None

    latest_price_date = pd.to_datetime(latest_price_df["trade_date"]).dt.date.max()
    if last_calc_date is not None and last_calc_date >= latest_price_date:
        logger.info(f"[indicators] {symbol.ticker}: already up to date ({last_calc_date})")
        return 0, None, None

    price_start = None
    if last_calc_date is not None:
        # Warmup đếm theo PHIÊN, không theo ngày lịch — mã UPCOM thanh khoản thấp
        # có khi chỉ giao dịch <100 phiên trong 400 ngày lịch, nạp theo ngày lịch
        # sẽ thiếu bar cho EMA200/SMA200. None = không đủ phiên → nạp toàn bộ.
        price_start = price_repo.get_warmup_start(
            symbol.ticker, bars=WARMUP_BARS, before=last_calc_date
        )

    price_df = price_repo.get_df(
        symbol.ticker,
        start=str(price_start) if price_start else None,
    )
    if price_df.empty:
        logger.warning(f"[indicators] {symbol.ticker}: no price rows in range")
        return 0, None, None

    benchmark_df = _get_benchmark_df(
        symbol=symbol,
        price_repo=price_repo,
        benchmark_cache=benchmark_cache,
        start=price_start,
    )
    dividend_df = pd.DataFrame(columns=["ex_date", "amount"])
    risk_free_rate = MARKET_RISK_FREE_RATES.get(symbol.market, 0.0)

    indicator_df = build_indicator_frame(
        price_df,
        benchmark_df=benchmark_df,
        dividend_df=dividend_df,
        risk_free_rate=risk_free_rate,
    )

    if last_calc_date is not None and not force:
        indicator_df = indicator_df[indicator_df["calc_date"] > last_calc_date]

    if indicator_df.empty:
        logger.info(f"[indicators] {symbol.ticker}: no new indicator rows")
        return 0, None, None

    inserted = indicator_repo.upsert_df(indicator_df, symbol.ticker)
    start_date = min(indicator_df["calc_date"])
    end_date = max(indicator_df["calc_date"])
    logger.info(f"[indicators] {symbol.ticker}: +{inserted} rows ({start_date} -> {end_date})")
    return inserted, start_date, end_date


def _get_benchmark_df(
    *,
    symbol: Symbol,
    price_repo: PriceRepository,
    benchmark_cache: dict[str, pd.DataFrame],
    start: date | None,
) -> pd.DataFrame | None:
    benchmark = symbol.benchmark
    if not benchmark:
        return None

    cache_key = f"{benchmark}:{start}" if start else benchmark
    if cache_key not in benchmark_cache:
        benchmark_cache[cache_key] = price_repo.get_df(
            benchmark,
            start=str(start) if start else None,
        )

    benchmark_df = benchmark_cache[cache_key]
    if benchmark_df.empty:
        logger.debug(f"[indicators] benchmark {benchmark} missing in price_daily")
        return None

    return benchmark_df


def _select_symbols(
    symbol_repo: SymbolRepository,
    market: str,
    *,
    ticker: str | None,
    limit: int | None,
) -> list[Symbol]:
    if ticker:
        symbol = symbol_repo.get(ticker.upper())
        if symbol is None:
            raise ValueError(f"Ticker not found in symbol table: {ticker}")
        return [symbol]

    symbols = symbol_repo.get_all_active(market)
    if limit is not None:
        symbols = symbols[:limit]
    return symbols


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Tính technical indicators vào indicator_daily",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--market",
        default=Market.VN.value,
        choices=[market.value for market in Market],
        help="Thị trường cần tính indicators (mặc định: VN)",
    )
    parser.add_argument(
        "--ticker",
        default=None,
        help="Chỉ tính cho một ticker cụ thể",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Giới hạn số symbols để test nhanh",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        default=False,
        help="Tính lại toàn bộ lịch sử indicators cho universe được chọn",
    )
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    sys.exit(
        run(
            market=arguments.market,
            ticker=arguments.ticker,
            limit=arguments.limit,
            force=arguments.force,
        )
    )
