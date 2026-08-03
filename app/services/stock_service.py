"""
Stock service — ĐỌC dữ liệu 1 mã cho màn stock detail.

Chỉ đọc + ghép, không tính lại chỉ báo, không chấm điểm. Ba nguồn:
    symbol            → metadata mã
    price_daily       → giá (chart dùng `close` RAW, xem AGENTS.md)
    indicator_daily   → 1 row indicator + percentile cross-sectional
    signal_daily      → score_components pass-through NGUYÊN TRẠNG

Quy ước ngày: thiếu `date` → lấy phiên gần nhất và trả kèm `as_of` để caller
biết dữ liệu tính đến bao giờ (indicator đang freeze @2026-05-07, giá mới hơn).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

import duckdb

from app.core.logging import logger
from app.storage.repositories.indicator_repo import IndicatorRepository
from app.storage.repositories.price_repo import PriceRepository
from app.storage.repositories.signal_repo import SignalRepository
from app.storage.repositories.symbol_repo import SymbolRepository
from app.services.units import (
    get_price_scale,
    scale_indicator_row,
    scale_price_row,
)

# Percentile cross-sectional cho stock detail (front_end.md §4.5).
PERCENTILE_COLUMNS = [
    "volatility_60d",
    "avg_value_20d",
    "current_drawdown",
    "distance_52w_high",
]


@dataclass
class StockSummary:
    ticker: str
    market: str | None
    name: str | None
    sector: str | None
    benchmark: str | None
    active: bool
    as_of: date | None
    price: dict[str, Any] | None


@dataclass
class StockIndicators:
    ticker: str
    as_of: date | None
    requested_date: date | None
    indicators: dict[str, Any]
    percentiles: dict[str, int | None]
    warnings: list[str] = field(default_factory=list)


@dataclass
class StockSignal:
    ticker: str
    as_of: date | None
    requested_date: date | None
    signal: dict[str, Any] | None
    warnings: list[str] = field(default_factory=list)


def get_stock_summary(
    conn: duckdb.DuckDBPyConnection, ticker: str
) -> StockSummary | None:
    """Metadata + giá phiên mới nhất. None nếu ticker không tồn tại."""
    symbol = SymbolRepository(conn).get(ticker)
    if symbol is None:
        return None

    price = PriceRepository(conn).get_latest_row(ticker)
    # Chuẩn hoá VND — FE không biết convention nghìn-VND của DB.
    price = scale_price_row(price, get_price_scale(symbol.market))
    return StockSummary(
        ticker=symbol.ticker,
        market=symbol.market,
        name=symbol.name,
        sector=symbol.sector,
        benchmark=symbol.benchmark,
        active=bool(symbol.active),
        as_of=price["trade_date"] if price else None,
        price=price,
    )


def get_stock_prices(
    conn: duckdb.DuckDBPyConnection,
    ticker: str,
    start: date | None = None,
    end: date | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """
    OHLCV cho chart. `close` là giá RAW (chưa adjusted) — KHÔNG dùng adj_close
    để vẽ. Giá đã chuẩn hoá về VND; `volume` giữ nguyên (số cổ phiếu).
    """
    rows = PriceRepository(conn).get_ohlcv(ticker, start=start, end=end, limit=limit)
    symbol = SymbolRepository(conn).get(ticker)
    scale = get_price_scale(symbol.market if symbol else None)
    if scale == 1:
        return rows
    return [r for r in (scale_price_row(r, scale) for r in rows) if r is not None]


def get_stock_indicators(
    conn: duckdb.DuckDBPyConnection,
    ticker: str,
    as_of: date | None = None,
    market: str | None = None,
) -> StockIndicators:
    """
    1 row `indicator_daily` (phiên <= as_of gần nhất) + percentile cross-sectional.

    Percentile tính trong universe cùng `calc_date`, scope theo market của chính
    mã đó (so sánh VN với VN, không trộn thị trường).
    """
    ind_repo = IndicatorRepository(conn)
    row = ind_repo.get_asof(ticker, as_of)
    warnings: list[str] = []

    if row is None:
        logger.warning(f"[stock] {ticker}: không có indicator (as_of={as_of})")
        return StockIndicators(
            ticker=ticker,
            as_of=None,
            requested_date=as_of,
            indicators={},
            percentiles={},
            warnings=[
                f"Chưa có indicator cho {ticker} — cần chạy calc_indicators.py."
            ],
        )

    calc_date = row.get("calc_date")
    if market is None:
        symbol = SymbolRepository(conn).get(ticker)
        market = symbol.market if symbol else None

    # Percentile tính TRƯỚC khi scale — rank không đổi theo hệ số nhân, và
    # scale rồi mới rank thì chỉ tốn công cho cùng kết quả.
    percentiles = ind_repo.get_percentiles(
        ticker, calc_date, PERCENTILE_COLUMNS, market=market
    )

    # Chuẩn hoá VND cho các cột mang đơn vị tiền (ema/sma/bb/atr/vwap/
    # avg_value/rolling_high_low). Ratio, %, rank, volume giữ nguyên.
    scaled = scale_indicator_row(row, get_price_scale(market))
    row = scaled if scaled is not None else row

    if as_of is not None and calc_date != as_of:
        warnings.append(
            f"Không có indicator đúng ngày {as_of} — đã lùi về {calc_date}."
        )

    return StockIndicators(
        ticker=ticker,
        as_of=calc_date,
        requested_date=as_of,
        indicators=row,
        percentiles=percentiles,
        warnings=warnings,
    )


def get_stock_signal(
    conn: duckdb.DuckDBPyConnection,
    ticker: str,
    as_of: date | None = None,
) -> StockSignal:
    """
    Signal + `score_components` PASS-THROUGH nguyên trạng.

    Không reshape, không đổi tên khoá, không bổ sung field: FE đọc đúng cấu trúc
    JSON mà `composite_scorer.py` đã ghi (swing/position breakdown, filter_failures,
    hurst...). Đổi shape ở đây là tự tạo ra nguồn sự thật thứ hai.
    """
    repo = SignalRepository(conn)
    row = repo.get_asof(ticker, as_of)
    warnings: list[str] = []

    if row is None:
        logger.warning(f"[stock] {ticker}: không có signal (as_of={as_of})")
        return StockSignal(
            ticker=ticker,
            as_of=None,
            requested_date=as_of,
            signal=None,
            warnings=[f"Chưa có signal cho {ticker} — cần chạy run_scoring.py."],
        )

    signal_date = row.get("signal_date")
    if as_of is not None and signal_date != as_of:
        warnings.append(
            f"Không có signal đúng ngày {as_of} — đã lùi về {signal_date}."
        )

    return StockSignal(
        ticker=ticker,
        as_of=signal_date,
        requested_date=as_of,
        signal=row,
        warnings=warnings,
    )
