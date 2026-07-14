"""
Chạy scoring cho symbols đã có indicator_daily và ghi vào signal_daily.

v2 flow:
    1. Load market_config (scoring_variant + liquidity_threshold).
    2. Với mỗi ticker:
        a. Apply hard filters → FilterResult.
        b. Compute swing + position score (variant theo market).
        c. compute_composite — gộp + ghi score_components JSON (filter info,
           hurst placeholder, weights).
    3. Hurst on-demand: defer Phase 2.5 (chưa enable trong script này).

Usage:
    ./.venv_quantx/bin/python scripts/run_scoring.py --market VN
    ./.venv_quantx/bin/python scripts/run_scoring.py --market VN --ticker FPT
    ./.venv_quantx/bin/python scripts/run_scoring.py --market VN --date 2026-04-14
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.constants import Market
from app.core.logging import logger
from app.scoring.composite_scorer import compute_composite
from app.scoring.position_scorer import compute_position_score
from app.scoring.risk_filter import apply_hard_filters
from app.scoring.swing_scorer import compute_swing_score
from app.storage.database import db_session
from app.storage.repositories.indicator_repo import IndicatorRepository
from app.storage.repositories.market_config_repo import MarketConfig, MarketConfigRepository
from app.storage.repositories.price_repo import PriceRepository
from app.storage.repositories.signal_repo import SignalRepository, SignalRow
from app.storage.repositories.symbol_repo import Symbol, SymbolRepository
from app.storage.schema import init_schema


@dataclass
class ScoringSummary:
    total: int = 0
    processed: int = 0
    skipped: int = 0
    errors: int = 0
    filter_failures: Counter = None
    recommendations: Counter = None

    def __post_init__(self) -> None:
        self.filter_failures = Counter()
        self.recommendations = Counter()


def run(
    market: str,
    ticker: str | None = None,
    limit: int | None = None,
    target_date: date | None = None,
) -> int:
    summary = ScoringSummary()

    with db_session() as conn:
        init_schema(conn)

        symbol_repo = SymbolRepository(conn)
        indicator_repo = IndicatorRepository(conn)
        price_repo = PriceRepository(conn)
        signal_repo = SignalRepository(conn)
        config_repo = MarketConfigRepository(conn)

        market_config = config_repo.get(market)
        if market_config is None:
            logger.error(f"[scoring] market_config row missing for {market}")
            return 1
        if market_config.scoring_variant not in {"income", "growth"}:
            logger.warning(
                f"[scoring] {market}: scoring_variant='{market_config.scoring_variant}' "
                f"không hợp lệ — fallback 'income'"
            )

        symbols = _select_symbols(symbol_repo, market, ticker=ticker, limit=limit)
        summary.total = len(symbols)

        logger.info("=" * 60)
        logger.info(
            f"[scoring] market={market} variant={market_config.scoring_variant} "
            f"liquidity_threshold={market_config.liquidity_threshold} "
            f"symbols={summary.total} date={target_date or 'latest'}"
        )
        logger.info("=" * 60)

        for index, symbol in enumerate(symbols, start=1):
            logger.info(f"[scoring] [{index}/{summary.total}] {symbol.ticker} ...")
            try:
                outcome = _score_symbol(
                    symbol=symbol,
                    target_date=target_date,
                    market_config=market_config,
                    indicator_repo=indicator_repo,
                    price_repo=price_repo,
                    signal_repo=signal_repo,
                )
            except Exception as exc:
                summary.errors += 1
                logger.exception(f"[scoring] {symbol.ticker}: failed ({exc})")
                continue

            if outcome is None:
                summary.skipped += 1
                continue

            summary.processed += 1
            summary.recommendations[outcome["recommendation"]] += 1
            for failure in outcome["filter_failures"]:
                summary.filter_failures[failure] += 1

    logger.info("=" * 60)
    logger.info(
        f"[scoring] done: processed={summary.processed}, skipped={summary.skipped}, "
        f"errors={summary.errors}"
    )
    logger.info(f"[scoring] recommendations: {dict(summary.recommendations)}")
    if summary.filter_failures:
        logger.info(f"[scoring] filter_failures: {dict(summary.filter_failures)}")
    logger.info("=" * 60)
    return 1 if summary.errors > 0 and summary.processed == 0 else 0


def _score_symbol(
    *,
    symbol: Symbol,
    target_date: date | None,
    market_config: MarketConfig,
    indicator_repo: IndicatorRepository,
    price_repo: PriceRepository,
    signal_repo: SignalRepository,
) -> dict | None:
    if target_date is None:
        latest_indicator = indicator_repo.get_latest(symbol.ticker)
        if latest_indicator is None:
            logger.warning(f"[scoring] {symbol.ticker}: no indicators yet")
            return None
    else:
        indicator_df = indicator_repo.get_df(symbol.ticker, start=target_date, end=target_date)
        if indicator_df.empty:
            logger.warning(f"[scoring] {symbol.ticker}: no indicator row for {target_date}")
            return None
        latest_indicator = indicator_df.iloc[-1].to_dict()
        latest_indicator["ticker"] = symbol.ticker

    signal_date = latest_indicator["calc_date"]

    price_df = price_repo.get_df(symbol.ticker, start=signal_date, end=signal_date)
    latest_close = None if price_df.empty else float(price_df.iloc[-1]["adj_close"])

    filter_result = apply_hard_filters(
        latest_indicator,
        latest_close=latest_close,
        liquidity_threshold=market_config.liquidity_threshold,
    )

    swing_result = compute_swing_score(
        latest_indicator=latest_indicator,
        latest_close=latest_close,
    )
    position_result = compute_position_score(
        latest_indicator,
        variant=market_config.scoring_variant or "income",
    )
    composite_result = compute_composite(
        ticker=symbol.ticker,
        market=symbol.market,
        swing_result=swing_result,
        position_result=position_result,
        filter_result=filter_result,
    )

    signal_repo.upsert(
        SignalRow(
            ticker=symbol.ticker,
            signal_date=signal_date,
            market=symbol.market,
            swing_score=composite_result.swing_score,
            position_score=composite_result.position_score,
            composite_score=composite_result.composite_score,
            recommendation=composite_result.recommendation,
            score_components=composite_result.score_components,
            llm_explanation=None,
        )
    )

    logger.info(
        f"[scoring] {symbol.ticker}: composite={composite_result.composite_score} "
        f"rec={composite_result.recommendation} "
        f"swing={composite_result.swing_score} pos={composite_result.position_score} "
        f"filter_passed={filter_result.passed}"
    )
    return {
        "recommendation": composite_result.recommendation,
        "filter_failures": filter_result.failures,
    }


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


def _parse_target_date(raw_value: str | None) -> date | None:
    if raw_value is None or raw_value.lower() == "latest":
        return None
    return date.fromisoformat(raw_value)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Chạy scoring từ indicator_daily vào signal_daily (v2)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--market",
        default=Market.VN.value,
        choices=[market.value for market in Market],
        help="Thị trường cần chạy scoring (mặc định: VN)",
    )
    parser.add_argument(
        "--ticker",
        default=None,
        help="Chỉ score một ticker cụ thể",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Giới hạn số symbols để test nhanh",
    )
    parser.add_argument(
        "--date",
        default="latest",
        help="Ngày cần score theo YYYY-MM-DD, hoặc 'latest' (mặc định)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    sys.exit(
        run(
            market=arguments.market,
            ticker=arguments.ticker,
            limit=arguments.limit,
            target_date=_parse_target_date(arguments.date),
        )
    )
