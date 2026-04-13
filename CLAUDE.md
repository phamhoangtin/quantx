# StockLens — Claude Code Context

> Personal stock analysis app. Generates daily buy signals across Vietnamese (HOSE/HNX)
> and global markets (US, HK, SG) using quantitative technical analysis + LLM explanations.
> Built for a solo investor based in Singapore using moomoo.

---

## Trạng thái dự án hiện tại

**Session cuối**: April 2026
**Phase hiện tại**: Phase 1 — Data Foundation
**Bước đang làm**: Setup DuckDB schema XONG — tiếp theo: ETL VN prices

### Đã hoàn thành
- [x] Project scaffold (110+ files, 30 folders) — `init_project.py`
- [x] `app/core/config.py` — Pydantic Settings
- [x] `app/core/constants.py` — Markets, Recommendations, Indicator params
- [x] `app/core/logging.py` — Loguru
- [x] `app/core/exceptions.py` — Exception hierarchy
- [x] `app/storage/schema.py` — 10 bảng DuckDB đầy đủ
- [x] `app/storage/database.py` — Connection factory + db_session()
- [x] `app/storage/repositories/symbol_repo.py`
- [x] `app/storage/repositories/price_repo.py`
- [x] `app/storage/repositories/signal_repo.py`
- [x] `app/providers/base.py` — Abstract BaseProvider
- [x] `app/providers/vn/vnstock_provider.py`
- [x] `app/providers/global_markets/yfinance_provider.py`
- [x] `app/providers/global_markets/moomoo_provider.py`
- [x] `app/features/trend.py` — EMA, ADX, Golden/Death Cross
- [x] `app/features/momentum.py` — RSI, MACD, Stochastic, CCI
- [x] `app/features/volatility.py` — Bollinger Bands, ATR
- [x] `app/features/volume.py` — OBV, VWAP, MFI
- [x] `app/features/relative_strength.py` — RS Score vs benchmark
- [x] `app/features/dividend_filter.py` — Yield vs risk-free rate
- [x] `app/features/pipeline.py` — Feature orchestration
- [x] `app/scoring/composite_scorer.py` — 0.4*swing + 0.6*position
- [x] `app/agents/base_agent.py` — Anthropic client wrapper
- [x] `app/agents/prompt_templates/*.md` — 4 prompt templates
- [x] `scripts/init_db.py` — standalone DB init
- [x] `scripts/morning_report.py` — cron entry point
- [x] `.env.example`, `pyproject.toml`, `requirements.txt`
- [x] `docs/architecture.md` — full system design

### Chưa làm — theo thứ tự ưu tiên
- [ ] **TIEP THEO**: `scripts/backfill_history.py` + `app/ingestion/price_ingestion.py`
- [ ] `app/ingestion/scheduler.py` — APScheduler jobs
- [ ] `app/storage/repositories/indicator_repo.py`
- [ ] `app/scoring/swing_scorer.py`
- [ ] `app/scoring/position_scorer.py`
- [ ] `app/scoring/screener.py`
- [ ] `scripts/calc_indicators.py`
- [ ] `scripts/run_scoring.py`
- [ ] `app/agents/explainer.py`
- [ ] `app/agents/news_tagger.py`
- [ ] `app/agents/report_writer.py`
- [ ] `app/agents/qa_agent.py`
- [ ] `app/services/notification_service.py` — Telegram
- [ ] `app/ui/pages/01_morning_feed.py`
- [ ] `app/ui/pages/02_stock_detail.py`
- [ ] `app/ui/pages/03_backtest.py`
- [ ] `app/backtesting/engine.py`

---

## Mục tiêu sản phẩm

Mỗi sáng 07:00 SGT, hệ thống tự động:
1. Pull giá đóng cửa hôm qua (VN + Global)
2. Tính toàn bộ technical indicators
3. Scoring: swing + position → composite
4. Gửi Telegram: "Top 10 mã hôm nay + tại sao"
5. Update Streamlit dashboard

---

## Tech stack

| Layer | Technology | Ghi chú |
|---|---|---|
| Database | DuckDB | Embedded, zero-config. KHÔNG dùng PostgreSQL cho MVP |
| Data VN | vnstock (thinh-vu/vnstock) | source='VCI' |
| Data Global | moomoo-api + yfinance | moomoo cần OpenD gateway chạy |
| Indicators | pandas-ta | KHÔNG dùng TA-Lib |
| Backtesting | vectorbt | KHÔNG dùng backtrader hay zipline |
| Scheduler | APScheduler | |
| LLM | Anthropic Claude API | Model: claude-sonnet-4-20250514 |
| Notification | python-telegram-bot | |
| Dashboard | Streamlit (MVP) | |
| Config | pydantic-settings | |
| Retry | tenacity | Cho tất cả provider calls |
| Logging | loguru | KHÔNG dùng print() |

---

## Database schema — 10 bảng

File: `app/storage/schema.py`

