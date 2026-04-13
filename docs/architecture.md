# StockLens — Architecture

> **Mục tiêu cốt lõi**: Mỗi sáng 07:00 SGT, hệ thống tự động pull giá đóng cửa,
> tính toán technical indicators, scoring và gửi Telegram report
> "Top 10 mã nên xem xét hôm nay — và tại sao".

---

## Nguyên tắc thiết kế

| Nguyên tắc | Áp dụng cụ thể |
|---|---|
| Rule-based signal, không phải ML prediction | Scoring engine dùng weighted rules, không forecast giá |
| LLM chỉ ở presentation layer | Signal generation phải deterministic và testable |
| DuckDB MVP, migrate sau | Không cần server, analytical queries nhanh |
| Idempotent scripts | Mọi script đều safe để re-run |
| Hai thị trường song song | VN (vnstock) và Global (moomoo/yfinance) cùng pipeline |

---

## Tổng quan hệ thống — 6 lớp

```
┌─────────────────────────────────────────────────────┐
│  1. PROVIDERS       Data sources (VN + Global)       │
└──────────────────────────┬──────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────┐
│  2. INGESTION       ETL jobs, scheduler, retry       │
└──────────────────────────┬──────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────┐
│  3. STORAGE         DuckDB — 8 tables                │
└──────────────────────────┬──────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────┐
│  4. FEATURES        Indicators + Scoring engine      │
└──────────────────────────┬──────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────┐
│  5. LLM AGENTS      Explain, Tag, Report, Q&A        │
└──────────────────────────┬──────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────┐
│  6. OUTPUT          Telegram + Streamlit dashboard   │
└─────────────────────────────────────────────────────┘
```

---

## 1. Providers

Chỉ fetch raw data, không có business logic.

| Provider | Module | Thị trường | Dữ liệu |
|---|---|---|---|
| vnstock | `app/providers/vn/vnstock_provider.py` | VN (HOSE/HNX/UPCOM) | OHLCV 10 năm |
| moomoo OpenAPI | `app/providers/global_markets/moomoo_provider.py` | US, HK, SG, JP | OHLCV (yêu cầu OpenD gateway) |
| yfinance | `app/providers/global_markets/yfinance_provider.py` | US (backup) | OHLCV + dividends |
| CafeF scraper | `app/providers/vn/cafef_provider.py` | VN | Fallback price + news |
| Reuters RSS | `app/providers/news/reuters_provider.py` | Global | News headlines |

**Abstract base**: `app/providers/base.py` — tất cả providers implement `get_ohlcv()` và `get_dividends()`.

---

## 2. Ingestion

Chịu trách nhiệm crawl, sync định kỳ, retry khi lỗi.

```
app/ingestion/
├── price_ingestion.py      # Batch pull OHLCV → upsert price_daily
├── dividend_ingestion.py   # Corporate actions ETL → upsert dividend
├── news_ingestion.py       # Crawl headlines → raw JSON → news_tagger
└── scheduler.py            # APScheduler — định nghĩa tất cả cron jobs
```

Dùng `tenacity` cho retry logic. Mọi job đều ghi kết quả vào `ingestion_log`.

---

## 3. Storage — DuckDB

**Database file**: `data/duckdb/stocklens.duckdb`
**Schema init**: `app/storage/schema.py`

### 8 bảng chính

```
symbol              Master list — ticker, market, sector, benchmark
price_daily         OHLCV + adj_close (split/dividend adjusted)
dividend            Corporate actions — ex_date, amount
indicator_daily     Pre-computed indicators (không tính on-the-fly)
signal_daily        Scoring output — swing/position/composite score
market_event        Memory Tracker — news/events pinned to price chart
portfolio_position  Danh mục của user (dùng để tính P&L)
backtest_run        Kết quả backtesting
market_config       Risk-free rate theo thị trường (cập nhật hàng tháng)
ingestion_log       Audit trail cho mọi ETL job
```

### Lý do lưu `indicator_daily` thay vì tính on-the-fly
700+ mã × tất cả indicators = chậm nếu tính mỗi query.
Batch tính lúc 08:30 SGT → query buổi sáng gần như instant.

