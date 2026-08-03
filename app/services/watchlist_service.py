"""
Watchlist service — danh sách theo dõi DO USER chọn, kèm gợi ý từ scorer.

Hai nguồn TÁCH BẠCH, cố ý không trộn:
  - `items`       : bảng `watchlist` — ý muốn của người, chỉ đổi khi user thêm/xoá.
  - `suggestions` : cohort BUY/WATCH phiên gần nhất trong `signal_daily` — ý kiến
                    của máy, tính lại mỗi phiên, tự biến mất khi điểm rớt.

Gộp hai thứ này vào một danh sách sẽ khiến mã user pin biến mất lúc scorer đổi ý,
hoặc mã máy gợi ý trông như thể user đã chọn. Cả hai đều sai theo cách khó phát hiện.

ĐƠN VỊ TIỀN: `price_daily.close` là nghìn-VND (VN) → nhân `PRICE_SCALE` trước khi
trả ra. `watchlist.target_price` do user nhập nên ĐÃ là VND thật — không đụng tới.
So sánh hai vế mà quên scale thì lệch đúng 1000 lần.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

import duckdb

from app.core.logging import logger
from app.services.units import get_price_scale, scale_money
from app.storage.repositories.signal_repo import SignalRepository
from app.storage.repositories.symbol_repo import SymbolRepository
from app.storage.repositories.watchlist_repo import (
    WatchlistItem,
    WatchlistRepository,
)

# Recommendation được coi là "đáng gợi ý" cho watchlist.
SUGGESTION_RECOMMENDATIONS = ["BUY", "WATCH"]
DEFAULT_SUGGESTION_LIMIT = 10

# Cùng ngưỡng nghi-nhầm-đơn-vị với portfolio_service: lệch nghìn-VND ↔ VND là
# đúng 1000×, ngưỡng 100 chừa biên rộng mà không đụng mã tăng/giảm cực đoan.
UNIT_MISMATCH_RATIO = 100.0


@dataclass
class WatchlistRow:
    """1 mã đang theo dõi + giá/điểm mới nhất. Giá đã quy VND."""

    id: int
    ticker: str
    name: str | None
    market: str | None
    added_date: date | None
    note: str | None
    target_price: float | None       # VND thật (user nhập)
    close: float | None              # VND (đã scale)
    prev_close: float | None
    change_pct: float | None
    price_date: date | None
    signal_date: date | None
    composite_score: float | None
    recommendation: str | None
    distance_to_target_pct: float | None   # (target - close) / close


@dataclass
class WatchlistSuggestion:
    ticker: str
    name: str | None
    market: str | None
    composite_score: float | None
    recommendation: str | None
    signal_date: date | None
    close: float | None
    change_pct: float | None


@dataclass
class WatchlistView:
    as_of_price: date | None
    as_of_signal: date | None
    items: list[WatchlistRow] = field(default_factory=list)
    suggestions: list[WatchlistSuggestion] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class WatchlistError(Exception):
    """Lỗi nghiệp vụ watchlist — route map sang 4xx, không phải 500."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def _change_pct(close: float | None, prev_close: float | None) -> float | None:
    if close is None or prev_close in (None, 0):
        return None
    return (close - prev_close) / prev_close   # type: ignore[operator]


