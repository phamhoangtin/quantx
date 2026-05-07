# StockLens — Agent Steering

> Personal stock analysis app. Generates daily buy signals across Vietnamese (HOSE/HNX)
> and global markets (US, HK, SG, JP) using rule-based technical scoring + LLM-generated
> Vietnamese explanations. Single user (Singapore-based, moomoo broker).

This file is the cross-agent source of truth (Claude Code, Codex CLI, Gemini CLI, Cursor, etc.).
For current task state see [TASKS.md](TASKS.md). For deep design notes see [docs/architecture.md](docs/architecture.md).

---

## Product goal

Mỗi sáng 07:00 SGT, hệ thống tự động:
1. Pull giá đóng cửa hôm trước (VN + Global).
2. Tính technical indicators (trend, momentum, volatility, volume).
3. Score: swing + position → composite.
4. Gửi Telegram top N tín hiệu kèm giải thích tiếng Việt.
5. Cập nhật Streamlit dashboard.

LLM **chỉ ở presentation layer**. Signal engine luôn rule-based, deterministic.

## Repo scope

- **Bỏ qua khi scan**: `learning_indicator/` — sandbox để học chỉ báo, KHÔNG phải production code. `data/`, `logs/`, `__pycache__/`, `.venv_quantx/` cũng bỏ qua.
- **Production code** chỉ ở `app/`, `scripts/`, `tests/`, `docs/`.

---

## Tech stack

| Layer | Choice | Note |
|---|---|---|
| Database | DuckDB (embedded) | KHÔNG dùng PostgreSQL cho MVP — zero-config |
| Data VN | `vnstock` (source=`VCI`) | v4.x, dùng API key Community (60 req/phút) |
| Data Global | `moomoo-api` + `yfinance` | moomoo cần OpenD gateway local |
| Indicators | `pandas-ta` | KHÔNG dùng TA-Lib (compile C phức tạp) |
| Backtesting | `vectorbt` | KHÔNG dùng backtrader/zipline |
| Scheduler | APScheduler | |
| LLM | Anthropic Claude API | Default `claude-sonnet-4-20250514` |
| Notification | `python-telegram-bot` | |
| UI | Streamlit (MVP) | Streamlit pages dưới `app/ui/pages/` |
| Config | `pydantic-settings` | `.env` → `app/core/config.py` |
| Retry | `tenacity` | Bắt buộc cho mọi provider call |
| Logging | `loguru` | KHÔNG dùng `print()` |
| Python | 3.12 | venv tại `.venv_quantx/` |

---

## Database schema (10 bảng) — `app/storage/schema.py`

```
symbol              ticker, market, sector, benchmark, active
price_daily         OHLCV + adj_close                 [UNIQUE ticker+trade_date]
dividend            ex_date, pay_date, amount
indicator_daily     29 cột: trend/momentum/volatility/volume/derived
signal_daily        swing_score, position_score, composite_score, recommendation, llm_explanation
market_event        Memory Tracker — events pin lên price chart
portfolio_position  danh mục user
backtest_run        kết quả backtest
market_config       risk_free_rate theo market (đã seed)
ingestion_log       audit trail mỗi lần ETL
```

`market_config` đã seed 5 thị trường (VN/US/HK/SG/JP) với benchmark + risk-free rate.

Init DB:
```bash
python scripts/init_db.py
```

---

## Scoring logic

```python
composite_score = 0.40 * swing_score + 0.60 * position_score

# Recommendation thresholds
composite >= 70  →  BUY
composite >= 50  →  WATCH
composite <  50  →  AVOID
```

### Swing score — short-term 1–4 tuần (4 binary × 25pt)
- RSI 14 vùng 40–55 trong uptrend (pullback entry).
- MACD histogram đảo chiều dương.
- Stochastic %K cross above %D từ vùng oversold.
- Close above EMA20.

### Position score — long-term 1–3 tháng (4 binary × 25pt)
- EMA20 > EMA50 > EMA200 (alignment).
- ADX > 25 (trend mạnh).
- `rs_score_6m > 0` (outperform benchmark).
- `yield_vs_rfr > 0` (dividend yield > risk-free rate).

---

## LLM agents (presentation only)

| Agent | Input | Output |
|---|---|---|
| `explainer.py` | indicator dict | tiếng Việt 3–5 câu |
| `news_tagger.py` | headline string | `{event_type, sentiment, summary_vi}` JSON |
| `report_writer.py` | top N signals | Telegram Markdown |
| `qa_agent.py` | câu hỏi tự nhiên | SQL → execute → trả lời |

Prompt templates: [app/agents/prompt_templates/](app/agents/prompt_templates/).

---

## Cron schedule (SGT)

| Giờ | Script |
|---|---|
| 07:00 | `scripts/morning_report.py` |
| 08:00 | `scripts/sync_prices_global.py` |
| 08:30 | `scripts/calc_indicators.py` |
| 08:45 | `scripts/run_scoring.py` |
| 14:00 | `scripts/sync_prices_vn.py` |

