# StockLens — Tasks

> Spec: **stocklens-mvp**. Steering: [AGENTS.md](AGENTS.md).
> Update mỗi khi hoàn thành 1 task hoặc có DB snapshot mới.

---

## Current state

- **Phase**: 2.0 ✅ (code refactor xong) → 2.1 (runtime full + fix unit issue trước)
- **Last session**: 2026-05-08
- **Đang làm**: Phase 2.0 schema + features + scoring refactor đã xong, smoke-test trên 6 VN tickers OK. Phát hiện 2 issue cần fix trước khi chạy full Phase 2.1:
  1. **VN price unit mismatch** — vnstock trả close ở đơn vị "thousand-VND" (FPT close=73 nghĩa là 73,000 VND). Nhưng `liquidity_threshold` đang seed = 2,000,000,000 (đơn vị VND đầy đủ) → mọi mã VN fail filter `liquidity_below_threshold`. Cần đổi seed VN từ `2_000_000_000` → `2_000_000` (interpret avg_value_20d theo "thousand-VND" units), HOẶC normalize price ở ingestion. **Decide trước khi seed lại**.
  2. **VNINDEX không có trong `price_daily`** — RS scores cho VN đang ở degraded mode (rs_score = stock_return, không trừ benchmark). Cần backfill VNINDEX (vnstock hỗ trợ symbol='VNINDEX').

### DB snapshot (2026-05-08, sau Phase 2.0 migration)

| Bảng | Rows | Note |
|---|---|---|
| `symbol` | 1,540 | VN HOSE + HNX + UPCOM (chưa có VNINDEX) |
| `price_daily` | **3,390,423** | 2009-01-16 → 2026-05-07 |
| `indicator_daily` | 11,706 | **Schema v2 (62 cột)** — 6 VN ticker test (FPT/AAA/AAH/AAM/AAS/A32) |
| `signal_daily` | 5 | **Schema v2 (`score_components` JSON)** — toàn AVOID do liquidity unit issue |
| `indicator_hurst` | — | Bảng v2 đã tạo, chưa compute (Phase 2.5) |
| `market_config` | 5 | **Đã re-seed v2** với `scoring_variant` + `liquidity_threshold`: VN=income/2B; US/HK/SG/JP=growth |
| `ingestion_log` | ~3,124 | Audit trail |

Coverage `price_daily` per ticker (last_date):
- 895 ticker tới 2026-05-07 (chuẩn)
- ~600 ticker trễ 1–10 phiên (UPCOM thanh khoản thấp)
- 2 ticker fail: `EGL`, `UTT` (likely delisted)

---

## ✅ Done

### Foundation
- [x] Project scaffold — 110+ files, 30 folders (`init_project.py`)
- [x] Core: `config.py` (pydantic), `constants.py`, `logging.py` (loguru), `exceptions.py`
- [x] Storage: `schema.py` (10 bảng — v1), `database.py`, repos (`symbol`, `price`, `indicator`, `signal`)

### Providers
- [x] `BaseProvider` abstract
- [x] `VnstockProvider` — VCI source, Community API key, rate-limit retry
- [x] `YfinanceProvider` — auto_adjust, end+1day fix
- [x] `MoomooProvider` — OpenD gateway client

### Ingestion
- [x] `PriceIngestion` — idempotent, resume-friendly, audit log
- [x] `scripts/init_db.py`
- [x] `scripts/backfill_history.py` — N năm, idempotent, rate-limit tiers

### Features (v1 — sẽ refactor trong Phase 2.0)
- [x] `trend.py` — EMA, ADX, Golden/Death Cross
- [x] `momentum.py` — RSI, MACD, Stochastic, CCI
- [x] `volatility.py` — Bollinger, ATR
- [x] `volume.py` — OBV, VWAP, MFI
- [x] `relative_strength.py` — RS Score vs benchmark
- [x] `dividend_filter.py` — yield vs risk-free
- [x] `pipeline.py` — feature orchestration

