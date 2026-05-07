from __future__ import annotations

import time
from datetime import date

import pandas as pd
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_fixed

from app.core.logging import logger
from app.providers.base import BaseProvider

_RATE_LIMIT_PHRASES = ("rate limit", "giới hạn api", "ratelimit")


def _is_rate_limit(exc: BaseException) -> bool:
    return any(p in str(exc).lower() for p in _RATE_LIMIT_PHRASES)


class VnstockProvider(BaseProvider):
    """
    Provider cho thị trường Việt Nam (HOSE/HNX/UPCOM) dùng thư viện vnstock.
    Source: VCI (mặc định) — ổn định nhất cho dữ liệu lịch sử.

    vnstock 3.x API:
        from vnstock import Vnstock
        stock = Vnstock().stock(symbol='VCB', source='VCI')
        df = stock.quote.history(start='YYYY-MM-DD', end='YYYY-MM-DD', interval='1D')
        # Columns: time, open, high, low, close, volume

    Rate limits (Guest):  20 req/phút  → dùng delay 3.5s giữa các ticker
    Rate limits (Community): 60 req/phút → delay 1s
    """

    def __init__(self, source: str = "VCI", api_key: str | None = None) -> None:
        self._source = source
        self._register_api_key(api_key)

    @property
    def source_name(self) -> str:
        return "vnstock"

    @staticmethod
    def _register_api_key(api_key: str | None) -> None:
        """
        Đăng ký vnstock Community API key (một lần, lưu vào vnai storage).
        Nếu key đã được đăng ký trước đó, bỏ qua.
        """
        key = api_key or ""
        if not key:
            from app.core.config import settings  # noqa: PLC0415
            key = settings.vnstock_api_key

        if not key:
            return  # Guest mode — không cần làm gì

        try:
            from vnstock.core.utils.auth import register_user  # noqa: PLC0415
            ok = register_user(api_key=key)
            if ok:
                logger.info("[vnstock] Community API key đã được đăng ký (60 req/phút)")
            else:
                logger.warning("[vnstock] Đăng ký API key thất bại, dùng Guest mode")
        except Exception as exc:
            logger.warning(f"[vnstock] Không thể đăng ký API key: {exc}")

    # ── Public API ────────────────────────────────────────────────────────

    @retry(
        retry=retry_if_exception(_is_rate_limit),
        stop=stop_after_attempt(5),
        wait=wait_fixed(65),       # chờ 65s khi bị rate limit
        reraise=True,
    )
    def fetch_ohlcv(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        """
        Fetch OHLCV từ VCI cho một mã VN.

        Args:
            ticker: Mã chứng khoán VN (VD: 'VCB', 'HPG')
            start: Ngày bắt đầu
            end: Ngày kết thúc

        Returns:
            DataFrame chuẩn hoá: trade_date, open, high, low, close, adj_close, volume
        """
        try:
            from vnstock import Vnstock  # noqa: PLC0415

            stock = Vnstock().stock(symbol=ticker, source=self._source)
            raw = stock.quote.history(
                start=start.strftime("%Y-%m-%d"),
                end=end.strftime("%Y-%m-%d"),
                interval="1D",
            )
        except Exception as exc:
            logger.warning(f"[vnstock] {ticker} fetch failed: {exc}")
            raise

        if raw is None or raw.empty:
            logger.debug(f"[vnstock] {ticker}: no data for {start} → {end}")
            return pd.DataFrame(columns=["trade_date", "open", "high", "low", "close", "adj_close", "volume"])

        df = raw.copy()

        # vnstock 3.x trả về cột 'time' chứa date
        date_col = "time" if "time" in df.columns else df.columns[0]
        df = df.rename(columns={date_col: "trade_date"})

        # VN stock không có adjusted price — dùng close
        df["adj_close"] = df["close"]

        # Đổi tên columns về lowercase nếu cần
        df.columns = [c.lower() for c in df.columns]

        return self._normalise_df(df)

    def fetch_symbols(self, market: str = "VN") -> list[dict]:
        """
        Fetch toàn bộ symbols niêm yết trên HOSE/HNX/UPCOM.

        Returns:
            [{ticker, name, sector}, ...]
        """
        try:
            from vnstock import Vnstock  # noqa: PLC0415

            # vnstock 3.x yêu cầu symbol= khi khởi tạo — dùng bất kỳ mã hợp lệ
            listing = Vnstock().stock(symbol="ACB", source=self._source).listing
            df = listing.all_symbols()
        except Exception as exc:
            logger.error(f"[vnstock] fetch_symbols failed: {exc}")
            return []

        if df is None or df.empty:
            return []

        results: list[dict] = []
        for _, row in df.iterrows():
            ticker = str(row.get("ticker") or row.get("symbol") or "").strip().upper()
            if not ticker:
                continue
            results.append({
                "ticker": ticker,
                "name": str(row.get("organ_name") or row.get("name") or ""),
                "sector": str(row.get("icb_name3") or row.get("sector") or ""),
                "market": market,
                "benchmark": "VNINDEX",
            })

        logger.info(f"[vnstock] fetch_symbols: {len(results)} symbols")
        return results
