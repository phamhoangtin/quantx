from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

import pandas as pd


class BaseProvider(ABC):
    """
    Abstract base cho tất cả data providers (vnstock, yfinance, moomoo).

    Mọi provider phải trả về DataFrame chuẩn hoá với các columns:
        trade_date  : date
        open        : float
        high        : float
        low         : float
        close       : float
        adj_close   : float   (= close nếu provider không có adjusted data)
        volume      : int
    """

    @abstractmethod
    def fetch_ohlcv(
        self,
        ticker: str,
        start: date,
        end: date,
    ) -> pd.DataFrame:
        """
        Fetch OHLCV cho một ticker trong khoảng [start, end].

        Returns:
            DataFrame với columns: trade_date, open, high, low, close, adj_close, volume
            Sorted ascending theo trade_date.
            Empty DataFrame nếu không có dữ liệu.
        """
        ...

    @abstractmethod
    def fetch_symbols(self, market: str) -> list[dict]:
        """
        Fetch danh sách symbols của một thị trường.

        Returns:
            List of dicts: [{ticker, name, sector}, ...]
        """
        ...

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Tên nguồn dữ liệu — dùng để ghi vào cột 'source' trong price_daily."""
        ...

    # ── Helpers shared across providers ───────────────────────────────────

    @staticmethod
    def _normalise_df(df: pd.DataFrame) -> pd.DataFrame:
        """
        Đảm bảo DataFrame có đúng columns và kiểu dữ liệu.
        Gọi từ subclass trước khi return.
        """
        required = ["trade_date", "open", "high", "low", "close", "adj_close", "volume"]
        for col in required:
            if col not in df.columns:
                raise ValueError(f"Provider output thiếu column: {col}")

        df = df[required].copy()
        df["trade_date"] = pd.to_datetime(df["trade_date"]).dt.date
        for col in ["open", "high", "low", "close", "adj_close"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
        df["volume"] = pd.to_numeric(df["volume"], errors="coerce").fillna(0).astype(int)
        df = df.dropna(subset=["close"])
        df = df.sort_values("trade_date").reset_index(drop=True)
        return df
