"""
YfinanceProvider — universe seed + suffix + chuẩn hoá OHLCV.

Khoá:
  - fetch_symbols trả ticker ĐÃ kèm suffix sàn (.US/.HK/.SI/.T) — kể cả US, để không đè mã VN cùng tên.
  - HK/SG/JP kèm 1 pseudo-row cho index benchmark (^HSI/^STI/^N225); US không.
  - Market.JP có universe (trước đây rỗng → backfill JP nạp 0 mã).
  - fetch_ohlcv: 7 cột chuẩn, adj_close = close (auto_adjust), volume int, drop NaN close.
"""
from __future__ import annotations

import sys
import types
from datetime import date

import pandas as pd
import pytest

from app.core.constants import MARKET_BENCHMARKS, TICKER_SUFFIX, Market
from app.providers.global_markets.yfinance_provider import YfinanceProvider


# ── fetch_symbols ────────────────────────────────────────────────────────

@pytest.mark.parametrize("market", ["US", "HK", "SG", "JP"])
def test_every_global_market_has_universe(market):
    rows = YfinanceProvider().fetch_symbols(market)
    assert len(rows) > 5
    assert all(r["market"] == market for r in rows)


@pytest.mark.parametrize("market", ["US", "HK", "SG", "JP"])
def test_tickers_carry_exchange_suffix(market):
    suffix = TICKER_SUFFIX[market]
    rows = YfinanceProvider().fetch_symbols(market)
    equities = [r for r in rows if not r["ticker"].startswith("^")]
    assert equities, "phải có ít nhất vài mã cổ phiếu"
    assert all(r["ticker"].endswith(suffix) for r in equities)


def test_us_benchmark_is_regular_ticker():
    rows = YfinanceProvider().fetch_symbols("US")
    assert any(r["ticker"] == "SPY.US" == MARKET_BENCHMARKS["US"] for r in rows)


@pytest.mark.parametrize(
    "market,index",
    [("HK", "^HSI"), ("SG", "^STI"), ("JP", "^N225")],
)
def test_benchmark_index_pseudo_row_present(market, index):
    rows = YfinanceProvider().fetch_symbols(market)
    index_rows = [r for r in rows if r["ticker"] == index]
    assert len(index_rows) == 1
    assert index_rows[0]["market"] == market
    assert index_rows[0]["sector"] == "index"
    # mọi equity row trỏ benchmark về đúng index đó
    for r in rows:
        if r["ticker"] != index:
            assert r["benchmark"] == MARKET_BENCHMARKS[market] == index


def test_us_has_no_index_pseudo_row():
    rows = YfinanceProvider().fetch_symbols("US")
    assert all(not r["ticker"].startswith("^") for r in rows)


def test_unknown_market_returns_empty():
    assert YfinanceProvider().fetch_symbols("XX") == []
    assert YfinanceProvider().fetch_symbols(Market.VN) == []


# ── fetch_ohlcv (mock yfinance) ─────────────────────────────────────────

class _FakeYF(types.ModuleType):
    """Thay module yfinance — chỉ cần .download()."""

    def __init__(self, frame: pd.DataFrame):
        super().__init__("yfinance")
        self._frame = frame
        self.calls: list[dict] = []

    def download(self, ticker, **kwargs):  # noqa: D401
        self.calls.append({"ticker": ticker, **kwargs})
        return self._frame.copy()


@pytest.fixture
def fake_yf(monkeypatch):
    idx = pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"])
    frame = pd.DataFrame(
        {
            "Open": [10.0, 11.0, 12.0],
            "High": [10.5, 11.5, 12.5],
            "Low": [9.5, 10.5, 11.5],
            "Close": [10.2, 11.2, float("nan")],   # dòng cuối NaN close → bị drop
            "Volume": [1000, 2000, 3000],
        },
        index=idx,
    )
    mod = _FakeYF(frame)
    monkeypatch.setitem(sys.modules, "yfinance", mod)
    return mod


def test_fetch_ohlcv_normalised_schema(fake_yf):
    df = YfinanceProvider().fetch_ohlcv("AAPL", date(2024, 1, 1), date(2024, 1, 10))
    assert list(df.columns) == [
        "trade_date", "open", "high", "low", "close", "adj_close", "volume"
    ]
    assert len(df) == 2   # dòng NaN close đã bị loại
    assert (df["adj_close"] == df["close"]).all()   # auto_adjust
    assert df["volume"].dtype.kind in ("i", "u")
    assert df["trade_date"].iloc[0] == date(2024, 1, 2)


def test_fetch_ohlcv_end_is_made_inclusive(fake_yf):
    YfinanceProvider().fetch_ohlcv("AAPL", date(2024, 1, 1), date(2024, 1, 10))
    # yfinance end exclusive → provider phải +1 ngày
    assert fake_yf.calls[0]["end"] == "2024-01-11"


@pytest.mark.parametrize(
    "db_ticker,yahoo_ticker",
    [("AAPL.US", "AAPL"), ("BRK-B.US", "BRK-B"), ("0700.HK", "0700.HK"), ("^HSI", "^HSI")],
)
def test_fetch_ohlcv_strips_us_suffix_only(fake_yf, db_ticker, yahoo_ticker):
    # `.US` là hậu tố nội bộ của DB, Yahoo không hiểu; .HK/.SI/.T thì giữ nguyên
    YfinanceProvider().fetch_ohlcv(db_ticker, date(2024, 1, 1), date(2024, 1, 10))
    assert fake_yf.calls[0]["ticker"] == yahoo_ticker


def test_fetch_ohlcv_empty_frame_returns_empty_schema(monkeypatch):
    mod = _FakeYF(pd.DataFrame())
    monkeypatch.setitem(sys.modules, "yfinance", mod)
    df = YfinanceProvider().fetch_ohlcv("NOPE", date(2024, 1, 1), date(2024, 1, 2))
    assert df.empty
    assert list(df.columns) == [
        "trade_date", "open", "high", "low", "close", "adj_close", "volume"
    ]


def test_source_name():
    assert YfinanceProvider().source_name == "yfinance"