### Scoring (v1 — sẽ refactor trong Phase 2.0)
- [x] `swing_scorer.py` — 4 binary × 25pt
- [x] `position_scorer.py` — 4 binary × 25pt (uniform, chưa tách variant)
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
- [x] Plan v2 documentation — `AGENTS.md` updated với scoring variant, hard filters, Hurst metadata, adjusted close rule
- [x] **Phase 2.0 schema migration** — `app/storage/schema.py` v2 với 62 cột `indicator_daily`, `score_components` JSON cho `signal_daily`, `indicator_hurst` bảng mới, `market_config` ALTER + re-seed (`scoring_variant`, `liquidity_threshold`). `init_schema()` idempotent với detection v1→v2 (drop bảng cũ tự động). `scripts/init_db.py` fix dùng `init_schema(conn)` thay vì raw SCHEMA_SQL.
- [x] **Phase 2.0 features refactor** — `trend.py` (+sma_50/200, alignment flags), `momentum.py` (event vs state flags với shift), `volatility.py` (+bb_width, atr_pct, ann_volatility_20d), `volume.py` (+avg_volume/value 20/60d, vwap_20d rolling, volume_ratio_20d), `relative_strength.py` (+rs_score_3m, returns 1w-1y, ranks placeholder), `risk.py` mới (drawdown/52w/gap/abnormal flags), `pipeline.py` orchestrate v2.
- [x] **Phase 2.0 scoring refactor** — `swing_scorer.py` đọc event flag từ indicator_daily (RSI vùng 40-60), `position_scorer.py` branch `income`/`growth` variant, `risk_filter.py` mới với 6 hard filters, `composite_scorer.py` ghi JSON đầy đủ (filter_failures, hurst placeholder), `signal_repo.py` đổi `breakdown` → `score_components`, `market_config_repo.py` mới.
- [x] **Smoke-test 6 VN tickers** — pipeline chạy đủ +11,706 indicator rows, JSON `score_components` đầy đủ. Phát hiện 2 issue runtime: VN price unit + missing VNINDEX (xem Current state).

---

## 🔜 Next — theo thứ tự ưu tiên

### Phase 2.0 — Refactor schema + features cho plan v2 ✅ (BLOCKER giải toả)

> Code đã refactor hoàn toàn theo plan v2. Smoke-test trên 6 VN ticker xong.
> Hai issue runtime cần xử lý trước Phase 2.1 (xem Current state).

#### Schema migration ✅

- [x] `app/storage/schema.py`: **DROP + RECREATE** `indicator_daily` v2 với 59 cột indicator + 3 metadata = 62 cột tổng (Trend 9, Momentum 10, Volatility 10, Volume 8, Returns 5, RS 4, Risk 10, Dividend 3).
- [x] `app/storage/schema.py`: **DROP + RECREATE** `signal_daily` với cột `score_components JSON` (replace cột `breakdown` cũ).
- [x] `app/storage/schema.py`: `ALTER TABLE market_config ADD COLUMN scoring_variant + liquidity_threshold` (idempotent qua information_schema check).
- [x] `app/storage/schema.py`: re-seed `market_config` với 5 markets (VN=income/2B VND, US/HK/SG/JP=growth với threshold tương ứng) qua `_seed_market_config(conn)` upsert.
- [x] `app/storage/schema.py`: tạo `indicator_hurst` bảng mới (Phase 2.5 dùng).
- [x] `scripts/init_db.py`: fix gọi `init_schema(conn)` thay vì raw `SCHEMA_SQL` để chạy migration v1→v2 + re-seed.

#### Features refactor ✅

- [x] `app/features/trend.py`: thêm `sma_50, sma_200, ema20_above_ema50, ema50_above_ema200, trend_alignment_flag` (state flags).
- [x] `app/features/momentum.py`: tách event vs state flag (dùng `shift(1)` cho event):
  - `macd_hist_cross_positive` = `(hist_t > 0) AND (hist_t-1 <= 0)` ✓
  - `macd_bullish_cross` = MACD line cross above signal (EVENT) ✓
  - `stoch_oversold_cross` với rolling `min(stoch_k_last_3d) < 20` ✓
- [x] `app/features/volatility.py`: thêm `bb_pct_b, bb_width, atr_pct, volatility_20d, volatility_60d, ann_volatility_20d`.
- [x] `app/features/volume.py`: thêm `avg_volume/value 20/60d, vwap_20d (rolling thay vì ta.vwap session-based), volume_ratio_20d`.
- [x] `app/features/relative_strength.py`: thêm `rs_score_3m, return_1w/1m/3m/6m/1y`, ranks placeholder (fill ở `update_rs_ranks` pass cuối).
- [x] **NEW** `app/features/risk.py`: full 10 cột risk (rolling 252d, distance, drawdown, gap, abnormal flags, data quality).
- [x] `app/features/pipeline.py`: orchestrate v2 features + verify dùng `adj_close` xuyên suốt (volume metrics dùng raw close để giữ ý nghĩa "tiền tệ").

#### Scoring refactor ✅

- [x] `app/scoring/swing_scorer.py`: RSI vùng **40-60**, đọc event flag từ `indicator_daily` thay vì recompute (tránh bug "đọc state cho event").
- [x] `app/scoring/position_scorer.py`: branch `income` vs `growth`:
  - `'income'`: ema_alignment + adx_strong + rs_score_6m>0 + yield_vs_rfr>0
  - `'growth'`: ema_alignment + adx_strong + (rs_score_6m>0 AND rs_rank_6m≥70) + (ann_vol_60d<60% AND distance_52w_high>-25%)