### Repository pattern
UI và services không query DuckDB trực tiếp.
Tất cả đi qua `app/storage/repositories/`.

---

## 4. Features & Scoring Engine

### 4a. Feature engineering

```
app/features/
├── trend.py              # EMA 20/50/200, ADX, Golden/Death Cross
├── momentum.py           # RSI, MACD, Stochastic, CCI, Williams %R
├── volatility.py         # Bollinger Bands, ATR
├── volume.py             # OBV, VWAP, MFI
├── relative_strength.py  # RS Score 6 tháng vs benchmark index
├── dividend_filter.py    # Dividend yield vs risk-free rate
└── pipeline.py           # Orchestrate tất cả → upsert indicator_daily
```

### 4b. Scoring engine — hai layer tách biệt

```
app/scoring/
├── swing_scorer.py       # Short-term (1–4 tuần): momentum + entry timing
├── position_scorer.py    # Long-term (1–3 tháng): trend quality + value
├── composite_scorer.py   # Final = 0.4 × swing + 0.6 × position
└── screener.py           # Filter universe → Top N candidates
```

**Công thức composite**:
```
composite_score = 0.40 × swing_score + 0.60 × position_score
```

**Recommendation thresholds**:
```
composite ≥ 70  →  BUY
composite ≥ 50  →  WATCH
composite  < 50 →  AVOID
```

### 4c. Các chỉ số đặc biệt quan trọng

**Relative Strength (RS Score)**
- `rs_score_6m = stock_return_126d - benchmark_return_126d`
- Dương = outperform index → dòng tiền đang ưu tiên mã này
- Là filter quan trọng nhất cho position trade

**Dividend Yield vs Risk-Free Rate**
- `yield_vs_rfr = dividend_yield_ttm - risk_free_rate`
- Dương = cổ phiếu trả lãi tốt hơn gửi ngân hàng
- Filter phụ để tránh buy cổ phiếu rẻ nhưng không có nền tảng

---

## 5. LLM Agents

LLM **không** tham gia signal generation.
LLM **chỉ** ở presentation layer — translate numbers thành ngôn ngữ.

```
app/agents/
├── base_agent.py          # Anthropic client wrapper
├── explainer.py           # Dict indicators → tiếng Việt explanation
├── news_tagger.py         # Headline → {event_type, sentiment, summary_vi}
├── report_writer.py       # Top signals → Telegram morning report
├── qa_agent.py            # Câu hỏi tự nhiên → SQL → trả lời
└── prompt_templates/
    ├── explain_signal.md
    ├── tag_news.md
    ├── morning_report.md
    └── qa_system.md
```

**Model**: `claude-sonnet-4-20250514`
**Cost ước tính**: < $5/tháng cho toàn bộ LLM layer

### Agent contracts

| Agent | Input | Output | Max tokens |
|---|---|---|---|
| explainer | indicator dict + ticker | string tiếng Việt | 512 |
| news_tagger | headline string | `{event_type, sentiment, summary_vi}` JSON | 200 |
| report_writer | list of top signals | Telegram Markdown string | 800 |
| qa_agent | câu hỏi tự nhiên | SQL query string | 300 |

---

## 6. Output

### 6a. Telegram bot
- Gửi morning report lúc 07:00 SGT
- Format: Markdown, bold tickers, bullet points
- Module: `app/services/notification_service.py`

### 6b. Streamlit dashboard
```
app/ui/pages/
├── 01_morning_feed.py    # Signal cards + filter pills (BUY/WATCH/VN/US)
├── 02_stock_detail.py    # Candlestick + indicators + Memory Tracker events
├── 03_backtest.py        # Equity curve + trade log + metrics
└── 04_portfolio.py       # Portfolio tracker + P&L
```

---

## Cron schedule (SGT)

