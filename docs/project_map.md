# StockLens — Project Map

> Generated: 2026-04-14
> Trạng thái thực tế từ việc đọc từng file — không đoán.

---

## Phần 1 — Cây thư mục có chú thích

Ký hiệu:
- ✅ = có code thật, dùng được
- 🔲 = stub (chỉ 1 dòng comment hoặc rỗng hoàn toàn, chưa implement)
- ❌ = file không nên có / placeholder không cần thiết

```
QuantX/
│
├── .env.example                         🔲 rỗng — chưa có nội dung
├── .gitignore                           ✅ cấu hình gitignore
├── CLAUDE.md                            ✅ context + instructions cho Claude Code
├── Progress.md                          ✅ ghi chú tiến độ session
├── pyproject.toml                       🔲 rỗng — chưa cấu hình build tool
├── requirements.txt                     ✅ 59 dependencies đầy đủ, có comments
├── docker-compose.yml                   🔲 rỗng — chưa định nghĩa services
│
├── app/
│   ├── __init__.py                      🔲 rỗng
│   ├── main.py                          🔲 stub 1 dòng — FastAPI app chưa viết
│   │
│   ├── core/
│   │   ├── __init__.py                  🔲 rỗng
│   │   ├── config.py                    ✅ Pydantic BaseSettings — load .env, 16 env vars
│   │   ├── constants.py                 🔲 stub: "# Markets, benchmarks, timeframes"
│   │   ├── logging.py                   🔲 stub: "# Structured logging setup"
│   │   └── exceptions.py               🔲 stub: "# Custom exception hierarchy"
│   │
│   ├── providers/
│   │   ├── __init__.py                  🔲 rỗng
│   │   ├── base.py                      🔲 stub: "# Abstract BaseProvider"
│   │   ├── vn/
│   │   │   ├── __init__.py              🔲 rỗng
│   │   │   ├── vnstock_provider.py      🔲 stub: "# vnstock wrapper — OHLCV, dividends"
│   │   │   └── cafef_provider.py        🔲 stub: "# CafeF price fallback"
│   │   ├── global_markets/
│   │   │   ├── __init__.py              🔲 rỗng
│   │   │   ├── yfinance_provider.py     🔲 stub: "# yfinance wrapper"
│   │   │   └── moomoo_provider.py       🔲 stub: "# moomoo OpenD gateway wrapper"
│   │   └── news/
│   │       ├── __init__.py              🔲 rỗng
│   │       ├── cafef_news.py            🔲 stub: "# CafeF RSS + scraper"
│   │       └── reuters_provider.py      🔲 stub: "# Reuters RSS"
│   │
│   ├── features/
│   │   ├── __init__.py                  🔲 rỗng
│   │   ├── pipeline.py                  🔲 stub: "# Feature orchestration pipeline"
│   │   ├── trend.py                     🔲 stub: "# EMA, SMA, Golden/Death Cross, ADX"
│   │   ├── momentum.py                  🔲 stub: "# RSI, MACD, Stochastic, CCI"
│   │   ├── volatility.py                🔲 stub: "# Bollinger Bands, ATR"
│   │   ├── volume.py                    🔲 stub: "# OBV, VWAP, MFI"
│   │   ├── relative_strength.py         🔲 stub: "# RS Score vs benchmark"
│   │   └── dividend_filter.py           🔲 stub: "# Dividend yield vs risk-free rate"
│   │
│   ├── ingestion/
│   │   ├── __init__.py                  🔲 rỗng
│   │   ├── price_ingestion.py           🔲 stub: "# ETL: raw provider → price_daily"
│   │   ├── news_ingestion.py            🔲 stub: "# Pull + parse news headlines"
│   │   ├── dividend_ingestion.py        🔲 stub: "# Pull dividend history"
│   │   └── scheduler.py                 🔲 stub: "# APScheduler cron jobs"
│   │
│   ├── storage/
│   │   ├── __init__.py                  🔲 rỗng
│   │   ├── database.py                  ✅ DuckDB connection factory + db_session() context manager
│   │   ├── schema.py                    ✅ 10 CREATE TABLE + seed market_config + init_schema()
│   │   └── repositories/
│   │       ├── __init__.py              🔲 rỗng
│   │       ├── price_repo.py            ✅ PriceRepository: upsert_df, get_df, get_last_date, get_latest_close
│   │       ├── symbol_repo.py           ✅ SymbolRepository: upsert, get_all_active, get_tickers, count
│   │       ├── signal_repo.py           ✅ SignalRepository: upsert, get_top_today, get_history, get_latest
│   │       ├── indicator_repo.py        🔲 stub: "# CRUD for indicator_daily"
│   │       ├── event_repo.py            🔲 stub: "# CRUD for market_event"
│   │       └── portfolio_repo.py        🔲 stub: "# CRUD for portfolio_position"
│   │
│   ├── scoring/
│   │   ├── __init__.py                  🔲 rỗng
│   │   ├── swing_scorer.py              🔲 stub: "# Short-term 1-4 tuần"
│   │   ├── position_scorer.py           🔲 stub: "# Long-term 1-3 tháng"
│   │   ├── composite_scorer.py          🔲 stub: "# Final = 0.4*swing + 0.6*position"
│   │   └── screener.py                  🔲 stub: "# Filter + rank universe"
│   │
│   ├── agents/
│   │   ├── __init__.py                  🔲 rỗng
│   │   ├── base_agent.py                🔲 stub: "# Anthropic client wrapper"
│   │   ├── explainer.py                 🔲 stub: "# Indicator dict → 3-5 câu tiếng Việt"
│   │   ├── news_tagger.py               🔲 stub: "# headline → {event_type, sentiment} JSON"
│   │   ├── report_writer.py             🔲 stub: "# Top-10 signals → Telegram Markdown"
│   │   ├── qa_agent.py                  🔲 stub: "# NL question → SQL → answer"
│   │   └── prompt_templates/
│   │       ├── explain_signal.md        🔲 rỗng (1 byte)
│   │       ├── tag_news.md              🔲 rỗng
│   │       ├── morning_report.md        🔲 rỗng
│   │       └── qa_system.md             🔲 rỗng
│   │
│   ├── backtesting/
│   │   ├── __init__.py                  🔲 rỗng
│   │   ├── engine.py                    🔲 stub: "# vectorbt backtest runner"
│   │   ├── metrics.py                   🔲 stub: "# Sharpe, Sortino, max_drawdown"
│   │   └── report.py                    🔲 stub: "# Backtest result → report"
│   │
│   ├── services/
│   │   ├── __init__.py                  🔲 rỗng
│   │   ├── market_data_service.py       🔲 stub: "# Provider orchestration"
│   │   ├── signal_service.py            🔲 stub: "# Run full signal pipeline"
│   │   ├── backtest_service.py          🔲 stub: "# Backtest orchestration"
│   │   ├── notification_service.py      🔲 stub: "# Telegram bot sender"
│   │   └── market_config_service.py     🔲 stub: "# Read market_config from DB"
│   │
│   ├── api/
│   │   ├── __init__.py                  🔲 rỗng
│   │   ├── dependencies.py              🔲 stub: "# FastAPI dependency injection"
│   │   └── routes/
│   │       ├── __init__.py              🔲 rỗng
│   │       ├── signals.py               🔲 stub: "# GET /signals/today"
│   │       ├── market_data.py           🔲 stub: "# GET /prices/{ticker}"
│   │       ├── analysis.py              🔲 stub: "# GET /analysis/{ticker}"
│   │       ├── backtest.py              🔲 stub: "# POST /backtest/run"
│   │       └── portfolio.py             🔲 stub: "# CRUD /portfolio"
│   │
│   └── ui/
│       ├── __init__.py                  🔲 rỗng
│       ├── streamlit_app.py             🔲 stub: "# Streamlit entry point"
│       ├── components/
│       │   ├── candlestick.py           🔲 stub: "# Plotly candlestick chart"
│       │   ├── indicator_bar.py         🔲 stub: "# RSI/MACD gauge bars"
│       │   └── signal_card.py           🔲 stub: "# Signal summary card component"
│       └── pages/
│           ├── 01_morning_feed.py       🔲 stub: "# Daily top-10 signals feed"
│           ├── 02_stock_detail.py       🔲 stub: "# Single stock deep-dive"
│           ├── 03_backtest.py           🔲 stub: "# Backtest config + results"
│           └── 04_portfolio.py          🔲 stub: "# Portfolio tracker"
│
├── scripts/
│   ├── init_project.py                  ✅ 1208 dòng — tạo toàn bộ folder structure + stub files
│   ├── init_db.py                       ✅ Khởi tạo DuckDB schema, idempotent
│   ├── backfill_history.py              🔲 stub: "# Backfill N years of OHLCV"
│   ├── sync_prices_vn.py                🔲 stub: "# Daily VN price sync"
│   ├── sync_prices_global.py            🔲 stub: "# Daily global price sync"
│   ├── calc_indicators.py               🔲 stub: "# Compute all indicators"
│   ├── run_scoring.py                   🔲 stub: "# Score all symbols"
│   └── morning_report.py                🔲 stub: "# Morning report cron entry"
│
├── docs/
│   ├── architecture.md                  ✅ 325 dòng — full system design, data flow diagrams
│   ├── roadmap.md                       ✅ 23 dòng — phase roadmap
│   ├── signal_logic.md                  🔲 rỗng (0 bytes)
│   └── data_dictionary.md               🔲 rỗng (0 bytes)
│
├── notebooks/
│   ├── 01_data_exploration.ipynb        🔲 rỗng (0 bytes)
│   ├── 02_indicator_validation.ipynb    🔲 rỗng (0 bytes)
│   └── 03_backtest_analysis.ipynb       🔲 rỗng (0 bytes)
│
├── tests/
│   ├── __init__.py                      🔲 rỗng
│   ├── test_providers/
│   │   ├── __init__.py                  🔲 rỗng
│   │   ├── test_vnstock.py              🔲 rỗng
│   │   └── test_yfinance.py             🔲 rỗng
│   ├── test_features/
│   │   ├── __init__.py                  🔲 rỗng
│   │   ├── test_momentum.py             🔲 rỗng
│   │   ├── test_relative_strength.py    🔲 rỗng
│   │   └── test_rs.py                   🔲 stub: 1 dòng comment
│   ├── test_scoring/
│   │   ├── __init__.py                  🔲 rỗng
│   │   └── test_composite.py            🔲 rỗng
│   └── test_agents/
│       ├── __init__.py                  🔲 rỗng
│       └── test_explainer.py            🔲 rỗng
│
└── data/
    └── duckdb/                          (runtime — tạo sau khi chạy init_db.py)
```