- [x] **NEW** `app/scoring/risk_filter.py`: 6 hard filters trả về `FilterResult.failures` list để telemetry.
- [x] `app/scoring/composite_scorer.py`: composite=0/AVOID nếu filter fail; ghi JSON đủ (swing+position breakdown, weights, filter info, hurst placeholder).
- [x] `app/scoring/screener.py`: đọc `score_components` thay `breakdown`, gắn filter pass/fail count vào `ScreenResult.filters_applied`. Param `max_rs_rank` đổi thành `min_rs_rank_6m` (semantics flip vì rank 0-100 thay vì 1-N).

#### Repository ✅

- [x] `app/storage/repositories/indicator_repo.py`: INDICATOR_COLUMNS list 59 cột, `upsert_df` tự fill NA cho cột thiếu, `update_rs_ranks` (plural) tính 2 ranks bằng PERCENT_RANK.
- [x] `app/storage/repositories/signal_repo.py`: `score_components` JSON, `update_hurst()` method mới (read-modify-write JSON cho Phase 2.5).
- [x] **NEW** `app/storage/repositories/market_config_repo.py`: `MarketConfig` dataclass + repo để load `scoring_variant + liquidity_threshold` per market.

#### Verify ✅ (smoke test 6 VN tickers)

- [x] Test pipeline với FPT/AAA/AAH/AAM/AAS/A32 — 11,706 rows indicator_daily, không có NULL trên row mới nhất, score_components JSON đẹp.
- [ ] Test pipeline với 5 mã US (AAPL, NVDA, JPM, KO, một mã small cap) — verify variant='growth' branch (chưa có US data trong DB).

---

### Phase 2.1 — Runtime: chạy full pipeline

> **Blockers cần xử lý trước**:
> 1. Decide VN price unit convention (xem Current state issue 1) — fix seed `liquidity_threshold` cho VN.
> 2. Backfill VNINDEX vào `price_daily` để RS scores không degraded.

- [ ] **Fix VN unit issue**: chọn 1 trong 2 hướng — (a) đổi seed VN từ `2_000_000_000` → `2_000_000` ở `MARKET_CONFIG_SEED` trong `app/storage/schema.py` và document convention "thousand-VND" cho avg_value VN, hoặc (b) normalize price ở `VnstockProvider` (multiply ×1000) để mọi đơn vị thành VND đầy đủ. Recommend (a) vì localized.
- [ ] **Backfill VNINDEX** vào `price_daily` (vnstock hỗ trợ `Quote(symbol='VNINDEX')`). Add `VNINDEX` vào `symbol` table với `market='VN'`, `benchmark` để self-reference.
- [ ] Chạy `calc_indicators.py` full cho 1,538 VN ticker (sau khi schema v2 ready)
- [ ] Chạy `run_scoring.py` full → expect ~1,538 signals/ngày, breakdown JSON đầy đủ
- [ ] Verify `screener.py` trả ra top BUY/WATCH list hợp lý — filter pass/fail count phải có log
- [ ] Sanity check 10 BUY signals đầu tiên: variant đúng, hard filter logic đúng, score_components đầy đủ
- [ ] Update UI page `app/ui/pages/01_morning_feed.py` — đổi `max_rs_rank` keyword → `min_rs_rank_6m` (semantics đã flip).

---

### Phase 2.5 — Hurst Exponent (sau Phase 2.1 chạy ổn)

#### Schema + dependency

- [ ] `app/storage/schema.py`: **CREATE TABLE `indicator_hurst`**:
```sql
  CREATE TABLE indicator_hurst (
      ticker          VARCHAR NOT NULL,
      market          VARCHAR NOT NULL,
      calc_date       DATE NOT NULL,
      lookback_days   INTEGER NOT NULL DEFAULT 252,
      hurst_value     DOUBLE NOT NULL,
      regime          VARCHAR NOT NULL,        -- 'mean_revert' / 'random' / 'trending'
      confidence      VARCHAR NOT NULL,        -- 'high' / 'medium' / 'low'
      computed_at     TIMESTAMP DEFAULT now(),
      UNIQUE(ticker, calc_date, lookback_days)
  );
```
- [ ] `scripts/init_db.py`: verify bảng `indicator_hurst` được tạo khi init
- [ ] `requirements.txt`: thêm `hurst>=0.0.5`
- [ ] `app/core/config.py`: thêm settings `HURST_LOOKBACK_DAYS=252`, `HURST_MIN_DATA_POINTS=252`

#### Code

