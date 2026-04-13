# StockLens — Progress Log

## Session 1 — April 2026

### Đã làm trong session này

#### Thiết kế & planning
- Xác định mục tiêu: daily signal app cho VN + Global markets
- Chốt strategy: 2 layer (swing 1-4 tuần + position 1-3 tháng)
- Chốt composite score: 0.4*swing + 0.6*position
- Thêm RS Score vs benchmark (outperform filter)
- Thêm Dividend yield vs risk-free rate filter
- Thiết kế Memory Tracker (events pinned lên price chart)
- Quyết định dùng LLM chỉ ở presentation layer, không signal generation
- Review và merge ideas từ 2 nguồn tham khảo bên ngoài
- Thiết kế system architecture 6 lớp
- Thiết kế database schema 10 bảng
- Chọn tech stack đầy đủ

#### Files đã tạo
- `init_project.py` — scaffold 110+ files
- `requirements.txt` — đầy đủ deps
- `docs/architecture.md` — 326 dòng, full design
- `CLAUDE.md` — context cho Claude Code
- `app/core/config.py`
- `app/core/constants.py`
- `app/core/logging.py`
- `app/core/exceptions.py`
- `app/storage/schema.py` — 10 bảng SQL đầy đủ, tested
- `app/storage/database.py`
- `app/storage/repositories/symbol_repo.py`
- `app/storage/repositories/price_repo.py`
- `app/storage/repositories/signal_repo.py`
- `app/providers/base.py`
- `app/providers/vn/vnstock_provider.py`
- `app/providers/global_markets/yfinance_provider.py`
- `app/providers/global_markets/moomoo_provider.py`
- `app/features/trend.py`
- `app/features/momentum.py`
- `app/features/volatility.py`
- `app/features/volume.py`
- `app/features/relative_strength.py`
- `app/features/dividend_filter.py`
- `app/features/pipeline.py`
- `app/scoring/composite_scorer.py`
- `app/agents/base_agent.py`
- `app/agents/prompt_templates/explain_signal.md`
- `app/agents/prompt_templates/tag_news.md`
- `app/agents/prompt_templates/morning_report.md`
- `app/agents/prompt_templates/qa_system.md`
- `scripts/init_db.py`
- `scripts/morning_report.py`
- `.env.example`
- `pyproject.toml`

#### Đã test
- `python scripts/init_db.py` — 10 tables created OK
- `market_config` seed data: VN 4.8%, US 4.3%, HK 4.2%, SG 3.7%, JP 0.1%
- UNIQUE constraint trên `price_daily(ticker, trade_date)` — OK
- INSERT + SELECT smoke test — OK
- DB file size: 1.3MB (empty schema)

---

## Bước tiếp theo — Session 2

### Ưu tiên 1: ETL Pipeline VN (Phase 1 hoàn chỉnh)

**File cần tạo:**

1. `app/ingestion/price_ingestion.py`
   - Dùng `VnstockProvider.get_ohlcv()`
   - Dùng `PriceRepository.upsert_df_simple()`
   - Ghi `ingestion_log` sau mỗi ticker
   - Handle lỗi gracefully, không crash toàn bộ

2. `scripts/backfill_history.py`
   - Args: `--market VN` hoặc `US`, `--years 10`
   - Loop qua tất cả active symbols
   - Progress bar (tqdm)
   - Skip nếu data đã đủ

3. `scripts/sync_prices_vn.py`
   - Pull D-1 close price cho VN
   - Chạy hàng ngày 14:00 SGT sau khi VN market đóng

**Prompt gợi ý cho Claude Code:**
```
Implement app/ingestion/price_ingestion.py và scripts/backfill_history.py.
Đọc CLAUDE.md để hiểu context.
Dùng VnstockProvider (đã có) và PriceRepository (đã có).
Thêm tqdm progress bar. Ghi ingestion_log sau mỗi ticker.
Handle rate limiting: sleep 0.5s giữa các requests.
```

### Ưu tiên 2: Indicator calculation

4. `app/storage/repositories/indicator_repo.py`
   - upsert_from_df(), get_latest(), get_df()

5. `scripts/calc_indicators.py`
   - Loop qua tất cả active symbols
   - Gọi `features/pipeline.py`
   - Chạy hàng ngày 08:30 SGT

### Ưu tiên 3: Scoring + Telegram

6. `app/scoring/swing_scorer.py`
7. `app/scoring/position_scorer.py`
8. `app/scoring/screener.py`
9. `scripts/run_scoring.py`
10. `app/services/notification_service.py`
11. `app/agents/report_writer.py`

---

## Ghi chú kỹ thuật quan trọng

### vnstock rate limiting
- Sleep 0.3–0.5s giữa các ticker requests
- Nếu fail, retry 3 lần với exponential backoff (tenacity đã config sẵn)
- Fallback sang CafeF nếu VCI fail

### VN market timezone
- VN close: 15:00 ICT = 14:00 SGT = 07:00 UTC
- Sync script chạy 14:00 SGT (sau close 0 phút buffer)
- Data D-1 available từ sáng hôm sau

### DuckDB với pandas
```python
# Cách đúng để insert DataFrame
with db_session() as conn:
    conn.execute("INSERT INTO price_daily SELECT * FROM df_variable")

# Cách đúng để đọc thành DataFrame
df = conn.execute("SELECT * FROM price_daily WHERE ticker = ?", ["VCB"]).df()
```

### ID generation (DuckDB không có auto-increment sequence mặc định)
```python
# Dùng pattern này cho tất cả repos
def _next_id(self) -> int:
    return self._conn.execute(
        "SELECT COALESCE(MAX(id), 0) + 1 FROM price_daily"
    ).fetchone()[0]
```