> **Lưu ý quan trọng — broken imports hiện tại:**
> - `app/storage/database.py` import `from app.core.logging import logger` → `logging.py` là stub → app sẽ crash khi import
> - `app/storage/repositories/symbol_repo.py` import `from app.core.constants import Market` → `constants.py` là stub → sẽ crash
> - **Cần implement `core/logging.py` và `core/constants.py` trước khi chạy bất kỳ thứ gì.**

---

## Phần 2 — Trạng thái từng layer

```
Layer                    | Done | Total | %    | Status
-------------------------|------|-------|------|------------------
core/                    |  1   |   4   |  25% | 🔲 Blocking — logging.py, constants.py cần làm ngay
storage/schema+db        |  2   |   2   | 100% | ✅ Complete
storage/repositories     |  3   |   6   |  50% | 🔲 In progress (indicator/event/portfolio còn thiếu)
providers/               |  0   |   7   |   0% | 🔲 Not started
features/                |  0   |   7   |   0% | 🔲 Not started
ingestion/               |  0   |   4   |   0% | 🔲 Not started
scoring/                 |  0   |   4   |   0% | 🔲 Not started
agents/                  |  0   |   5   |   0% | 🔲 Not started (prompt templates rỗng)
backtesting/             |  0   |   3   |   0% | 🔲 Not started
services/                |  0   |   5   |   0% | 🔲 Not started
api/                     |  0   |   6   |   0% | 🔲 Not started
ui/                      |  0   |   8   |   0% | 🔲 Not started
scripts/                 |  2   |   8   |  25% | 🔲 In progress (init_project + init_db done)
docs/                    |  2   |   4   |  50% | 🔲 In progress
tests/                   |  0   |  10   |   0% | 🔲 Not started
```