def get_watchlist(
    conn: duckdb.DuckDBPyConnection,
    market: str | None = None,
    suggestion_limit: int = DEFAULT_SUGGESTION_LIMIT,
) -> WatchlistView:
    """Danh sách theo dõi + gợi ý từ cohort BUY/WATCH phiên gần nhất."""
    repo = WatchlistRepository(conn)
    warnings: list[str] = []

    if not repo.table_exists():
        return WatchlistView(
            as_of_price=None,
            as_of_signal=None,
            warnings=[
                "Chưa có bảng `watchlist` trong DB — chạy scripts/init_db.py để tạo."
            ],
        )

    rows = repo.list_enriched()
    items: list[WatchlistRow] = []
    for r in rows:
        scale = get_price_scale(r.get("market"))
        close = scale_money(r["close"], scale)
        prev_close = scale_money(r["prev_close"], scale)
        target = r["target_price"]   # đã là VND thật — KHÔNG scale

        distance = None
        if target is not None and close not in (None, 0):
            distance = (target - close) / close   # type: ignore[operator]
            if close and target / close >= UNIT_MISMATCH_RATIO:
                warnings.append(
                    f"{r['ticker']}: giá mục tiêu {target:,.0f} lớn hơn giá thị "
                    f"trường {close:,.0f} tới {target / close:.0f} lần — nghi nhập "
                    "nhầm đơn vị (nhập VND thật, ví dụ 68000, không phải 68)."
                )

        items.append(
            WatchlistRow(
                id=r["id"],
                ticker=r["ticker"],
                name=r["name"],
                market=r["market"],
                added_date=r["added_date"],
                note=r["note"],
                target_price=target,
                close=close,
                prev_close=prev_close,
                change_pct=_change_pct(close, prev_close),
                price_date=r["price_date"],
                signal_date=r["signal_date"],
                composite_score=r["composite_score"],
                recommendation=r["recommendation"],
                distance_to_target_pct=distance,
            )
        )

    suggestions, as_of_signal = _build_suggestions(
        conn,
        exclude=repo.tickers(),
        market=market,
        limit=suggestion_limit,
    )

    as_of_price = max(
        (i.price_date for i in items if i.price_date), default=None
    )

    logger.info(
        f"[watchlist] {len(items)} mã theo dõi, {len(suggestions)} gợi ý "
        f"(as_of_signal={as_of_signal})"
    )
    return WatchlistView(
        as_of_price=as_of_price,
        as_of_signal=as_of_signal,
        items=items,
        suggestions=suggestions,
        warnings=warnings,
    )


def _build_suggestions(
    conn: duckdb.DuckDBPyConnection,
    exclude: set[str],
    market: str | None,
    limit: int,
) -> tuple[list[WatchlistSuggestion], date | None]:
    """Cohort BUY/WATCH phiên gần nhất, bỏ mã đã có trong watchlist."""
    signal_repo = SignalRepository(conn)
    as_of = signal_repo.get_latest_signal_date(market)
    if as_of is None:
        return [], None

    rows = signal_repo.get_by_date(
        as_of, market=market, recommendations=SUGGESTION_RECOMMENDATIONS
    )
    out: list[WatchlistSuggestion] = []
    for r in rows:
        if r["ticker"] in exclude:
            continue
        scale = get_price_scale(r.get("market"))
        out.append(
            WatchlistSuggestion(
                ticker=r["ticker"],
                name=r.get("name"),
                market=r.get("market"),
                composite_score=r.get("composite_score"),
                recommendation=r.get("recommendation"),
                signal_date=r.get("signal_date"),
                close=scale_money(r.get("close"), scale),
                change_pct=r.get("change_pct"),
            )
        )
        if len(out) >= limit:
            break
    return out, as_of


def add_to_watchlist(
    conn: duckdb.DuckDBPyConnection,
    ticker: str,
    target_price: float | None = None,
    note: str | None = None,
) -> WatchlistItem:
    """
    Thêm mã vào watchlist. Idempotent theo ticker (thêm lại = cập nhật note/target).

    `target_price` nhận VND THẬT — đúng con số nhìn thấy ở broker.
    """
    ticker = ticker.strip().upper()
    if not ticker:
        raise WatchlistError("Thiếu mã chứng khoán.", status_code=422)

    repo = WatchlistRepository(conn)
    if not repo.table_exists():
        raise WatchlistError(
            "Chưa có bảng `watchlist` trong DB — chạy scripts/init_db.py.",
            status_code=503,
        )

    symbol = SymbolRepository(conn).get(ticker)
    if symbol is None:
        # Chặn ở đây thay vì để FK nổ: FK error của DuckDB không nói được mã nào sai.
        raise WatchlistError(
            f"Không tìm thấy mã {ticker} trong bảng symbol.", status_code=404
        )

    if target_price is not None and target_price <= 0:
        raise WatchlistError("Giá mục tiêu phải lớn hơn 0.", status_code=422)

    item = repo.add(
        WatchlistItem(
            ticker=ticker,
            market=symbol.market,
            target_price=target_price,
            note=note,
        )
    )
    logger.info(f"[watchlist] + {ticker} (target={target_price}, note={note!r})")
    return item


def remove_from_watchlist(conn: duckdb.DuckDBPyConnection, ticker: str) -> None:
    ticker = ticker.strip().upper()
    repo = WatchlistRepository(conn)
    if not repo.table_exists():
        raise WatchlistError(
            "Chưa có bảng `watchlist` trong DB — chạy scripts/init_db.py.",
            status_code=503,
        )
    if not repo.remove(ticker):
        raise WatchlistError(
            f"{ticker} không nằm trong watchlist.", status_code=404
        )
    logger.info(f"[watchlist] − {ticker}")