- [ ] **NEW** `app/features/hurst.py`: wrapper quanh `hurst.compute_Hc`
  - `compute_hurst(adj_close_series, lookback=252) -> HurstResult`
  - Map H value → regime ('mean_revert' / 'random' / 'trending')
  - Map data length → confidence ('high' / 'medium' / 'low')
  - Drop ngày `data_quality_flag=True` trước khi compute
  - Skip nếu < `HURST_MIN_DATA_POINTS`
- [ ] **NEW** `app/storage/repositories/hurst_repo.py`:
  - `get_latest(ticker, lookback=252) -> HurstResult | None`
  - `get_for_date(ticker, calc_date, lookback=252) -> HurstResult | None`
  - `exists_today(ticker, lookback=252) -> bool`
  - `upsert(ticker, calc_date, hurst_value, regime, confidence, lookback_days) -> None`
  - `get_universe_by_regime(market, regime, calc_date) -> list[str]`
  - `cleanup_old(keep_days=90) -> int`
- [ ] `scripts/run_scoring.py`: extend pipeline — sau khi ghi `signal_daily`, lọc tickers có recommendation IN ('BUY', 'WATCH'), loop compute Hurst, upsert vào `indicator_hurst`, update `signal_daily.score_components.hurst`
- [ ] `app/scoring/screener.py`: gắn `hurst_confidence` vào `ScreenResult` (đọc từ `indicator_hurst`)
- [ ] `app/agents/explainer.py`: nhận `hurst_confidence` để adjust tone (xem decision table trong AGENTS.md)
- [ ] `app/agents/prompt_templates/explain_signal.md`: update prompt để tận dụng hurst confidence

#### Test

- [ ] **NEW** `tests/features/test_hurst.py`:
  - Synthetic trending series → expect H > 0.6
  - Synthetic random walk → expect H ≈ 0.5
  - Synthetic mean-reverting series → expect H < 0.4
  - Test min data requirement: series < 252 points → confidence='low' hoặc skip
- [ ] **NEW** `tests/repositories/test_hurst_repo.py`: upsert + cache logic

---

### Daily sync scripts (đang rỗng — chỉ có comment)

- [ ] `scripts/sync_prices_vn.py` — wrapper gọi `PriceIngestion` từ DB tickers
- [ ] `scripts/sync_prices_global.py` — daily US/HK/SG/JP sync
- [ ] `app/ingestion/scheduler.py` — APScheduler jobs

---

### vnstock 4.x migration debt

- [ ] Fix `VnstockProvider.fetch_symbols()` — vẫn lỗi `'data'` trên 4.0.2
- [ ] Migrate `Vnstock().stock(...)` → `from vnstock.api.quote import Quote` (deprecation warning)
- [ ] Update `requirements.txt` lên `vnstock>=4.0`

---

### LLM agents — verify + integrate

- [ ] Test `explainer.py` với indicator dict + `score_components` + `hurst_confidence` thực
- [ ] Test `report_writer.py` → render Telegram Markdown
- [ ] Wire `news_tagger.py` (cần news source trước)
- [ ] Wire `qa_agent.py` vào Streamlit chat

---

### Notification

- [ ] `app/services/notification_service.py` — Telegram sender

---

### UI (Streamlit)

- [ ] `01_morning_feed.py` — top signals view, hiển thị filter pass/fail count
- [ ] `02_stock_detail.py` — chart + indicators + LLM explain + **Hurst on-demand button** (compute nếu chưa có cache)
- [ ] `03_backtest.py` — vectorbt UI
- [ ] `04_portfolio.py` — danh mục cá nhân

---

### Backtesting

- [ ] `app/backtesting/engine.py` — vectorbt wrapper
- [ ] Future: dùng `hurst_repo.get_universe_by_regime()` để pre-filter universe theo regime trước khi backtest

---

### Phase 3 — Global markets

- [ ] Backfill US/HK/SG (vẫn chưa có data)
- [ ] Test `YfinanceProvider` end-to-end
- [ ] Test `MoomooProvider` (cần OpenD chạy)

---

## Open issues / debt

- 32 file modified + nhiều file mới (`PROJECT_CONTEXT.md`, `_morning_feed_loader.py`, ...) chưa commit kể từ commit `8a1405a`. **Nên commit baseline trước khi bắt đầu Phase 2.0 refactor.**
- vnstock 4.x deprecation: `Vnstock().stock()` → `vnstock.api.quote.Quote`. Hiện vẫn chạy nhưng warn mỗi request.
- 6 ingestion errors trong `ingestion_log` từ session backfill cũ (mã delisted) — chưa cleanup.
- `indicator_daily` (4,420 rows test) + `signal_daily` (2 rows test) — sẽ drop khi Phase 2.0 refactor.
- `market_config` cần re-seed thêm `scoring_variant` + `liquidity_threshold` (làm trong Phase 2.0).