**Tổng:** 10 files có code thật / ~103 files tổng cộng (~10%)

---

## Phần 3 — Dependency map

Chỉ các file **đã có code thật**. Mũi tên `→` nghĩa là "imports from".

```
app/core/config.py
  └── imports: pydantic_settings, pydantic (external only)
               (không import file nội bộ nào)

app/storage/schema.py
  └── imports: app.core.config → settings   (lazy import bên trong hàm)
               duckdb (external)

app/storage/database.py
  └── imports: app.core.config → settings
               app.core.logging → logger    ⚠️ BROKEN — logging.py là stub
               app.storage.schema → init_schema  (lazy import bên trong hàm)
               duckdb (external)

app/storage/repositories/price_repo.py
  └── imports: duckdb, pandas (external only)
               (không import file nội bộ nào)

app/storage/repositories/symbol_repo.py
  └── imports: app.core.constants → Market  ⚠️ BROKEN — constants.py là stub
               duckdb (external)

app/storage/repositories/signal_repo.py
  └── imports: duckdb, pandas, json (external only)
               (không import file nội bộ nào)

scripts/init_db.py
  └── imports: app.storage.schema → init_schema, SCHEMA_SQL
               duckdb (external)

scripts/init_project.py
  └── imports: os (external only)
               (standalone scaffolding script — không import app)
```

