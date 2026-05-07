# StockLens — Tasks

> Spec: **stocklens-mvp**. Steering: [AGENTS.md](AGENTS.md).
> Update mỗi khi hoàn thành 1 task hoặc có DB snapshot mới.

---

## Current state

- **Phase**: 1 → 2 (Indicator & Scoring Engine)
- **Last session**: 2026-05-08
- **Đang làm**: Daily pipeline runtime — sync VN price ✅, sắp chạy `calc_indicators.py` full

### DB snapshot (2026-05-08)

| Bảng | Rows | Note |
|---|---|---|
| `symbol` | 1,540 | VN HOSE + HNX + UPCOM |
| `price_daily` | **3,390,423** | 2009-01-16 → **2026-05-07** (mới sync) |
| `indicator_daily` | 4,420 | Mới chỉ 2 ticker (test) — cần chạy full |
| `signal_daily` | 2 | Test data (AVOID × 2) — sẽ overwrite |
| `market_config` | 5 | VN/US/HK/SG/JP đã seed |
| `ingestion_log` | ~3,100 | Audit trail |

Coverage `price_daily` per ticker (last_date):
- 895 ticker tới 2026-05-07 (chuẩn)
- ~600 ticker trễ 1–10 phiên (UPCOM thanh khoản thấp)
- 2 ticker fail: `EGL`, `UTT` (likely delisted)

---

## ✅ Done

### Foundation
- [x] Project scaffold — 110+ files, 30 folders (`init_project.py`)
- [x] Core: `config.py` (pydantic), `constants.py`, `logging.py` (loguru), `exceptions.py`
- [x] Storage: `schema.py` (10 bảng), `database.py`, repos (`symbol`, `price`, `indicator`, `signal`)

### Providers
- [x] `BaseProvider` abstract
- [x] `VnstockProvider` — VCI source, Community API key, rate-limit retry
- [x] `YfinanceProvider` — auto_adjust, end+1day fix
- [x] `MoomooProvider` — OpenD gateway client

### Ingestion
- [x] `PriceIngestion` — idempotent, resume-friendly, audit log
- [x] `scripts/init_db.py`
- [x] `scripts/backfill_history.py` — N năm, idempotent, rate-limit tiers

### Features (indicators)
- [x] `trend.py` — EMA, ADX, Golden/Death Cross
- [x] `momentum.py` — RSI, MACD, Stochastic, CCI
- [x] `volatility.py` — Bollinger, ATR
- [x] `volume.py` — OBV, VWAP, MFI
- [x] `relative_strength.py` — RS Score vs benchmark
- [x] `dividend_filter.py` — yield vs risk-free
- [x] `pipeline.py` — feature orchestration

### Scoring
- [x] `swing_scorer.py` — 4 binary × 25pt
- [x] `position_scorer.py` — 4 binary × 25pt
- [x] `composite_scorer.py` — `0.4*swing + 0.6*position`
- [x] `screener.py` — filter volume/rs_rank, rank BUY/WATCH

### Scripts
- [x] `calc_indicators.py` — warmup 400d, idempotent, rs_rank pass cuối
- [x] `run_scoring.py` — composite scoring → `signal_daily`
- [x] `morning_report.py` — cron entry point

### Agents (LLM)
- [x] `base_agent.py` — Anthropic client wrapper
- [x] `explainer.py`, `news_tagger.py`, `report_writer.py`, `qa_agent.py` — file đã tồn tại (chưa verify chạy được)
- [x] Prompt templates × 4 trong `app/agents/prompt_templates/`

### Session 2026-05-08
- [x] Upgrade vnstock 3.5.1 → 4.0.2 (vnai 2.4.6 → 2.4.8) — fix `'data'` KeyError
- [x] Sync VN prices tới 2026-05-07 — 1,538/1,540 OK, +13,127 rows

---

## 🔜 Next — theo thứ tự ưu tiên

### Phase 2 hoàn tất pipeline runtime
- [ ] **NEXT**: Chạy `calc_indicators.py` full cho 1,538 VN ticker (hiện chỉ 2)
- [ ] Chạy `run_scoring.py` full → expect ~1,538 signals/ngày
- [ ] Verify `screener.py` trả ra top BUY/WATCH list hợp lý

### Daily sync scripts (đang rỗng — chỉ có comment)
- [ ] `scripts/sync_prices_vn.py` — wrapper gọi `PriceIngestion` từ DB tickers
- [ ] `scripts/sync_prices_global.py` — daily US/HK/SG/JP sync
- [ ] `app/ingestion/scheduler.py` — APScheduler jobs

### vnstock 4.x migration debt
- [ ] Fix `VnstockProvider.fetch_symbols()` — vẫn lỗi `'data'` trên 4.0.2
- [ ] Migrate `Vnstock().stock(...)` → `from vnstock.api.quote import Quote` (deprecation warning)
- [ ] Update `requirements.txt` lên `vnstock>=4.0`

### LLM agents — verify + integrate
- [ ] Test `explainer.py` với indicator dict thực
- [ ] Test `report_writer.py` → render Telegram Markdown
- [ ] Wire `news_tagger.py` (cần news source trước)
- [ ] Wire `qa_agent.py` vào Streamlit chat

### Notification
- [ ] `app/services/notification_service.py` — Telegram sender

### UI (Streamlit)
- [ ] `01_morning_feed.py` — top signals view
- [ ] `02_stock_detail.py` — chart + indicators + LLM explain
- [ ] `03_backtest.py` — vectorbt UI
- [ ] `04_portfolio.py` — danh mục cá nhân

### Backtesting
- [ ] `app/backtesting/engine.py` — vectorbt wrapper

### Phase 3 — Global markets
- [ ] Backfill US/HK/SG (vẫn chưa có data)
- [ ] Test `YfinanceProvider` end-to-end
- [ ] Test `MoomooProvider` (cần OpenD chạy)

---

## Open issues / debt

- 32 file modified + nhiều file mới (`PROJECT_CONTEXT.md`, `_morning_feed_loader.py`, ...) chưa commit kể từ commit `8a1405a`. Nên commit baseline trước khi đi tiếp.
- vnstock 4.x deprecation: `Vnstock().stock()` → `vnstock.api.quote.Quote`. Hiện vẫn chạy nhưng warn mỗi request.
- 6 ingestion errors trong `ingestion_log` từ session backfill cũ (mã delisted) — chưa cleanup.
- `signal_daily` đang có 2 row test data — overwrite khi chạy `run_scoring.py` full.
