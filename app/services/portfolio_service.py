"""
Portfolio service — chỉ đọc DB qua repository rồi CỘNG TỔNG.

KHÔNG có business logic mới ở đây: không chấm điểm, không quyết định mua/bán,
không recompute indicator. Chỉ:
  - market_value = last_close * quantity        (position đang mở)
  - cost_basis   = entry_price * quantity
  - unrealized   = market_value - cost_basis    (mở)
  - realized     = (exit_price - entry_price) * quantity   (đã đóng)
  - cap_pct      = sleeve_MV / total_MV         (live, theo giá hiện tại)
  - entitlement  = SUM(ledger.amount) + realized_pnl(position sleeve đã đóng)
  - breach       = sleeve_COST_BASIS > entitlement   (KHÔNG phải sleeve_MV)

Ngưỡng cảnh báo sleeve (10% / 15%) lấy từ `app/core/constants.py` — đã chốt
trong AGENTS.md, không phải quy tắc mới phát minh ở tầng này.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import duckdb

from app.core.constants import SLEEVE_CAP_HARD, SLEEVE_CAP_WARN
from app.core.logging import logger
from app.storage.repositories.portfolio_repo import (
    Position,
    PortfolioRepository,
    SleeveCapitalRepository,
)

BUCKETS = ("core", "sleeve")


@dataclass
class PositionView:
    """Position + các con số dẫn xuất thuần số học."""

    position: Position
    market_value: float | None
    cost_basis: float | None
    unrealized_pnl: float | None
    unrealized_pnl_pct: float | None
    realized_pnl: float | None
    holding_days: int | None


@dataclass
class BucketTotals:
    bucket: str
    position_count: int
    open_count: int
    market_value: float
    cost_basis: float
    unrealized_pnl: float
    realized_pnl: float


@dataclass
class SleeveStatus:
    """
    Hai cơ chế TÁCH BẠCH, cố ý dùng 2 mẫu số khác nhau:

    - cap_pct (đo EXPOSURE): sleeve_MV / total_MV — theo giá thị trường hiện tại.
      Sleeve phình to vì lãi vẫn là exposure thật, vẫn phải cảnh báo.
    - entitlement_breach (đo FUNDING): sleeve_COST_BASIS vs entitlement — vốn
      thực sự deploy vào position sleeve đang mở. KHÔNG dùng MV: MV chứa lãi
      chưa chốt, sleeve tự tăng giá không phải là "tiêu quá vốn được cấp".
    """

    sleeve_mv: float               # market value — dùng cho cap
    sleeve_cost_basis: float       # vốn deploy (position sleeve đang mở) — dùng cho entitlement
    total_mv: float
    cap_pct: float | None          # None khi total_mv == 0 (chia 0)
    cap_status: str                # ok | warn | breach | unknown
    entitlement: float | None      # None khi ledger chưa tồn tại
    entitlement_breach: bool | None
    entitlement_headroom: float | None
    entitlement_sources: dict[str, float] = field(default_factory=dict)


@dataclass
class SchemaStatus:
    """Trạng thái migration core/sleeve trên DB thật."""

    bucket_column: bool
    sleeve_ledger: bool
    reclassification_log: bool
    migration_pending: bool
    notes: list[str] = field(default_factory=list)


@dataclass
class PortfolioSnapshot:
    as_of: date | None
    positions: list[PositionView]
    totals: BucketTotals
    buckets: dict[str, BucketTotals]
    sleeve: SleeveStatus
    schema: SchemaStatus
    markets: list[str]
    warnings: list[str] = field(default_factory=list)


def _is_open(p: Position) -> bool:
    """Position mở = status 'open' (hoặc chưa set status nhưng chưa có exit_date)."""
    if p.status:
        return p.status == "open"
    return p.exit_date is None


def _build_view(p: Position, today: date | None) -> PositionView:
    qty = p.quantity
    cost_basis = (
        p.entry_price * qty if p.entry_price is not None and qty is not None else None
    )

    market_value: float | None = None
    unrealized: float | None = None
    unrealized_pct: float | None = None
    realized: float | None = None

    if _is_open(p):
        if p.last_close is not None and qty is not None:
            market_value = p.last_close * qty
            if cost_basis is not None:
                unrealized = market_value - cost_basis
                if cost_basis:
                    unrealized_pct = unrealized / cost_basis
    else:
        if p.exit_price is not None and p.entry_price is not None and qty is not None:
            realized = (p.exit_price - p.entry_price) * qty

    ref_date = p.exit_date or today
    holding_days = (
        (ref_date - p.entry_date).days
        if p.entry_date is not None and ref_date is not None
        else None
    )

    return PositionView(
        position=p,
        market_value=market_value,
        cost_basis=cost_basis,
        unrealized_pnl=unrealized,
        unrealized_pnl_pct=unrealized_pct,
        realized_pnl=realized,
        holding_days=holding_days,
    )


def _totals(bucket: str, views: list[PositionView]) -> BucketTotals:
    return BucketTotals(
        bucket=bucket,
        position_count=len(views),
        open_count=sum(1 for v in views if _is_open(v.position)),
        market_value=sum(v.market_value or 0.0 for v in views),
        cost_basis=sum(
            v.cost_basis or 0.0 for v in views if _is_open(v.position)
        ),
        unrealized_pnl=sum(v.unrealized_pnl or 0.0 for v in views),
        realized_pnl=sum(v.realized_pnl or 0.0 for v in views),
    )


def _cap_status(cap_pct: float | None) -> str:
    if cap_pct is None:
        return "unknown"
    if cap_pct > SLEEVE_CAP_HARD:
        return "breach"
    if cap_pct > SLEEVE_CAP_WARN:
        return "warn"
    return "ok"


def get_portfolio_snapshot(conn: duckdb.DuckDBPyConnection) -> PortfolioSnapshot:
    """Đọc danh mục + ledger, trả snapshot đã cộng tổng, tách core/sleeve."""
    repo = PortfolioRepository(conn)
    sleeve_repo = SleeveCapitalRepository(conn)

    has_bucket = repo.has_bucket_column()
    has_ledger = sleeve_repo.table_exists()
    has_reclass_log = bool(
        conn.execute(
            """
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_schema = 'main'
              AND table_name = 'position_reclassification_log'
            """
        ).fetchone()[0]
    )

    schema_notes: list[str] = []
    if not has_bucket:
        schema_notes.append(
            "portfolio_position chưa có cột `bucket` — mọi position đang được "
            "coi là `core`. Chạy migration core/sleeve để tách bucket thật."
        )
    if not has_ledger:
        schema_notes.append(
            "Bảng `sleeve_capital_ledger` chưa tồn tại — sleeve_entitlement = null."
        )
    if not has_reclass_log:
        schema_notes.append(
            "Bảng `position_reclassification_log` chưa tồn tại — chưa xem được "
            "lịch sử đổi bucket."
        )

    schema = SchemaStatus(
        bucket_column=has_bucket,
        sleeve_ledger=has_ledger,
        reclassification_log=has_reclass_log,
        migration_pending=not (has_bucket and has_ledger and has_reclass_log),
        notes=schema_notes,
    )

    as_of = repo.latest_price_date()
    positions = repo.list_positions()
    views = [_build_view(p, as_of) for p in positions]

    by_bucket: dict[str, list[PositionView]] = {b: [] for b in BUCKETS}
    for v in views:
        by_bucket.setdefault(v.position.bucket, []).append(v)

    buckets = {b: _totals(b, vs) for b, vs in by_bucket.items()}
    totals = _totals("all", views)

    sleeve_totals = buckets.get("sleeve", _totals("sleeve", []))
    sleeve_mv = sleeve_totals.market_value
    sleeve_cost_basis = sleeve_totals.cost_basis   # chỉ position đang mở
    total_mv = totals.market_value

    # CAP — đo exposure, dùng MV theo giá hiện tại (giữ nguyên).
    cap_pct = (sleeve_mv / total_mv) if total_mv else None

    # ENTITLEMENT — đo funding, dùng COST BASIS.
    #   entitlement = vốn ngoại sinh (ledger) + lãi/lỗ sleeve đã chốt (on-the-fly)
    # realized_pnl của bucket sleeve tính từ position đã đóng — không đọc ledger,
    # tránh double-source (xem AGENTS.md, decision 2026-07-31).
    ledger_total = sleeve_repo.ledger_total()
    sleeve_realized = sleeve_totals.realized_pnl
    entitlement = None if ledger_total is None else ledger_total + sleeve_realized

    sources = sleeve_repo.breakdown_by_event_type()
    if ledger_total is not None:
        sources["sleeve_realized_pnl"] = sleeve_realized   # derived, không nằm trong ledger

    sleeve = SleeveStatus(
        sleeve_mv=sleeve_mv,
        sleeve_cost_basis=sleeve_cost_basis,
        total_mv=total_mv,
        cap_pct=cap_pct,
        cap_status=_cap_status(cap_pct),
        entitlement=entitlement,
        entitlement_breach=(
            None if entitlement is None else sleeve_cost_basis > entitlement
        ),
        entitlement_headroom=(
            None if entitlement is None else entitlement - sleeve_cost_basis
        ),
        entitlement_sources=sources,
    )

    warnings: list[str] = []

    markets = sorted({p.market for p in positions if p.market})
    if len(markets) > 1:
        warnings.append(
            f"Danh mục có {len(markets)} thị trường ({', '.join(markets)}) — "
            "các tổng tiền đang cộng thẳng, CHƯA quy đổi tiền tệ."
        )

    missing_px = [
        v.position.ticker
        for v in views
        if _is_open(v.position) and v.position.last_close is None
    ]
    if missing_px:
        warnings.append(
            f"{len(missing_px)} mã đang mở nhưng không có giá trong price_daily "
            f"({', '.join(missing_px[:5])}) — không tính vào market value."
        )

    logger.info(
        f"[portfolio] {len(positions)} positions "
        f"(core={buckets.get('core', _totals('core', [])).position_count}, "
        f"sleeve={buckets.get('sleeve', _totals('sleeve', [])).position_count}), "
        f"total_mv={total_mv:,.0f}, cap={cap_pct if cap_pct is not None else 'n/a'}, "
        f"as_of={as_of}, migration_pending={schema.migration_pending}"
    )

    return PortfolioSnapshot(
        as_of=as_of,
        positions=views,
        totals=totals,
        buckets=buckets,
        sleeve=sleeve,
        schema=schema,
        markets=markets,
        warnings=warnings,
    )