---

## Environment variables — `.env`

```
DUCKDB_PATH=data/duckdb/stocklens.duckdb
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-sonnet-4-20250514
VNSTOCK_API_KEY=...                  # Community tier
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

Schema: [app/core/config.py](app/core/config.py) (pydantic Settings).

---

## Code conventions

- `from __future__ import annotations` ở đầu mỗi file.
- Type hints khắp nơi.
- **Repository pattern** — UI/services KHÔNG query DuckDB trực tiếp; đi qua `app/storage/repositories/*`.
- `async`/`await` cho HTTP, sync cho DuckDB.
- `loguru.logger` thay cho `print()`.
- `tenacity` retry cho mọi provider call.
- **Mọi script phải idempotent** — chạy lại an toàn, tự resume từ last_date.
- Vietnamese cho user-facing text (logs, UI, Telegram); English cho code identifiers.

---

## Decisions đã chốt — KHÔNG đổi

| Decision | Lý do |
|---|---|
| DuckDB không PostgreSQL | Zero-config MVP |
| Lưu `indicator_daily` (không tính on-the-fly) | 700+ mã × daily quá chậm |
| `pandas-ta` không TA-Lib | Không cần compile C |
| `vectorbt` không backtrader | Nhanh hơn 50–100× |
| LLM chỉ ở presentation layer | Signal phải deterministic |
| RS Score 6 tháng vs benchmark | Stock +10% khi index +15% = yếu thật |
| Dividend yield vs risk-free rate | Filter cổ phiếu rẻ có nền tảng |
| Tách 2 score swing + position | Khác timeframe, khác signal |

---

## Out of scope (KHÔNG build)

- ML price prediction.
- Real-time intraday data.
- Auto order execution.
- Multi-user auth (v1).
- Redis (chưa cần).
- Zipline (deprecated).
- TA-Lib.

---

## Commands

```bash
# Setup
cp .env.example .env
.venv_quantx/bin/pip install -r requirements.txt
python scripts/init_db.py

# Backfill (one-off)
python scripts/backfill_history.py --market VN --years 10
python scripts/backfill_history.py --market US --years 10

# Daily pipeline
python scripts/sync_prices_vn.py
python scripts/sync_prices_global.py
python scripts/calc_indicators.py
python scripts/run_scoring.py
python scripts/morning_report.py

# Dev
streamlit run app/ui/streamlit_app.py
uvicorn app.main:app --reload
pytest tests/ -v
```

---

## Known quirks (gotchas)

### vnstock
- v4.x: `Vnstock().stock(symbol=..., source='VCI')` đã deprecated nhưng vẫn chạy. Migration target: `from vnstock.api.quote import Quote`.
- Rate limits: Guest = 20 req/phút (3.5s delay), Community = 60 req/phút (1.0s delay). Set `VNSTOCK_API_KEY` trong `.env` → tự switch Community.
- Community API key đăng ký 1 lần qua `vnstock.core.utils.auth.register_user(api_key=...)` — gọi tự động trong `VnstockProvider.__init__`.
- `listing.all_symbols()` cần `symbol=` dummy (vd `"ACB"`) — không thể init listing standalone.
- Hiện `VnstockProvider.fetch_symbols()` lỗi `'data'` KeyError trên 4.0.2 — workaround: load tickers từ `symbol` table thay vì refetch.
- VN market timezone: close 15:00 ICT = 14:00 SGT = 07:00 UTC. Sync VN nên chạy sau 14:00 SGT.

### yfinance
- `end` param exclusive → phải pass `end + timedelta(days=1)` để bao gồm ngày cuối.
- `auto_adjust=True` → `close` đã adjusted, set `adj_close = close`.

### DuckDB
- Sequences (`nextval(...)`) không bền — dùng `(SELECT COALESCE(MAX(id), 0) FROM table) + ROW_NUMBER() OVER ()` cho ID generation.
- DataFrame upsert: `conn.execute("INSERT INTO t SELECT * FROM df")` — DuckDB tự nhận biến `df` từ Python scope.
- Đọc về DataFrame: `conn.execute("SELECT ...").df()`.

### Repo / config
- File env là `.env` ở root (KHÔNG phải `.venv_quantx` — `.venv_quantx/` là Python virtualenv directory).
- Một số tài liệu/script cũ vẫn còn tham chiếu `.venv_quantx` như env file → bỏ qua, dùng `.env`.

---

## References

- vnstock docs: https://vnstocks.com/docs
- moomoo API: https://openapi.moomoo.com/moomoo-api-doc/en/
- pandas-ta: https://github.com/twopirllc/pandas-ta
- vectorbt: https://vectorbt.dev
- DuckDB Python: https://duckdb.org/docs/api/python/overview
- Project map: [docs/project_map.md](docs/project_map.md)
- Architecture: [docs/architecture.md](docs/architecture.md)
- Roadmap: [docs/roadmap.md](docs/roadmap.md)
