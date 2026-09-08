"""
Portfolio service — khoá 3 thứ dễ sai và sai thì im lặng:

1. ĐƠN VỊ: `price_daily.close` là nghìn-VND, `portfolio_position.entry_price` là
   VND thật. Service phải nhân PRICE_SCALE vào `last_close` TRƯỚC khi tính.
   Quên → P&L, cap %, entitlement lệch đúng 1000 lần mà không báo động gì.

2. CAP dùng MV, ENTITLEMENT dùng COST BASIS — hai mẫu số khác nhau, CỐ Ý
   (AGENTS.md). Dùng lẫn là hỏng theo hai kiểu ngược nhau: sleeve lãi to sẽ bị
   báo "tiêu quá vốn" oan, hoặc sleeve phình vì lãi lại không bị cảnh báo.

3. Degrade khi chưa migrate: thiếu bảng ledger → entitlement `None`, KHÔNG phải
   0.0 (0.0 nghĩa là "có ledger nhưng chưa cấp vốn" — khác hẳn).
"""
from __future__ import annotations

from datetime import date, timedelta

import duckdb
import pytest

from app.core.constants import SLEEVE_HOLDING_ALARM_DAYS
from app.services.portfolio_service import (
    PortfolioError,
    create_position,
    get_portfolio_snapshot,
)
from app.storage.schema import init_schema

TODAY = date(2026, 8, 3)


@pytest.fixture()
def conn():
    connection = duckdb.connect(":memory:")
    init_schema(connection)
    yield connection
    connection.close()


def _symbol(conn, ticker: str, market: str = "VN", close: float | None = None) -> None:
    """Tạo mã + (tuỳ chọn) 1 phiên giá. `close` theo đơn vị GỐC của DB."""
    conn.execute(
        "INSERT INTO symbol (ticker, market, active) VALUES (?, ?, TRUE)",
        [ticker, market],
    )
    if close is not None:
        next_id = conn.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM price_daily"
        ).fetchone()[0]
        conn.execute(
            """
            INSERT INTO price_daily
                (id, ticker, trade_date, open, high, low, close, adj_close, volume)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 100000)
            """,
            [next_id, ticker, TODAY, close, close, close, close, close],
        )


