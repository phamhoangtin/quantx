from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

import duckdb

from app.core.logging import logger
from app.providers.base import BaseProvider
from app.storage.repositories.price_repo import PriceRepository
from app.storage.repositories.symbol_repo import Symbol, SymbolRepository


@dataclass
class IngestionResult:
    ticker: str
    rows_added: int = 0
    status: str = "ok"        # ok | skipped | error
    error_msg: str = ""


@dataclass
class BatchIngestionSummary:
    total: int = 0
    ok: int = 0
    skipped: int = 0
    errors: int = 0
    rows_added: int = 0
    failed_tickers: list[str] = field(default_factory=list)


class PriceIngestion:
    """
    Core ETL: fetch OHLCV từ provider → upsert vào price_daily.

    Thiết kế:
    - Idempotent: kiểm tra last_date trước khi fetch, skip nếu đã up-to-date
    - Resume-friendly: chỉ fetch từ ngày chưa có trong DB
    - Ghi audit log vào ingestion_log sau mỗi ticker
    """

    def __init__(
        self,
        conn: duckdb.DuckDBPyConnection,
        provider: BaseProvider,
    ) -> None:
        self._conn = conn
        self._provider = provider
        self._price_repo = PriceRepository(conn)
        self._symbol_repo = SymbolRepository(conn)

    # ── Public ────────────────────────────────────────────────────────────

    def ingest_ticker(
        self,
        ticker: str,
        start: date,
        end: date,
        *,
        force: bool = False,
    ) -> IngestionResult:
        """
        Fetch + upsert OHLCV cho một ticker.

        Args:
            ticker: Mã chứng khoán
            start: Ngày bắt đầu muốn lấy
            end: Ngày kết thúc (inclusive)
            force: Nếu True, bỏ qua kiểm tra last_date và fetch lại toàn bộ

        Returns:
            IngestionResult với số rows đã insert
        """
        result = IngestionResult(ticker=ticker)

        # Tự động resume từ ngày tiếp theo sau last_date
        effective_start = start
        if not force:
            last_date = self._price_repo.get_last_date(ticker)
            if last_date is not None:
                if last_date >= end:
                    logger.debug(f"[ingest] {ticker}: đã có đến {last_date}, skip")
                    result.status = "skipped"
                    return result
                effective_start = last_date + timedelta(days=1)
                logger.debug(f"[ingest] {ticker}: resume từ {effective_start} (last={last_date})")

        if effective_start > end:
            result.status = "skipped"
            return result

        # Fetch
        try:
            df = self._provider.fetch_ohlcv(ticker, effective_start, end)
        except Exception as exc:
            error_msg = f"fetch failed: {exc}"
            logger.error(f"[ingest] {ticker}: {error_msg}")
            result.status = "error"
            result.error_msg = error_msg
            self._log_ingestion(ticker, end, 0, "error", error_msg)
            return result

        if df.empty:
            logger.info(f"[ingest] {ticker}: provider trả về empty DataFrame")
            result.status = "skipped"
            self._log_ingestion(ticker, end, 0, "ok", "")
            return result

        # Upsert
        try:
            rows_added = self._price_repo.upsert_df(df, ticker, self._provider.source_name)
        except Exception as exc:
            # Fallback sang phương thức row-by-row nếu sequence chưa setup
            logger.warning(f"[ingest] {ticker}: upsert_df failed ({exc}), thử upsert_df_simple")
            try:
                rows_added = self._price_repo.upsert_df_simple(df, ticker, self._provider.source_name)
            except Exception as exc2:
                error_msg = f"upsert failed: {exc2}"
                logger.error(f"[ingest] {ticker}: {error_msg}")
                result.status = "error"
                result.error_msg = error_msg
                self._log_ingestion(ticker, end, 0, "error", error_msg)
                return result

        result.rows_added = rows_added
        last_in_df = df["trade_date"].max()
        logger.info(f"[ingest] {ticker}: +{rows_added} rows (đến {last_in_df})")
        self._log_ingestion(ticker, last_in_df, rows_added, "ok", "")
        return result

    def ingest_batch(
        self,
        tickers: list[str],
        start: date,
        end: date,
        *,
        force: bool = False,
        request_delay: float = 0.0,
    ) -> BatchIngestionSummary:
        """
        Fetch + upsert cho nhiều tickers tuần tự.

        Args:
            request_delay: Giây chờ giữa mỗi request (tránh rate limit).
                           Guest vnstock: 3.5s  |  Community: 1.0s

        Returns:
            BatchIngestionSummary tổng hợp kết quả
        """
        import time

        summary = BatchIngestionSummary(total=len(tickers))

        for i, ticker in enumerate(tickers, 1):
            logger.info(f"[ingest] [{i}/{summary.total}] {ticker} ...")
            result = self.ingest_ticker(ticker, start, end, force=force)
            if request_delay > 0 and i < summary.total:
                time.sleep(request_delay)

            summary.rows_added += result.rows_added
            if result.status == "ok":
                summary.ok += 1
            elif result.status == "skipped":
                summary.skipped += 1
            else:
                summary.errors += 1
                summary.failed_tickers.append(ticker)

        logger.info(
            f"[ingest] batch done: {summary.ok} ok, {summary.skipped} skipped, "
            f"{summary.errors} errors, {summary.rows_added} total rows added"
        )
        return summary

    def ensure_symbols(self, symbol_dicts: list[dict]) -> int:
        """
        Upsert symbols vào bảng symbol nếu chưa tồn tại.
        Trả về số symbols đã xử lý.
        """
        symbols = [
            Symbol(
                ticker=s["ticker"],
                market=s.get("market", ""),
                name=s.get("name") or None,
                sector=s.get("sector") or None,
                benchmark=s.get("benchmark") or None,
                active=True,
            )
            for s in symbol_dicts
            if s.get("ticker")
        ]
        return self._symbol_repo.upsert_many(symbols)

    # ── Private ───────────────────────────────────────────────────────────

    def _log_ingestion(
        self,
        ticker: str,
        last_date: date | None,
        records_added: int,
        status: str,
        error_msg: str,
    ) -> None:
        """Ghi audit log vào ingestion_log."""
        try:
            row_id = self._conn.execute(
                "SELECT COALESCE(MAX(id), 0) + 1 FROM ingestion_log"
            ).fetchone()[0]

            self._conn.execute("""
                INSERT INTO ingestion_log
                    (id, ticker, data_type, last_date, records_added, status, error_msg, run_at)
                VALUES (?, ?, 'price', ?, ?, ?, ?, now())
            """, [row_id, ticker, str(last_date) if last_date else None,
                  records_added, status, error_msg or None])
        except Exception as exc:
            logger.warning(f"[ingest] log_ingestion failed for {ticker}: {exc}")
