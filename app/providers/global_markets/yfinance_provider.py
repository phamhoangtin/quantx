from __future__ import annotations

from datetime import date

import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.constants import YFINANCE_SUFFIX, Market
from app.core.logging import logger
from app.providers.base import BaseProvider

# Danh sách US ticker thông dụng cho initial backfill
# User có thể mở rộng sau trong bảng symbol
DEFAULT_US_TICKERS: list[str] = [
    # Mega-cap tech
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "AVGO",
    # Finance
    "JPM", "BAC", "WFC", "GS", "MS",
    # Healthcare
    "JNJ", "UNH", "PFE", "ABBV",
    # Consumer
    "WMT", "HD", "MCD", "COST", "NKE",
    # ETFs / Benchmarks
    "SPY", "QQQ", "DIA", "IWM",
]

DEFAULT_HK_TICKERS: list[str] = [
    "0005", "0700", "0941", "1299", "2318", "0388", "0016", "0011",
    "1398", "3988", "2628", "0939", "0883",
]

DEFAULT_SG_TICKERS: list[str] = [
    "D05", "O39", "U11", "Z74", "C6L", "BN4", "A17U", "C38U",
]


class YfinanceProvider(BaseProvider):
    """
    Provider cho thị trường US, HK, SG dùng yfinance.

    yfinance API:
        import yfinance as yf
        df = yf.download(ticker, start=..., end=..., auto_adjust=True, progress=False)
        # Columns (MultiIndex nếu nhiều tickers): Open, High, Low, Close, Volume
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
            ticker: yfinance ticker (VD: 'AAPL', '0700.HK', 'D05.SI')
            start: Ngày bắt đầu
            end: Ngày kết thúc (exclusive trong yfinance — tự +1 ngày)

        Returns:
            DataFrame chuẩn hoá: trade_date, open, high, low, close, adj_close, volume
        """
        import yfinance as yf  # noqa: PLC0415
        from datetime import timedelta

        # yfinance end là exclusive — cộng thêm 1 ngày để lấy đủ end
        end_exclusive = end + timedelta(days=1)

        try:
            raw = yf.download(
                ticker,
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

    def fetch_ohlcv_with_market(
        self,
        ticker: str,
        market: str,
        start: date,
        end: date,
    ) -> pd.DataFrame:
        """
        Fetch OHLCV tự động thêm suffix theo market (HK → .HK, SG → .SI).
        """
        suffix = YFINANCE_SUFFIX.get(market, "")
        yf_ticker = ticker if ticker.endswith(suffix) else f"{ticker}{suffix}"
        return self.fetch_ohlcv(yf_ticker, start, end)

    def fetch_symbols(self, market: str) -> list[dict]:
        """
        Trả về danh sách default tickers theo market.
        Không query API — dùng hardcoded list làm seed.
        """
        benchmark_map = {
            Market.US: "SPY",
            Market.HK: "^HSI",
            Market.SG: "^STI",
        }
        ticker_map = {
            Market.US: DEFAULT_US_TICKERS,
            Market.HK: DEFAULT_HK_TICKERS,
            Market.SG: DEFAULT_SG_TICKERS,
        }
        suffix = YFINANCE_SUFFIX.get(market, "")
        benchmark = benchmark_map.get(market, "")
        tickers = ticker_map.get(market, [])

        return [
            {
                "ticker": t,
                "name": "",
                "sector": "",
                "market": market,
                "benchmark": benchmark,
                "yf_ticker": f"{t}{suffix}" if not t.startswith("^") else t,
            }
            for t in tickers
        ]