def _position(
    conn,
    ticker: str,
    *,
    bucket: str = "core",
    qty: int = 100,
    entry_price: float = 50_000.0,
    market: str = "VN",
    entry_date: date | None = None,
    status: str = "open",
    exit_price: float | None = None,
    exit_date: date | None = None,
) -> int:
    next_id = conn.execute(
        "SELECT COALESCE(MAX(id), 0) + 1 FROM portfolio_position"
    ).fetchone()[0]
    conn.execute(
        """
        INSERT INTO portfolio_position
            (id, ticker, market, bucket, entry_date, entry_price, quantity,
             exit_date, exit_price, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        [
            next_id, ticker, market, bucket,
            entry_date or TODAY - timedelta(days=10),
            entry_price, qty, exit_date, exit_price, status,
        ],
    )
    return next_id


def _ledger(conn, amount: float, event_type: str = "alloc") -> None:
    next_id = conn.execute(
        "SELECT COALESCE(MAX(id), 0) + 1 FROM sleeve_capital_ledger"
    ).fetchone()[0]
    conn.execute(
        """
        INSERT INTO sleeve_capital_ledger (id, event_date, event_type, amount)
        VALUES (?, ?, ?, ?)
        """,
        [next_id, TODAY, event_type, amount],
    )


# ── 1. Đơn vị tiền ───────────────────────────────────────────────────────────

def test_last_close_vn_duoc_nhan_1000_truoc_khi_tinh_pnl(conn) -> None:
    """close=100 (nghìn-VND) = 100.000 đ; entry 90.000 đ → lãi 1.000.000 đ."""
    _symbol(conn, "FPT", "VN", close=100.0)
    _position(conn, "FPT", qty=100, entry_price=90_000.0)

    snap = get_portfolio_snapshot(conn)
    view = snap.positions[0]

    assert view.position.last_close == 100_000.0
    assert view.market_value == 10_000_000.0
    assert view.cost_basis == 9_000_000.0, "cost basis KHÔNG được scale"
    assert view.unrealized_pnl == 1_000_000.0
    assert view.unrealized_pnl_pct == pytest.approx(1 / 9)


def test_market_us_khong_bi_scale(conn) -> None:
    _symbol(conn, "AAPL", "US", close=200.0)
    _position(conn, "AAPL", qty=10, entry_price=150.0, market="US")

    view = get_portfolio_snapshot(conn).positions[0]
    assert view.position.last_close == 200.0
    assert view.market_value == 2_000.0
    assert view.unrealized_pnl == 500.0


def test_canh_bao_khi_nghi_nhap_nham_nghin_vnd(conn) -> None:
    """User gõ 68 thay vì 68000 → lệch 1000 lần. Cảnh báo, KHÔNG tự sửa."""
    _symbol(conn, "HPG", "VN", close=68.0)
    _position(conn, "HPG", entry_price=68.0)

    warnings = get_portfolio_snapshot(conn).warnings
    assert any("nghi nhập nhầm đơn vị" in w for w in warnings)


def test_ma_sap_sau_khong_bi_bao_nham_don_vi(conn) -> None:
    """Rơi 90% (ratio 10) là chuyện thật của thị trường — không phải lỗi nhập."""
    _symbol(conn, "ROS", "VN", close=100.0)
    _position(conn, "ROS", entry_price=1_000_000.0)

    assert not any(
        "nghi nhập nhầm" in w for w in get_portfolio_snapshot(conn).warnings
    )


def test_market_khong_scale_thi_khong_check_nham_don_vi(conn) -> None:
    """US scale=1 → tỷ lệ giá/vốn lớn không thể do lệch nghìn-VND."""
    _symbol(conn, "NVDA", "US", close=200.0)
    _position(conn, "NVDA", entry_price=0.5, market="US")

    assert not any(
        "nghi nhập nhầm" in w for w in get_portfolio_snapshot(conn).warnings
    )


# ── 2. Cap (MV) vs Entitlement (cost basis) ──────────────────────────────────

def _core_9m_sleeve(conn, sleeve_qty: int, sleeve_entry: float = 5_000.0) -> None:
    """core MV = 9.000.000; sleeve MV = sleeve_qty × 10.000."""
    _symbol(conn, "CORE", "VN", close=90.0)
    _symbol(conn, "SLV", "VN", close=10.0)
    _position(conn, "CORE", bucket="core", qty=100, entry_price=80_000.0)
    _position(conn, "SLV", bucket="sleeve", qty=sleeve_qty, entry_price=sleeve_entry)


def test_cap_dung_10pct_van_la_ok(conn) -> None:
    """Ngưỡng là `>`, không phải `>=` — đúng 10% chưa cảnh báo."""
    _core_9m_sleeve(conn, sleeve_qty=100)          # 1.000.000 / 10.000.000
    sleeve = get_portfolio_snapshot(conn).sleeve

    assert sleeve.cap_pct == pytest.approx(0.10)
    assert sleeve.cap_status == "ok"


def test_cap_tren_10pct_canh_bao_tren_15pct_co_do(conn) -> None:
    _core_9m_sleeve(conn, sleeve_qty=120)          # 1.200.000 / 10.200.000 ≈ 11,8%
    assert get_portfolio_snapshot(conn).sleeve.cap_status == "warn"


def test_cap_vuot_15pct_la_breach(conn) -> None:
    _core_9m_sleeve(conn, sleeve_qty=200)          # 2.000.000 / 11.000.000 ≈ 18,2%
    snap = get_portfolio_snapshot(conn)
    assert snap.sleeve.cap_pct > 0.15
    assert snap.sleeve.cap_status == "breach"


def test_danh_muc_rong_thi_cap_unknown_khong_chia_0(conn) -> None:
    snap = get_portfolio_snapshot(conn)
    assert snap.sleeve.cap_pct is None
    assert snap.sleeve.cap_status == "unknown"


def test_sleeve_lai_to_khong_bi_bao_tieu_qua_von(conn) -> None:
    """
    Đây là lý do entitlement dùng COST BASIS.
    Cấp 1.000.000, deploy 500.000, giá ×4 → MV 2.000.000 (> entitlement).
    Dùng MV sẽ báo breach oan dù chưa rót thêm đồng nào.
    """
    _symbol(conn, "CORE", "VN", close=90.0)
    _symbol(conn, "SLV", "VN", close=20.0)
    _position(conn, "CORE", bucket="core", qty=100, entry_price=80_000.0)
    _position(conn, "SLV", bucket="sleeve", qty=100, entry_price=5_000.0)
    _ledger(conn, 1_000_000.0)

    sleeve = get_portfolio_snapshot(conn).sleeve

    assert sleeve.sleeve_cost_basis == 500_000.0
    assert sleeve.sleeve_mv == 2_000_000.0
    assert sleeve.entitlement == 1_000_000.0
    assert sleeve.entitlement_breach is False
    assert sleeve.entitlement_headroom == 500_000.0
    # ...nhưng exposure vẫn phải bị soi: 2.000.000 / 11.000.000 ≈ 18%
    assert sleeve.cap_status == "breach"


def test_deploy_qua_von_duoc_cap_thi_breach_du_dang_lo(conn) -> None:
    """Ngược lại: cost 2.000.000 > entitlement 1.000.000 → breach, kể cả khi MV
    đã rơi xuống dưới entitlement (dùng MV sẽ bỏ sót)."""
    _symbol(conn, "SLV", "VN", close=5.0)
    _position(conn, "SLV", bucket="sleeve", qty=100, entry_price=20_000.0)
    _ledger(conn, 1_000_000.0)

    sleeve = get_portfolio_snapshot(conn).sleeve

    assert sleeve.sleeve_mv == 500_000.0
    assert sleeve.sleeve_cost_basis == 2_000_000.0
    assert sleeve.entitlement_breach is True
    assert sleeve.entitlement_headroom == -1_000_000.0


def test_entitlement_cong_lai_da_chot_tinh_on_the_fly(conn) -> None:
    """
    Lãi sleeve đã chốt KHÔNG nằm trong ledger (tránh double-source) — service
    tự cộng từ position sleeve đã đóng.
    """
    _symbol(conn, "SLV", "VN", close=10.0)
    _position(
        conn, "SLV", bucket="sleeve", qty=100,
        entry_price=20_000.0, exit_price=30_000.0,
        exit_date=TODAY, status="closed",
    )
    _ledger(conn, 1_000_000.0)

    sleeve = get_portfolio_snapshot(conn).sleeve

    assert sleeve.entitlement == 2_000_000.0        # 1.000.000 + 1.000.000 realized
    assert sleeve.entitlement_sources["alloc"] == 1_000_000.0
    assert sleeve.entitlement_sources["sleeve_realized_pnl"] == 1_000_000.0
    assert sleeve.sleeve_cost_basis == 0.0, "position đã đóng không còn chiếm vốn"
    assert sleeve.entitlement_breach is False


def test_ledger_rong_khac_ledger_chua_ton_tai(conn) -> None:
    """Có bảng nhưng chưa cấp vốn → entitlement 0.0 (deploy gì cũng là breach)."""
    _symbol(conn, "SLV", "VN", close=10.0)
    _position(conn, "SLV", bucket="sleeve", qty=100, entry_price=5_000.0)

    sleeve = get_portfolio_snapshot(conn).sleeve
    assert sleeve.entitlement == 0.0
    assert sleeve.entitlement_breach is True


def test_chua_migrate_thi_entitlement_none_va_bao_migration_pending(conn) -> None:
    conn.execute("DROP TABLE sleeve_capital_ledger")
    _symbol(conn, "SLV", "VN", close=10.0)
    _position(conn, "SLV", bucket="sleeve", qty=100, entry_price=5_000.0)

    snap = get_portfolio_snapshot(conn)

    assert snap.sleeve.entitlement is None, "None ≠ 0.0 — chưa biết, không phải hết vốn"
    assert snap.sleeve.entitlement_breach is None
    assert snap.schema.sleeve_ledger is False
    assert snap.schema.migration_pending is True
    assert snap.sleeve.cap_pct is not None, "cap vẫn tính được khi thiếu ledger"


# ── 3. Tách bucket, holding alarm, thiếu giá ─────────────────────────────────

def test_pnl_tach_hai_dong_core_va_sleeve(conn) -> None:
    _symbol(conn, "CORE", "VN", close=100.0)
    _symbol(conn, "SLV", "VN", close=10.0)
    _position(conn, "CORE", bucket="core", qty=100, entry_price=90_000.0)
    _position(conn, "SLV", bucket="sleeve", qty=100, entry_price=12_000.0)

    snap = get_portfolio_snapshot(conn)

    assert snap.buckets["core"].unrealized_pnl == 1_000_000.0
    assert snap.buckets["sleeve"].unrealized_pnl == -200_000.0
    assert snap.totals.unrealized_pnl == 800_000.0
    assert snap.buckets["core"].position_count == 1
    assert snap.buckets["sleeve"].position_count == 1


def test_holding_alarm_chi_ap_cho_sleeve_dang_mo(conn) -> None:
    old = TODAY - timedelta(days=SLEEVE_HOLDING_ALARM_DAYS + 1)
    _symbol(conn, "SLV", "VN", close=10.0)
    _symbol(conn, "CORE", "VN", close=10.0)
    _position(conn, "SLV", bucket="sleeve", entry_date=old, entry_price=5_000.0)
    _position(conn, "CORE", bucket="core", entry_date=old, entry_price=5_000.0)

    by_ticker = {v.position.ticker: v for v in get_portfolio_snapshot(conn).positions}

    assert by_ticker["SLV"].holding_period_alarm is True
    assert by_ticker["CORE"].holding_period_alarm is False, "core khác timeframe"
    assert by_ticker["SLV"].holding_days == SLEEVE_HOLDING_ALARM_DAYS + 1


def test_sleeve_dung_40_ngay_chua_bao_dong(conn) -> None:
    _symbol(conn, "SLV", "VN", close=10.0)
    _position(
        conn, "SLV", bucket="sleeve",
        entry_date=TODAY - timedelta(days=SLEEVE_HOLDING_ALARM_DAYS),
        entry_price=5_000.0,
    )
    assert get_portfolio_snapshot(conn).positions[0].holding_period_alarm is False


def test_ma_khong_co_gia_bi_canh_bao_va_khong_tinh_vao_mv(conn) -> None:
    _symbol(conn, "NEW", "VN", close=None)
    _position(conn, "NEW", qty=100, entry_price=10_000.0)

    snap = get_portfolio_snapshot(conn)

    assert snap.positions[0].market_value is None
    assert snap.totals.market_value == 0.0
    assert any("không có giá" in w for w in snap.warnings)


def test_nhieu_thi_truong_thi_canh_bao_chua_quy_doi_tien_te(conn) -> None:
    _symbol(conn, "FPT", "VN", close=100.0)
    _symbol(conn, "AAPL", "US", close=200.0)
    _position(conn, "FPT", entry_price=90_000.0)
    _position(conn, "AAPL", market="US", entry_price=150.0)

    snap = get_portfolio_snapshot(conn)
    assert snap.markets == ["US", "VN"]
    assert any("CHƯA quy đổi tiền tệ" in w for w in snap.warnings)


# ── create_position: validate ────────────────────────────────────────────────

def test_mo_vi_the_hop_le(conn) -> None:
    _symbol(conn, "FPT", "VN", close=100.0)
    pos_id = create_position(
        conn, "fpt", quantity=100, entry_price=90_000.0,
        bucket="sleeve", entry_date=TODAY, stop_loss=80_000.0,
    )

    row = conn.execute(
        "SELECT ticker, bucket, market, status FROM portfolio_position WHERE id = ?",
        [pos_id],
    ).fetchone()
    assert row == ("FPT", "sleeve", "VN", "open")


def test_stop_loss_khong_duoc_cao_hon_gia_von(conn) -> None:
    """Stop ≥ giá vốn = cắt lỗ ngay khi vừa mở → chặn thẳng."""
    _symbol(conn, "FPT", "VN", close=100.0)
    with pytest.raises(PortfolioError) as err:
        create_position(
            conn, "FPT", quantity=10, entry_price=90_000.0, stop_loss=90_000.0
        )
    assert err.value.status_code == 422


@pytest.mark.parametrize(
    "kwargs",
    [
        {"quantity": 0, "entry_price": 90_000.0},
        {"quantity": -5, "entry_price": 90_000.0},
        {"quantity": 10, "entry_price": 0.0},
        {"quantity": 10, "entry_price": 90_000.0, "bucket": "swing"},
    ],
)
def test_input_sai_bi_chan_o_service_khong_de_db_no(conn, kwargs) -> None:
    _symbol(conn, "FPT", "VN", close=100.0)
    with pytest.raises(PortfolioError) as err:
        create_position(conn, "FPT", **kwargs)
    assert err.value.status_code == 422


def test_ma_khong_ton_tai_tra_404_thay_vi_loi_fk(conn) -> None:
    with pytest.raises(PortfolioError) as err:
        create_position(conn, "ZZZZ", quantity=10, entry_price=1_000.0)
    assert err.value.status_code == 404
