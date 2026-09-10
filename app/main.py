"""
FastAPI app factory — serving layer cho frontend Next.js.

Chạy:
    uvicorn app.main:app --reload

Base path `/api` (khớp `front_end.md`). CORS mở cho dev server Next.js
tại http://localhost:3000.

CỐ Ý KHÔNG gọi `init_db()` lúc startup: `init_db()` → `init_schema()` sẽ apply
migration core/sleeve (bucket column + sleeve_capital_ledger +
position_reclassification_log) lên DB thật — phần đó đang CHỜ REVIEW. Serving
layer chỉ đọc; việc tạo/migrate schema để `scripts/init_db.py` làm khi có chủ đích.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    backtest,
    markets,
    portfolio,
    signals,
    stock,
    symbols,
    watchlist,
)
from app.core.config import settings
from app.core.logging import logger

ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]


def create_app() -> FastAPI:
    app = FastAPI(
        title="QuantX API",
        version="0.1.0",
        description="Serving layer đọc DuckDB cho QuantX frontend.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(backtest.router, prefix="/api")
    app.include_router(markets.router, prefix="/api")
    app.include_router(portfolio.router, prefix="/api")
    app.include_router(signals.router, prefix="/api")
    app.include_router(stock.router, prefix="/api")
    app.include_router(symbols.router, prefix="/api")
    app.include_router(watchlist.router, prefix="/api")

    @app.get("/api/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok", "duckdb_path": settings.duckdb_path}

    logger.info(f"[api] QuantX API ready — duckdb={settings.duckdb_path}")
    return app


app = create_app()