| Thời gian | Script | Mô tả |
|---|---|---|
| 07:00 | `scripts/morning_report.py` | Tổng hợp signal → gửi Telegram |
| 08:00 | `scripts/sync_prices_global.py` | US close D-1 (17:00 EST = 06:00 SGT) |
| 08:30 | `scripts/calc_indicators.py` | Tính toàn bộ indicators |
| 08:45 | `scripts/run_scoring.py` | Tạo signal_daily cho tất cả active symbols |
| 09:00 | `scripts/news_ingestion.py` | Crawl + LLM tag tin tức qua đêm |
| 14:00 | `scripts/sync_prices_vn.py` | VN close 15:00 ICT = 14:00 SGT |

---

## Data flow chi tiết

### Giá cổ phiếu (hàng ngày)
```
Provider (vnstock/moomoo/yfinance)
  → price_ingestion.py           # fetch + validate
  → price_daily table            # upsert
  → features/pipeline.py         # calc indicators
  → indicator_daily table        # upsert
  → scoring engine               # swing + position score
  → signal_daily table           # upsert
  → agents/explainer.py          # LLM explanation
  → notification_service.py      # Telegram
```

### Tin tức / sự kiện (Memory Tracker)
```
Provider (CafeF/Reuters RSS)
  → news_ingestion.py            # crawl headlines
  → data/raw/news/               # lưu raw JSON
  → agents/news_tagger.py        # LLM: event_type + sentiment + summary_vi
  → market_event table           # upsert
  → pinned on price chart in UI
```

### Q&A tự nhiên
```
User input (tiếng Việt hoặc English)
  → agents/qa_agent.py           # text-to-SQL
  → DuckDB execute SELECT
  → format answer
  → UI / Telegram response
```

---

## Những gì KHÔNG build (intentional)

| Không build | Lý do |
|---|---|
| ML price prediction / forecast model | Không có edge thực, hallucination risk |
| Real-time / intraday data | Daily EOD đủ cho strategy này |
| Auto order execution | Analysis tool only — manual execute trên moomoo |
| Multi-user auth | Solo use cho v1 |
| Options / derivatives | Equities only |
| Redis | Chưa cần cho single-user |
| PostgreSQL | DuckDB đủ cho MVP |

---

## Tech stack

| Layer | Technology | Lý do chọn |
|---|---|---|
| Database | DuckDB | Embedded, zero-config, analytical queries nhanh |
| Data VN | vnstock | Tốt nhất cho HOSE/HNX, free, Python native |
| Data Global | moomoo-api + yfinance | Tận dụng account sẵn có |
| Indicators | pandas-ta | 130+ indicators, không cần TA-Lib compile |
| Backtesting | vectorbt | Vectorized, nhanh hơn backtrader 50-100x |
| Scheduler | APScheduler | Đơn giản, không cần Airflow giai đoạn đầu |
| LLM | Anthropic Claude API | claude-sonnet-4-20250514 |
| Notification | python-telegram-bot | Free, dễ format |
| Dashboard | Streamlit → FastAPI + Next.js | Streamlit cho MVP, migrate sau |
| Config | pydantic-settings | Type-safe .env loading |

---

## Roadmap

### Phase 1 — Data Foundation (Tuần 1–2)
- Setup DuckDB schema
- ETL pipeline: vnstock pull 10 năm VN
- ETL pipeline: yfinance/moomoo pull global
- Validate data quality

### Phase 2 — Analysis Engine (Tuần 3–6)
- Tính toàn bộ technical indicators
- RS Score vs benchmark
- Dividend yield filter
- Backtest 1–2 signal đơn giản để validate pipeline

### Phase 3 — Signal & Morning Report (Tuần 7–8)
- Composite scoring (swing + position)
- Screener: filter top 10 mỗi sáng
- Cron scheduler
- Telegram bot morning report
- LLM explanation layer

### Phase 4 — Dashboard (Tuần 9–12)
- Streamlit: Morning Feed page
- Streamlit: Stock Detail page (candlestick + Memory Tracker)
- Streamlit: Backtest results page
- LLM Q&A interface

### Phase 5 — Portfolio & Refinement (Tuần 13+)
- Portfolio tracker + P&L
- Backtest optimization (tune weights)
- Fundamental data (PE, ROE, EPS growth) — phase này mới thêm
- Position sizing (Markowitz — optional)