from __future__ import annotations

from datetime import date

import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.constants import MARKET_BENCHMARKS, TICKER_SUFFIX, US_TICKER_SUFFIX, Market
from app.core.logging import logger
from app.providers.base import BaseProvider

# ─────────────────────────────────────────────────────────────────────────────
# Default ticker universes cho initial backfill (curated large-cap + ETF ngành).
# User có thể mở rộng sau bằng cách thêm row vào bảng `symbol`.
#
# Quy ước: KHÔNG kèm suffix ở đây. `fetch_symbols()` tự gắn TICKER_SUFFIX
# theo market (.US / .HK / .SI / .T) trước khi trả ra → downstream (backfill/sync)
# lưu nguyên vào `symbol.ticker` / `price_daily`.
# ─────────────────────────────────────────────────────────────────────────────
DEFAULT_US_TICKERS: list[str] = [
    # Mega-cap tech
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "AVGO",
    "ORCL", "CRM", "ADBE", "AMD", "INTC", "QCOM", "CSCO", "TXN", "IBM",
    # Finance
    "JPM", "BAC", "WFC", "GS", "MS", "C", "BLK", "SCHW", "AXP", "V", "MA",
    # Healthcare
    "JNJ", "UNH", "PFE", "ABBV", "MRK", "LLY", "TMO", "ABT", "DHR",
    # Consumer
    "WMT", "HD", "MCD", "COST", "NKE", "PG", "KO", "PEP", "SBUX", "DIS",
    # Industrials / energy
    "CAT", "BA", "GE", "HON", "UNP", "XOM", "CVX",
    # ETFs / benchmarks
    "SPY", "QQQ", "DIA", "IWM",
]

DEFAULT_HK_TICKERS: list[str] = [
    "0001", "0002", "0003", "0005", "0006", "0011", "0012", "0016", "0027",
    "0066", "0175", "0267", "0288", "0388", "0669", "0688", "0700", "0762",
    "0823", "0857", "0883", "0939", "0941", "0968", "1038", "1088", "1093",
    "1177", "1211", "1299", "1398", "1810", "1876", "1928", "1997", "2020",
    "2269", "2313", "2318", "2331", "2382", "2628", "2688", "3690", "3988",
    "9618", "9888", "9988", "9999",
]

DEFAULT_SG_TICKERS: list[str] = [
    "D05", "O39", "U11", "Z74", "C6L", "BN4", "A17U", "C38U", "G13", "C09",
    "U96", "S68", "Y92", "F34", "BS6", "H78", "J36", "J37", "ME8U", "M44U",
    "AJBU", "9CI", "U14", "S63", "D01",
]

DEFAULT_JP_TICKERS: list[str] = [
    "7203", "6758", "9984", "8306", "6861", "9432", "6098", "4063", "8035",
    "7974", "9433", "4568", "6501", "8058", "7267", "8316", "8411", "6902",
    "6367", "4502", "6594", "7741", "9983", "8001", "8031", "2914", "6273",
    "4661", "6981", "7751",
]

_TICKER_MAP: dict[str, list[str]] = {
    Market.US: DEFAULT_US_TICKERS,
    Market.HK: DEFAULT_HK_TICKERS,
    Market.SG: DEFAULT_SG_TICKERS,
    Market.JP: DEFAULT_JP_TICKERS,
}

# Index nào cần nạp như một "pseudo-ticker" trong price_daily để RS không chạy
# degraded. US không cần vì benchmark là SPY (đã nằm trong DEFAULT_US_TICKERS).
_BENCHMARK_INDEX_NAME: dict[str, str] = {
    Market.HK: "Hang Seng Index",
    Market.SG: "Straits Times Index",
    Market.JP: "Nikkei 225",
}


class YfinanceProvider(BaseProvider):
    """
    Provider cho thị trường US, HK, SG, JP dùng yfinance (EOD OHLCV, auto-adjust).

    yfinance API:
        import yfinance as yf
        df = yf.download(ticker, start=..., end=..., auto_adjust=True, progress=False)
        # Columns: Open, High, Low, Close, Volume
        # auto_adjust=True → Close đã adjusted cho split + dividend
    """

    @property
    def source_name(self) -> str:
        return "yfinance"

    # ── Public API ────────────────────────────────────────────────────────

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    def fetch_ohlcv(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        """
        Fetch OHLCV từ Yahoo Finance.

        Args:
            ticker: ticker DB đã đầy đủ suffix (VD: 'AAPL.US', '0700.HK',
                    'D05.SI', '7203.T', '^HSI'). `.US` bị cắt trước khi gọi Yahoo.
            start: Ngày bắt đầu
            end: Ngày kết thúc (exclusive trong yfinance — tự +1 ngày)

        Returns:
            DataFrame chuẩn hoá: trade_date, open, high, low, close, adj_close, volume
        """
        import yfinance as yf  # noqa: PLC0415
        from datetime import timedelta

        # yfinance end là exclusive — cộng thêm 1 ngày để lấy đủ end
        end_exclusive = end + timedelta(days=1)

        yf_ticker = ticker.removesuffix(US_TICKER_SUFFIX)

        try:
            raw = yf.download(
                yf_ticker,
                start=start.strftime("%Y-%m-%d"),
                end=end_exclusive.strftime("%Y-%m-%d"),
                auto_adjust=True,
                progress=False,
                multi_level_index=False,
            )
        except Exception as exc:
            logger.warning(f"[yfinance] {ticker} fetch failed: {exc}")
            raise

        if raw is None or raw.empty:
            logger.debug(f"[yfinance] {ticker}: no data for {start} → {end}")
            return pd.DataFrame(columns=["trade_date", "open", "high", "low", "close", "adj_close", "volume"])

        df = raw.copy()
        df.index.name = "trade_date"
        df = df.reset_index()

        # Normalise column names
        df.columns = [c.lower() for c in df.columns]

        # auto_adjust=True → close đã là adjusted close
        df["adj_close"] = df["close"]

        return self._normalise_df(df)

    def fetch_symbols(self, market: str) -> list[dict]:
        """
        Trả về danh sách default tickers theo market (seed cho backfill).
        Không query API — dùng hardcoded list.

        `ticker` đã kèm suffix sàn (.US/.HK/.SI/.T). Với HK/SG/JP còn kèm 1 row
        pseudo-ticker cho index benchmark (^HSI/^STI/^N225) để RS không degraded.
        """
        suffix = TICKER_SUFFIX.get(market, "")
        benchmark = MARKET_BENCHMARKS.get(market, "")
        tickers = _TICKER_MAP.get(market, [])

        rows: list[dict] = [
            {
                "ticker": t if t.startswith("^") else f"{t}{suffix}",
                "name": "",
                "sector": "",
                "market": market,
                "benchmark": benchmark,
            }
            for t in tickers
        ]

        # Pseudo-ticker cho index benchmark (HK/SG/JP). US bỏ qua vì dùng SPY.
        index_name = _BENCHMARK_INDEX_NAME.get(market)
        if index_name and benchmark and benchmark.startswith("^"):
            rows.append(
                {
                    "ticker": benchmark,
                    "name": index_name,
                    "sector": "index",
                    "market": market,
                    "benchmark": "",
                }
            )

        return rows
