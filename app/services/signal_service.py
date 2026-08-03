"""
Signal service — ĐỌC `signal_daily` cho serving layer (FastAPI).

Không có business logic mới: KHÔNG chấm điểm, KHÔNG quyết định BUY/WATCH/AVOID.
Điểm + recommendation đã nằm sẵn trong DB do `scripts/run_scoring.py` ghi;
service này chỉ chọn ngày, lọc, trả nguyên trạng.

(File này từng là stub "orchestrate: features → score → save" — phần orchestration
đó thực tế nằm ở `scripts/run_scoring.py`, không phải ở service layer.)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

import duckdb

from app.core.logging import logger
from app.services.units import get_price_scale, scale_money
from app.storage.repositories.signal_repo import SignalRepository

DEFAULT_RECOMMENDATIONS = ["BUY", "WATCH"]


@dataclass
class TodaySignals:
    as_of: date | None            # ngày signal thực sự dùng (có thể cũ hơn hôm nay)
    requested_date: date | None   # ngày caller yêu cầu (None = lấy mới nhất)
    market: str | None
    recommendations: list[str]
    signals: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def get_today_signals(
    conn: duckdb.DuckDBPyConnection,
    market: str | None = None,
    recommendations: list[str] | None = None,
    signal_date: date | None = None,
) -> TodaySignals:
    """
    Signal của ngày mới nhất trong DB (hoặc `signal_date` nếu truyền).

    Thiếu ngày → dùng ngày signal mới nhất và báo qua `as_of`. Đây KHÔNG phải
    "hôm nay" theo lịch: pipeline chưa chạy thì as_of sẽ cũ, FE phải hiện ngày đó.
    """
    repo = SignalRepository(conn)
    recs = (
        list(recommendations)
        if recommendations is not None
        else list(DEFAULT_RECOMMENDATIONS)
    )
    warnings: list[str] = []

    as_of = signal_date or repo.get_latest_signal_date(market)

    if as_of is None:
        logger.warning(f"[signals] không có signal nào trong DB (market={market})")
        return TodaySignals(
            as_of=None,
            requested_date=signal_date,
            market=market,
            recommendations=recs,
            signals=[],
            warnings=["Chưa có signal nào trong DB — cần chạy run_scoring.py."],
        )

    rows = repo.get_by_date(as_of, market=market, recommendations=recs or None)

    # Ngày yêu cầu không có data → lùi về ngày gần nhất thay vì trả rỗng.
    if signal_date is not None and not rows:
        fallback = repo.get_latest_signal_date(market)
        if fallback is not None and fallback != signal_date:
            rows = repo.get_by_date(
                fallback, market=market, recommendations=recs or None
            )
            warnings.append(
                f"Không có signal ngày {signal_date} — đã lùi về {fallback}."
            )
            as_of = fallback

    # Chuẩn hoá VND. Scale theo market của TỪNG signal (list có thể trộn
    # nhiều thị trường khi caller không truyền `market`).
    # `change_pct` là tỷ lệ → KHÔNG scale.
    for r in rows:
        scale = get_price_scale(r.get("market"))
        if scale != 1:
            r["close"] = scale_money(r["close"], scale)
            r["prev_close"] = scale_money(r["prev_close"], scale)

    logger.info(
        f"[signals] as_of={as_of} market={market} rec={recs} → {len(rows)} signal"
    )
    return TodaySignals(
        as_of=as_of,
        requested_date=signal_date,
        market=market,
        recommendations=recs,
        signals=rows,
        warnings=warnings,
    )