**Dependency graph (visual):**

```
                    ┌─────────────────┐
                    │  core/config.py │  ✅ (leaf — no internal deps)
                    └────────┬────────┘
                             │
              ┌──────────────┼──────────────┐
              ▼              ▼              ▼
        schema.py      database.py    (future files)
              │              │
              │         core/logging.py  ⚠️ stub
              │
              ▼
        init_db.py (script)


core/constants.py  ⚠️ stub
       │
       ▼
symbol_repo.py     (works once constants.py is implemented)
```

**Thứ tự implement để unblock toàn bộ storage layer:**

```
1. app/core/constants.py   → unblocks symbol_repo.py
2. app/core/logging.py     → unblocks database.py (và mọi file dùng logger)
3. app/core/exceptions.py  → unblocks providers, services
```

---

## Tóm tắt nhanh

| Metric | Số lượng |
|---|---|
| Tổng files (tất cả loại) | ~103 |
| Files có code thật | 10 |
| Files là stub / rỗng | ~93 |
| Python files có code thật | 8 |
| Python files là stub | ~62 |
| __init__.py (tất cả rỗng) | ~15 |
| Broken imports (cần fix ngay) | 2 |

**Layer cần implement tiếp theo (theo thứ tự ưu tiên):**

1. **`app/core/constants.py`** — Market enum, thresholds (blocking)
2. **`app/core/logging.py`** — Loguru setup (blocking)
3. **`app/core/exceptions.py`** — Exception hierarchy (blocking)
4. **`scripts/backfill_history.py` + `app/ingestion/price_ingestion.py`** — ETL VN prices (next milestone per CLAUDE.md)
5. **`app/providers/vn/vnstock_provider.py`** — cần có trước khi backfill
6. **`app/features/`** — tất cả 7 files indicators
7. **`app/scoring/`** — swing, position, composite
