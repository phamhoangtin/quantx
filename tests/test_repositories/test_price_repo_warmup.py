"""
Regression: warmup của indicator pipeline phải đếm theo PHIÊN, không theo ngày lịch.

Bug gốc (`calc_indicators.py` trước 2026-08-04):
    price_start = last_calc_date - timedelta(days=400)

400 ngày lịch ≈ 275 phiên với mã thanh khoản tốt, nhưng mã UPCOM giao dịch thưa chỉ
có vài chục phiên trong cùng khoảng đó → thiếu bar cho EMA200/SMA200 → chỉ báo NULL
dù DB thừa lịch sử. Thực đo trên DB thật: DP2 chỉ 12 phiên, BCP 90 phiên.
"""
from __future__ import annotations

from datetime import date, timedelta

import duckdb
import pytest

from app.storage.repositories.price_repo import PriceRepository
from app.storage.schema import init_schema


@pytest.fixture()
def conn():
    connection = duckdb.connect(":memory:")
    init_schema(connection)
    yield connection
    connection.close()


def _seed(conn, ticker: str, trade_dates: list[date]) -> None:
    conn.execute(
        "INSERT INTO symbol (ticker, market, active) VALUES (?, 'VN', TRUE)", [ticker]
    )
    for offset, trade_date in enumerate(trade_dates):
        conn.execute(
            """
            INSERT INTO price_daily
                (id, ticker, trade_date, open, high, low, close, adj_close, volume)
            VALUES (?, ?, ?, 10, 11, 9, 10, 10, 1000)
            """,
            [offset + 1, ticker, trade_date],
        )


def test_dem_dung_so_phien(conn) -> None:
    """500 phiên liên tiếp, xin 400 → phải lùi đúng 400 phiên."""
    dates = [date(2024, 1, 1) + timedelta(days=i) for i in range(500)]
    _seed(conn, "AAA", dates)

    start = PriceRepository(conn).get_warmup_start("AAA", bars=400, before=dates[-1])

    assert start == dates[-400]
    count = conn.execute(
        "SELECT COUNT(*) FROM price_daily WHERE ticker='AAA' AND trade_date >= ?",
        [start],
    ).fetchone()[0]
    assert count == 400


def test_ma_thanh_khoan_thap_van_du_bar(conn) -> None:
    """
    Mã chỉ giao dịch 1 phiên/tuần: 400 phiên trải ~2800 ngày lịch.
    Cách cũ (400 ngày lịch) chỉ vớt được ~57 phiên.
    """
    dates = [date(2018, 1, 1) + timedelta(weeks=i) for i in range(450)]
    _seed(conn, "THIN", dates)
    repo = PriceRepository(conn)

    start = repo.get_warmup_start("THIN", bars=400, before=dates[-1])
    bars = conn.execute(
        "SELECT COUNT(*) FROM price_daily WHERE ticker='THIN' AND trade_date >= ?",
        [start],
    ).fetchone()[0]
    assert bars == 400

    cach_cu = dates[-1] - timedelta(days=400)
    bars_cach_cu = conn.execute(
        "SELECT COUNT(*) FROM price_daily WHERE ticker='THIN' AND trade_date >= ?",
        [cach_cu],
    ).fetchone()[0]
    assert bars_cach_cu < 200, "cách cũ phải thiếu bar — đây là lý do có bản fix"


def test_khong_du_phien_tra_none(conn) -> None:
    """Ít hơn `bars` phiên → None, để caller nạp toàn bộ lịch sử."""
    dates = [date(2026, 1, 1) + timedelta(days=i) for i in range(50)]
    _seed(conn, "NEW", dates)

    assert PriceRepository(conn).get_warmup_start("NEW", bars=400, before=dates[-1]) is None


def test_bo_qua_phien_sau_moc_before(conn) -> None:
    """Warmup nhìn ngược từ `before` — không được kéo bar tương lai vào."""
    dates = [date(2024, 1, 1) + timedelta(days=i) for i in range(500)]
    _seed(conn, "BBB", dates)

    before = dates[449]
    start = PriceRepository(conn).get_warmup_start("BBB", bars=100, before=before)

    assert start == dates[350]
    assert start < before
