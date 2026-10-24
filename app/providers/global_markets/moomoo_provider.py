from __future__ import annotations

import socket
from contextlib import contextmanager
from typing import Iterator

import pandas as pd
from tenacity import retry, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.constants import MARKET_BENCHMARKS, TICKER_SUFFIX, Market
from app.core.logging import logger

# ─────────────────────────────────────────────────────────────────────────────
# Rổ chỉ số mặc định cho mỗi sàn — mã plate/index truyền cho `get_plate_stock`.
#
# Đã verify với OpenD thật 2026-10-11 (số mã trong ngoặc). Mã index dạng
# `<MARKET>..<SYMBOL>` KHÔNG xuất hiện trong `get_plate_list` (chỉ có plate ngành/
# chủ đề `LIST*`) — `--list-plates` không dò ra được, phải thử trực tiếp.
# ─────────────────────────────────────────────────────────────────────────────
DEFAULT_INDEX_PLATES: dict[str, list[str]] = {
    Market.US: ["US..SPX"],                               # S&P 500 (503)
    Market.HK: ["HK.800000", "HK.800100", "HK.800700"],   # HSI (95) + HSCEI (50) + HSTECH (30)
    Market.SG: ["SG..STI", "SG.LIST24223"],               # STI (30) + Next 50 (50)
    Market.JP: ["JP..N225"],                              # Nikkei 225 (225)
}

_BENCHMARK_INDEX_NAME: dict[str, str] = {
    Market.HK: "Hang Seng Index",
    Market.SG: "Straits Times Index",
    Market.JP: "Nikkei 225",
}


class MoomooError(RuntimeError):
    """OpenD không kết nối được hoặc trả lỗi."""


def to_db_ticker(code: str) -> str | None:
    """
    Đổi mã moomoo (`HK.00700`, `US.AAPL`) sang ticker lưu trong DB (`0700.HK`, `AAPL.US`).

    Trả None nếu market không hỗ trợ.
    """
    market, _, symbol = code.partition(".")
    if not symbol or market not in TICKER_SUFFIX:
        return None
    if market == Market.US:
        symbol = symbol.replace(".", "-")        # BRK.B → BRK-B (dạng Yahoo)
    elif market == Market.HK:
        # moomoo 5 chữ số (00700), Yahoo tối thiểu 4 (0700)
        symbol = symbol.lstrip("0").zfill(4)
    return f"{symbol}{TICKER_SUFFIX[market]}"


class MoomooProvider:
    """
    Nguồn UNIVERSE (danh sách mã theo rổ chỉ số) qua moomoo OpenD gateway.

    Không phải BaseProvider: không kéo OHLCV. Giá lịch sử vẫn đi qua
    YfinanceProvider vì moomoo giới hạn quota nến lịch sử theo số mã / 30 ngày.
    Cần OpenD chạy và đã đăng nhập tại `MOOMOO_HOST:MOOMOO_PORT`.
    """

    def __init__(self, host: str | None = None, port: int | None = None) -> None:
        self._host = host or settings.moomoo_host
        self._port = port or settings.moomoo_port

    @property
    def source_name(self) -> str:
        return "moomoo"

    # ── Public API ────────────────────────────────────────────────────────

    def fetch_symbols(self, market: str, plates: list[str] | None = None) -> list[dict]:
        """
        Thành phần các rổ chỉ số của `market`, gộp + khử trùng (mã sàn khác lẫn trong rổ bị bỏ).

        `ticker` đã ở dạng DB (kèm hậu tố sàn). HK/SG/JP kèm pseudo-row index benchmark
        (giống YfinanceProvider.fetch_symbols) để RS không degraded.
        """
        plates = plates if plates is not None else DEFAULT_INDEX_PLATES.get(market, [])
        if not plates:
            raise MoomooError(
                f"Chưa có mã rổ chỉ số cho {market} — truyền --plates"
            )

        benchmark = MARKET_BENCHMARKS.get(market, "")
        rows: dict[str, dict] = {}
        with self._quote_ctx() as ctx:
            for plate in plates:
                # KHÔNG lọc stock_type: moomoo gắn REIT trong S&P 500 là "ETF" (AMT, PLD, ...)
                df = self._plate_stock(ctx, plate)
                n_before = len(rows)
                for code, name in zip(df["code"], df["stock_name"]):
                    ticker = to_db_ticker(code)
                    if ticker is None or not code.startswith(f"{market}."):
                        continue
                    rows.setdefault(ticker, {
                        "ticker": ticker,
                        "name": name or "",
                        "sector": "",
                        "market": market,
                        "benchmark": benchmark,
                    })
                logger.info(f"[moomoo] {plate}: {len(df)} mã, +{len(rows) - n_before} mới")

        index_name = _BENCHMARK_INDEX_NAME.get(market)
        if index_name and benchmark.startswith("^"):
            rows[benchmark] = {
                "ticker": benchmark,
                "name": index_name,
                "sector": "index",
                "market": market,
                "benchmark": "",
            }
        return list(rows.values())

    def list_plates(self, market: str, keyword: str = "") -> pd.DataFrame:
        """Liệt kê plate của sàn (code, plate_name), lọc theo `keyword` — để dò mã rổ."""
        from moomoo import RET_OK, Plate  # noqa: PLC0415

        with self._quote_ctx() as ctx:
            ret, data = ctx.get_plate_list(market, Plate.ALL)
        if ret != RET_OK:
            raise MoomooError(f"get_plate_list({market}) lỗi: {data}")
        if keyword:
            data = data[data["plate_name"].str.contains(keyword, case=False, na=False)]
        return data[["code", "plate_name"]].reset_index(drop=True)

    # ── Private ───────────────────────────────────────────────────────────

    @staticmethod
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=3, max=30),   # get_plate_stock: 10 req/30s
        reraise=True,
    )
    def _plate_stock(ctx, plate: str) -> pd.DataFrame:
        from moomoo import RET_OK  # noqa: PLC0415

        ret, data = ctx.get_plate_stock(plate)
        if ret != RET_OK:
            raise MoomooError(f"get_plate_stock({plate}) lỗi: {data}")
        return data

    @contextmanager
    def _quote_ctx(self) -> Iterator:
        # OpenQuoteContext tự retry kết nối vô hạn khi OpenD tắt → kiểm tra cổng trước.
        try:
            socket.create_connection((self._host, self._port), timeout=3).close()
        except OSError as exc:
            raise MoomooError(
                f"Không kết nối được OpenD tại {self._host}:{self._port} — "
                "mở OpenD và đăng nhập trước"
            ) from exc

        from moomoo import OpenQuoteContext  # noqa: PLC0415

        ctx = OpenQuoteContext(host=self._host, port=self._port)
        try:
            yield ctx
        finally:
            ctx.close()