```
symbol              ticker, market, sector, benchmark, active
price_daily         OHLCV + adj_close  [UNIQUE ticker+trade_date]
dividend            ex_date, pay_date, amount
indicator_daily     29 columns: trend/momentum/volatility/volume/derived
signal_daily        swing_score, position_score, composite_score, recommendation, llm_explanation
market_event        Memory Tracker — events pinned to price chart
portfolio_position  danh muc user
backtest_run        ket qua backtest
market_config       risk_free_rate theo market [DA SEED]
ingestion_log       audit trail
```

### market_config da seed san
| Market | Benchmark | Risk-free rate |
|---|---|---|
| VN | VNINDEX | 4.8% |
| US | SPY | 4.3% |
| HK | HSI | 4.2% |
| SG | STI | 3.7% |
| JP | NKY | 0.1% |

### Khoi tao DB
```bash
python scripts/init_db.py
```

---

## Scoring logic

```python
composite_score = 0.40 * swing_score + 0.60 * position_score

# Thresholds
composite >= 70  ->  BUY
composite >= 50  ->  WATCH
composite <  50  ->  AVOID
```

### Swing score inputs (short-term 1-4 tuan)
- RSI 14: vung 40-55 trong uptrend = pullback entry tot
- MACD histogram: turning positive
- Stochastic %K cross above %D from oversold
- Close above EMA20

### Position score inputs (long-term 1-3 thang)
- EMA20 > EMA50 > EMA200 (alignment)
- ADX > 25 (trend manh)
- rs_score_6m > 0 (outperform benchmark)
- yield_vs_rfr > 0 (dividend cao hon lai ngan hang)

---

## LLM agents

LLM chi o presentation layer. Signal engine la rule-based, deterministic.

| Agent | Input | Output |
|---|---|---|
| explainer.py | indicator dict | tieng Viet 3-5 cau |
| news_tagger.py | headline string | {event_type, sentiment, summary_vi} JSON |
| report_writer.py | top 10 signals | Telegram Markdown |
| qa_agent.py | cau hoi tu nhien | SQL -> execute -> tra loi |

---

## Cron schedule (SGT)

| Thoi gian | Script |
|---|---|
| 07:00 | scripts/morning_report.py |
| 08:00 | scripts/sync_prices_global.py |
| 08:30 | scripts/calc_indicators.py |
| 08:45 | scripts/run_scoring.py |
| 14:00 | scripts/sync_prices_vn.py |

---

## Environment variables

File: `.env` (copy tu `.env.example`)

```
DUCKDB_PATH=data/duckdb/stocklens.duckdb
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-sonnet-4-20250514
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...
MOOMOO_HOST=127.0.0.1
MOOMOO_PORT=11111
VN_RISK_FREE_RATE=0.048
US_RISK_FREE_RATE=0.043
TOP_N_SIGNALS=10
SWING_WEIGHT=0.40
POSITION_WEIGHT=0.60
ENABLE_LLM_EXPLANATIONS=true
ENABLE_TELEGRAM=true
```

---

## Code conventions

- `from __future__ import annotations` o dau moi file
- Type hints everywhere
- Repository pattern: UI/services KHONG query DuckDB truc tiep
- `async/await` cho HTTP, sync cho DuckDB
- `loguru logger` khong dung print()
- `tenacity` retry cho provider calls
- Moi script phai idempotent

---

## Quyet dinh da chot — KHONG thay doi

| Quyet dinh | Ly do |
|---|---|
| DuckDB khong phai PostgreSQL | Zero-config MVP |
| Luu indicator_daily | 700+ ma x daily = cham neu tinh on-the-fly |
| pandas-ta khong phai TA-Lib | Khong can compile C |
| vectorbt khong phai backtrader | Nhanh hon 50-100x |
| LLM chi o presentation layer | Signal phai deterministic |
| RS Score 6 thang vs benchmark | Stock +10% khi index +15% = yeu thuc su |
| Dividend yield vs risk-free rate | Filter co phieu re co nen tang |
| 2 score tach biet swing+position | Khac timeframe, khac signal |

---

## KHONG build

- ML price prediction
- Real-time intraday data
- Auto order execution
- Multi-user auth (v1)
- Redis (chua can)
- Zipline (deprecated)
- TA-Lib (compile phuc tap)

---

## Commands

```bash
# Setup lan dau
cp .env.example .env
pip install -r requirements.txt
python scripts/init_db.py

# Backfill 10 nam (chay mot lan)
python scripts/backfill_history.py --market VN --years 10
python scripts/backfill_history.py --market US --years 10

# Daily pipeline
python scripts/sync_prices_vn.py
python scripts/calc_indicators.py
python scripts/run_scoring.py
python scripts/morning_report.py

# UI & API
streamlit run app/ui/streamlit_app.py
uvicorn app.main:app --reload

# Tests
pytest tests/ -v
```

---

## Reference

- vnstock: https://vnstocks.com/docs
- moomoo API: https://openapi.moomoo.com/moomoo-api-doc/en/
- pandas-ta: https://github.com/twopirllc/pandas-ta
- vectorbt: https://vectorbt.dev
- DuckDB Python: https://duckdb.org/docs/api/python/overview