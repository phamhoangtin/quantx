"""
MoomooProvider — nguồn universe theo rổ chỉ số.

Khoá:
  - to_db_ticker: mã moomoo → ticker DB (= yfinance). Sai ở đây thì backfill 404 hàng loạt.
  - fetch_symbols: gộp nhiều rổ không trùng, bỏ mã sàn khác, GIỮ REIT (moomoo gắn "ETF"), kèm index benchmark.
  - OpenD tắt → MoomooError ngay, không treo.
"""
from __future__ import annotations

from contextlib import contextmanager

import pandas as pd
import pytest

from app.providers.global_markets.moomoo_provider import (
    MoomooError,
    MoomooProvider,
    to_db_ticker,
)


@pytest.mark.parametrize(
    "code,expected",
    [
        ("US.AAPL", "AAPL.US"),
        ("US.BRK.B", "BRK-B.US"),
        ("HK.00700", "0700.HK"),
        ("HK.00005", "0005.HK"),
        ("HK.09988", "9988.HK"),
        ("HK.80700", "80700.HK"),
        ("SG.D05", "D05.SI"),
        ("JP.7203", "7203.T"),
        ("SH.600519", None),
        ("AAPL", None),
    ],
)
def test_to_db_ticker(code, expected):
    assert to_db_ticker(code) == expected


class _FakeCtx:
    def __init__(self, plates: dict[str, pd.DataFrame]) -> None:
        self._plates = plates

    def get_plate_stock(self, plate):
        if plate not in self._plates:
            return -1, "unknown plate"
        return 0, self._plates[plate]


def _provider(monkeypatch, plates: dict[str, list[tuple[str, str, str]]]) -> MoomooProvider:
    frames = {
        k: pd.DataFrame(v, columns=["code", "stock_name", "stock_type"])
        for k, v in plates.items()
    }
    provider = MoomooProvider()

    @contextmanager
    def fake_ctx():
        yield _FakeCtx(frames)

    monkeypatch.setattr(provider, "_quote_ctx", fake_ctx)
    return provider


def test_fetch_symbols_merges_plates_and_dedupes(monkeypatch):
    provider = _provider(monkeypatch, {
        "A": [("HK.00700", "TENCENT", "STOCK"), ("HK.00005", "HSBC", "STOCK")],
        "B": [("HK.00700", "TENCENT", "STOCK"), ("HK.09988", "BABA-W", "STOCK")],
    })
    rows = provider.fetch_symbols("HK", ["A", "B"])
    tickers = [r["ticker"] for r in rows]
    assert tickers == ["0700.HK", "0005.HK", "9988.HK", "^HSI"]
    assert rows[0] == {
        "ticker": "0700.HK", "name": "TENCENT", "sector": "",
        "market": "HK", "benchmark": "^HSI",
    }
    assert rows[-1]["sector"] == "index" and rows[-1]["benchmark"] == ""


def test_fetch_symbols_keeps_reits_drops_foreign_market(monkeypatch):
    provider = _provider(monkeypatch, {
        "A": [
            ("US.AAPL", "Apple", "STOCK"),
            ("US.AMT", "American Tower", "ETF"),   # REIT trong S&P 500
            ("HK.00700", "TENCENT", "STOCK"),
        ],
    })
    rows = provider.fetch_symbols("US", ["A"])
    assert [r["ticker"] for r in rows] == ["AAPL.US", "AMT.US"]   # US không có pseudo-row index


def test_fetch_symbols_without_plates_raises(monkeypatch):
    provider = _provider(monkeypatch, {})
    with pytest.raises(MoomooError, match="--plates"):
        provider.fetch_symbols("JP", [])


def test_plate_error_raises(monkeypatch):
    monkeypatch.setattr(MoomooProvider._plate_stock.retry, "sleep", lambda _: None)
    provider = _provider(monkeypatch, {})
    with pytest.raises(MoomooError, match="NOPE"):
        provider.fetch_symbols("US", ["NOPE"])


def test_opend_down_fails_fast():
    provider = MoomooProvider(host="127.0.0.1", port=1)   # cổng không ai nghe
    with pytest.raises(MoomooError, match="OpenD"):
        provider.fetch_symbols("US", ["US..SPX"])
