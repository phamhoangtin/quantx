# QuantX — Agent Steering

> Personal stock analysis app. Generates daily buy signals across Vietnamese (HOSE/HNX)
> and global markets (US, HK, SG, JP) using rule-based technical scoring + LLM-generated
> Vietnamese explanations. Single user (Singapore-based, moomoo broker).

This file is the cross-agent source of truth (Claude Code, Codex CLI, Gemini CLI, Cursor, etc.).
For current task state see [TASKS.md](TASKS.md). For deep design notes see [docs/architecture.md](docs/architecture.md).

---

## Product goal

Mỗi sáng 07:00 SGT, hệ thống tự động:
1. Pull giá đóng cửa hôm trước (VN + Global).
2. Tính technical indicators (trend, momentum, volatility, volume, risk, returns).
3. Score: swing + position → composite (sau khi qua hard filters).
4. Tính Hurst on-demand cho BUY/WATCH list.
5. Gửi Telegram top N tín hiệu kèm giải thích tiếng Việt.
6. Cập nhật dashboard Next.js (đọc qua FastAPI `/api`).

LLM **chỉ ở presentation layer**. Signal engine luôn rule-based, deterministic.

## Repo scope

- **Bỏ qua khi scan**: `learning_indicator/` — sandbox để học chỉ báo, KHÔNG phải production code. `data/`, `logs/`, `__pycache__/`, `.venv_quantx/`, `frontend/node_modules/`, `frontend/.next/` cũng bỏ qua.
- **Production code** chỉ ở `app/`, `scripts/`, `tests/`, `docs/` (backend) và `frontend/src/` (UI).
- **`tools/`** — script tiện ích dùng chung cho mọi agent (không phải production, không nằm trong pipeline). Xem [tools/README.md](tools/README.md). Commit thì dùng `tools/commit.sh` (có guard: conventional-commit, chống đổi tên mù, frontend tsc+eslint, pytest).

---

## Naming — quy ước tên dự án (ĐỌC TRƯỚC KHI ĐỔI TÊN BẤT CỨ THỨ GÌ)

Tên dự án là **QuantX**. Đúng hai dạng, không có dạng thứ ba:

| Dạng | Dùng ở đâu | Ví dụ |
|---|---|---|
| `QuantX` | Tên hiển thị: tiêu đề, prose, UI label, `FastAPI(title=...)`, tên class | `QuantXError`, `title="QuantX API"`, sidebar `QuantX` |
| `quantx` | Mọi identifier: thư mục, file, CSS var, tên log, venv, package name | `.venv_quantx/`, `data/duckdb/quantx.duckdb`, `--quantx-accent`, `frontend/src/components/quantx/`, `logs/quantx_{time}.log` |

**KHÔNG BAO GIỜ chạy find/replace mù trên tên dự án.** Ngày 2026-08-04 đã xảy ra đúng tai nạn đó:
một lần replace gom tất cả (`quantx`, `QuantX`, `stocklens`) thành `StockLens` ở 87 chỗ, làm
`run.sh` trỏ vào `.venv_StockLens` không tồn tại, `.claude/settings.json` hết khớp allowlist, và
`tsc`/`next build` chết 20 lỗi `TS1261`. Lý do: **một số token là ĐƯỜNG DẪN THẬT**, đổi case là hỏng.

Nếu buộc phải đổi tên, thứ tự an toàn:
1. Sửa các token là **đường dẫn/identifier trước** (venv, file DB, thư mục component, CSS var, tên log) — cụ thể trước, tổng quát sau.
2. `git mv` thư mục; nếu chỉ đổi case thì phải đi **2 bước** (`a` → `tmp` → `A`) vì macOS case-insensitive.
3. Đổi phần **hiển thị** sau cùng.
4. Loại trừ khi replace: `data/ logs/ .venv_quantx/ node_modules/ .next/ .git/ __pycache__/ *.duckdb *.wal .env* package-lock.json`
5. Verify: `pytest -q` · `npx tsc --noEmit` · `npm run build` · `uvicorn app.main:app` khởi động · `SELECT count(*) FROM price_daily` khớp số cũ.

> Dự án từng mang tên **StockLens** (đổi về QuantX ngày 2026-08-04). Tên cũ được giữ lại **cố ý ở
> đúng hai nơi**: mục Naming này, và [docs/handoff_2026-08-04.md](docs/handoff_2026-08-04.md) (biên
> bản sự cố). Trạng thái đúng:
>
> ```bash
> grep -ril stocklens --exclude-dir={.git,node_modules,.next,__pycache__,.venv_quantx,data,logs} .
> # → chỉ được ra 2 file: AGENTS.md và docs/handoff_2026-08-04.md
> ```
>
> Ra file thứ ba = có chỗ chưa đổi. Ra 0 file = ai đó vừa replace mù lần nữa và xoá mất cả mốc này.

`frontend/tsconfig.json` bật `forceConsistentCasingInFileNames: true` để lỗi lệch case bị `tsc`
chặn ngay thay vì im lặng chờ tới lúc build trên Linux/CI.

---

## Tech stack

| Layer | Choice | Note |
|---|---|---|
| Database | DuckDB (embedded) | KHÔNG dùng PostgreSQL cho MVP — zero-config |
| Data VN | `vnstock` (source=`VCI`) | v4.x, dùng API key Community (60 req/phút) |
| Data Global | `moomoo-api` + `yfinance` | moomoo cần OpenD gateway local |
| Indicators | `pandas-ta` | KHÔNG dùng TA-Lib (compile C phức tạp) |
| Hurst exponent | `hurst` (PyPI) | On-demand only, không bulk compute |
| Backtesting | `vectorbt` | KHÔNG dùng backtrader/zipline |
| Scheduler | APScheduler | |
| LLM | Anthropic Claude API | Default `claude-sonnet-4-20250514` |
| Notification | `python-telegram-bot` | |
| Serving layer | FastAPI | REST base path `/api` — `app/main.py`, routes `app/api/routes/` |
| UI | Next.js (App Router) + Tailwind + shadcn/ui | `frontend/` — **Streamlit đã gỡ bỏ 2026-08-03** |
| Config | `pydantic-settings` | `.env` → `app/core/config.py` |
| Retry | `tenacity` | Bắt buộc cho mọi provider call |
| Logging | `loguru` | KHÔNG dùng `print()` |
| Python | 3.12 | venv tại `.venv_quantx/` |

---

## Database schema (14 bảng) — `app/storage/schema.py`

```text
symbol                        ticker, market, sector, benchmark, active
price_daily                   OHLCV + adj_close                        [UNIQUE ticker+trade_date]
dividend                      ex_date, pay_date, amount
indicator_daily               ~50 cột: trend/momentum/volatility/volume/returns/RS/risk/quality
signal_daily                  swing/position/composite/recommendation/llm_explanation/score_components(JSON)
indicator_hurst               On-demand Hurst — ticker, calc_date, lookback_days, hurst_value, regime, confidence
market_event                  Memory Tracker — events pin lên price chart
watchlist                     mã DO USER chọn theo dõi — ticker (UNIQUE), target_price (VND thật), note
portfolio_position            danh mục user — +bucket (core|sleeve) cho core-satellite split
sleeve_capital_ledger         vốn NGOẠI SINH cấp cho sleeve (alloc/external_deposit) — realized P&L tính on-the-fly
position_reclassification_log audit đổi bucket (reason bắt buộc — chống né stop)
backtest_run                  kết quả backtest
market_config                 benchmark, risk_free_rate, scoring_variant, liquidity_threshold (đã seed 5 markets)
ingestion_log                 audit trail mỗi lần ETL
```

`market_config` đã seed 5 thị trường (VN/US/HK/SG/JP) với benchmark + risk-free rate.
**Cần re-seed** sau khi thêm `scoring_variant` (VN='income', còn lại='growth') và `liquidity_threshold`.

Init DB:

```bash
python scripts/init_db.py
```

---

## Adjusted close rule (BẮT BUỘC)

| Mục đích | Cột dùng |
|---|---|
| Indicators (RSI, MACD, EMA, SMA, BB, ATR, Hurst) | `adj_close` |
| Returns, RS, volatility, drawdown | `adj_close` |
| Backtest entry/exit | `adj_close` |
| Hiển thị OHLC chart | `open`, `high`, `low`, `close` (raw) |
| Volume indicators (OBV, MFI, VWAP) | `volume` raw |

**Lý do**: VN stock chia cổ tức tiền/cổ phiếu liên tục. Không adjust → ngày ex-dividend giá rớt giả tạo → MACD bearish giả, RSI < 30 giả, false signal hàng loạt.

---

## Hard filters (áp dụng TRƯỚC khi scoring)

Loại bỏ ticker khỏi BUY/WATCH list nếu **bất kỳ**:

1. `avg_value_20d < market_config.liquidity_threshold`
2. `data_quality_flag = TRUE`
3. `distance_52w_high < -40%` AND `close < ema_200`
4. `current_drawdown < -50%`
5. `volatility_60d > 80%` (annualized)
6. `abnormal_return_flag = TRUE` AND `abnormal_volume_flag = TRUE` (today only)

Liquidity threshold mặc định:
- VN: 2 tỷ VND/ngày
- US: 5M USD
- HK: 10M HKD
- SG: 1M SGD
- JP: 100M JPY

**Nguyên tắc**: hard constraint → filter; soft trade-off → score. KHÔNG dùng risk penalty layer (double-counting).

---

## Scoring logic

```python
composite_score = 0.40 * swing_score + 0.60 * position_score
```

Recommendation thresholds (sau khi qua hard filters):

```text
composite >= 70  →  BUY
composite >= 50  →  WATCH
composite <  50  →  AVOID
```

### Swing score — short-term 1–4 tuần (4 binary × 25pt)

| Component | Định nghĩa chính xác |
|---|---|
| RSI pullback | `rsi_14 ∈ [40, 60]` |
| MACD hist cross positive (EVENT) | `macd_hist_t > 0 AND macd_hist_t-1 <= 0` |
| Stoch oversold cross | `stoch_k_t > stoch_d_t AND stoch_k_t-1 <= stoch_d_t-1 AND min(stoch_k_last_3d) < 20` |
| Close > EMA20 | `close > ema_20` |

### Position score — long-term 1–3 tháng (4 binary × 25pt, branch theo market)

**VN market (`scoring_variant = 'income'`):**

| Component | Định nghĩa |
|---|---|
| EMA alignment | `ema_20 > ema_50 > ema_200` |
| ADX strong | `adx_14 > 25` |
| RS positive | `rs_score_6m > 0` |
| Income | `yield_vs_rfr > 0` |

**US/HK/SG/JP (`scoring_variant = 'growth'`):**

| Component | Định nghĩa |
|---|---|
| EMA alignment | `ema_20 > ema_50 > ema_200` |
| ADX strong | `adx_14 > 25` |
| RS strong | `rs_score_6m > 0 AND rs_rank_6m >= 70` |
| Risk acceptable | `volatility_60d < 60% AND distance_52w_high > -25%` |

Logic chọn variant: đọc `market_config.scoring_variant`.

### Score components persistence

`signal_daily.score_components` (JSON) lưu breakdown từng component:

```json
{
  "swing": {"rsi_pullback": 25, "macd_cross": 0, "stoch_cross": 25, "close_above_ema20": 25, "total": 75},
  "position": {"ema_alignment": 25, "adx_strong": 25, "rs_positive": 25, "income_or_risk": 0, "total": 75, "variant": "income"},
  "filters_passed": true,
  "filter_failures": [],
  "hurst": {"value": 0.67, "regime": "trending", "confidence": "high", "lookback_days": 252, "calc_date": "2026-04-15"}
}
```

LLM explainer dùng JSON này để giải thích "tại sao mã này được chọn" và adjust tone theo `hurst.confidence`.

---

## Hurst Exponent (on-demand, KHÔNG phải scoring component)

| Khía cạnh | Quyết định |
|---|---|
| Bulk compute toàn universe | ❌ Không |
| Compute cho BUY/WATCH list (mỗi sáng) | ✅ Trong `run_scoring.py` |
| Compute on-demand từ dashboard | ✅ Khi user mở stock detail |
| Lưu vào `indicator_daily` | ❌ Không (bảng riêng `indicator_hurst`) |
| Là scoring component (cộng/trừ điểm) | ❌ Không |
| Là confidence flag/metadata cho LLM | ✅ Có |
| Method | R/S simplified (`hurst.compute_Hc(kind='price')`) |
| Lookback mặc định | 252 trading days |
| Min data requirement | 252 points (mã mới skip hoặc confidence='low') |
| Cache TTL | 1 ngày (recompute khi sang ngày mới) |

### Cách đọc

| H | Regime | Confidence | LLM tone |
|---|---|---|---|
| > 0.65 | trending mạnh | high | "Tín hiệu BUY mạnh, mã có tính trend rõ" |
| 0.55 - 0.65 | trending nhẹ | high | "Tín hiệu BUY hợp lệ" |
| 0.45 - 0.55 | random | medium | "Tín hiệu cần thận trọng, mã đi theo random walk" |
| 0.35 - 0.45 | mean-revert nhẹ | medium | "Tín hiệu BUY có rủi ro mean-revert" |
| < 0.35 | mean-revert mạnh | low | "BUY signal có thể là noise, ưu tiên take profit nhanh" |

---

## LLM agents (presentation only)

| Agent | Input | Output |
|---|---|---|
| `explainer.py` | indicator dict + score_components + hurst_confidence | tiếng Việt 3–5 câu, tone adjust theo confidence |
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
| 08:45 | `scripts/run_scoring.py` (bao gồm Hurst on-demand cho BUY/WATCH) |
| 14:00 | `scripts/sync_prices_vn.py` |

---

## Environment variables — `.env`

```env
DUCKDB_PATH=data/duckdb/quantx.duckdb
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
HURST_LOOKBACK_DAYS=252
HURST_MIN_DATA_POINTS=252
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
- **Indicator pipeline phải dùng `adj_close`** — không nhầm với `close` raw.
- Warmup 400 trading days trước khi tính indicator dài nhất (EMA200, SMA200, rs_score_6m, Hurst).

---

## Decisions đã chốt — KHÔNG đổi

| Decision | Lý do |
|---|---|
| DuckDB không PostgreSQL | Zero-config MVP |
| Lưu `indicator_daily` (không tính on-the-fly) | 1,500+ mã × daily quá chậm |
| `pandas-ta` không TA-Lib | Không cần compile C |
| `vectorbt` không backtrader | Nhanh hơn 50–100× |
| LLM chỉ ở presentation layer | Signal phải deterministic |
| RS Score 6 tháng vs benchmark | Stock +10% khi index +15% = yếu thật |
| Tách 2 score swing + position | Khác timeframe, khác signal |
| **Adjusted close cho mọi indicator** | Tránh false signal ngày ex-dividend (đặc biệt VN) |
| **MACD: tách event flag vs state flag** | `cross_positive` (event) là tín hiệu mới; `> 0` (state) là trạng thái — không nhầm lẫn |
| **Hard filter vs soft score tách bạch** | Liquidity/drawdown/data quality là filter (loại thẳng), không phải scoring (tránh double-counting với screener) |
| **Scoring variant theo market** | VN='income' (giữ dividend); US/HK/SG/JP='growth' (replace bằng risk filter) — tránh fail growth stocks |
| **Hurst on-demand không bulk compute** | Compute cost cao, chỉ cần cho BUY/WATCH list (~30-50 mã/ngày) |
| **Hurst là metadata không phải scoring** | Tránh trùng chức năng với ADX, dùng làm confidence flag cho LLM |
| **Score components lưu JSON trong signal_daily** | Cho LLM explainer giải thích "tại sao chọn", không cần thêm 8+ cột |
| **Core/Sleeve split (logic-only)** | Portfolio core-satellite: `core` defensive/quality scorer-driven; `sleeve` swing/discretionary ring-fenced ≤10% (hard 15%). Không sub-account moomoo → mọi tường do phần mềm tính & cảnh báo (xem section "Portfolio — Core/Sleeve"). |
| **VN price unit — DB nghìn-VND, serving layer chuẩn hoá VND, FE không biết convention** | vnstock trả giá VN theo **nghìn-VND** (FPT close `71.6` = 71.600 đ). Toàn bộ DB giữ nguyên convention đó: `price_daily`, `indicator_daily`, và `market_config.liquidity_threshold` (2.000.000 nghìn-VND = 2 tỷ). **KHÔNG scale cột DB** — indicator đang freeze @2026-05-07 cho validation, đổi đơn vị là phá backtest + lệch threshold. Thay vào đó **serving layer (FastAPI) nhân `PRICE_SCALE[market]` lúc trả ra**, nên frontend không phải biết convention nào cả. Ngược lại (FE tự nhân 1000) sẽ nhét đơn vị dữ liệu vào tầng trình bày, vi phạm "FE không chứa business logic" và nhân đôi rắc rối khi mở US/HK. Chỉ scale cột mang đơn vị **tiền** (giá, MA, band, ATR, VWAP, đỉnh/đáy 252d, `avg_value_*`); **không** scale ratio/%/rank/volume/returns/RSI/ADX/`bb_pct_b`/`atr_pct`/volatility/drawdown/`distance_*`/`rs_*`. Danh sách cột: `app/services/units.py`. |
| **`portfolio_position` lưu VND thật; convention nghìn-VND bị cô lập trong `price_daily` + `indicator_daily`** | User nhập `entry_price`/`exit_price`/`stop_loss`/`target_price` đúng con số nhìn thấy ở broker (moomoo hiển thị 68.000 → lưu `68000`), KHÔNG phải nghìn-VND. Lý do: bảng này do người nhập tay, bắt người quy đổi theo đơn vị máy là mời gọi nhập sai. Hệ quả: nghìn-VND chỉ còn tồn tại ở đúng 2 bảng do vnstock ghi (`price_daily`, `indicator_daily`) — mọi thứ khác trong hệ thống là VND thật. `portfolio_service` nhân `PRICE_SCALE[market]` vào `last_close` trước khi tính market value; `cost_basis` giữ nguyên. Kèm **sanity guard**: `last_close / entry_price >= 100` → đẩy warning "nghi nhập nhầm đơn vị nghìn-VND" vào `warnings[]` (cảnh báo, không tự sửa — không phân biệt được chắc chắn với mã sập 99%). |
| **Ticker global luôn kèm hậu tố sàn (`.US`/`.HK`/`.SI`/`.T`); mã VN để trần** | `symbol.ticker` là khoá duy nhất toàn hệ thống (PK + FK từ mọi bảng). Mã US trần đè lên mã VN cùng tên — 49 mã S&P 500 trùng (CAT, ABT, UPS, PNC…); đợt chạy 2026-09-10 đã gắn nhầm benchmark `SPY` cho `CAT`/`ABT` của VN vì thế. `.HK/.SI/.T` trùng hậu tố Yahoo, còn `.US` là hậu tố **nội bộ**: `YfinanceProvider.fetch_ohlcv` cắt đi trước khi gọi Yahoo. Benchmark US = `SPY.US`. Bảng hậu tố: `TICKER_SUFFIX` trong `app/core/constants.py`. Migration: `scripts/migrate_us_ticker_suffix.py` (2026-10-11). |
| **Entitlement check dùng cost basis, cap dùng MV** | Hai cơ chế đo 2 thứ khác nhau. `entitlement_breach = sleeve_cost_basis > entitlement`: MV chứa lãi chưa chốt → sleeve tự tăng giá sẽ bị báo "tiêu quá vốn" oan, dù chưa hề rót thêm đồng nào. Cap thì ngược lại, vẫn dùng MV vì exposure do lãi vẫn là exposure thật. |
| **`sleeve_realized_pnl` tính on-the-fly, KHÔNG ghi vào ledger** | Realized P&L đã suy ra được từ `portfolio_position` (bucket=sleeve, status=closed). Ghi thêm 1 dòng ledger = **double-source**: user sửa exit_price hoặc reclassify position là 2 nguồn lệch nhau ngay, và không có gì bắt buộc 2 bên khớp. Ledger chỉ giữ vốn **ngoại sinh** user nhập tay (`alloc`, `external_deposit`) — thứ không suy ra được từ đâu khác. DB CHECK còn đúng 2 giá trị. |

---

## Portfolio — Core/Sleeve split (logic-only)

Danh mục theo cấu trúc **core-satellite**. **KHÔNG dùng sub-account moomoo** → không có tường
vật lý; **mọi ranh giới do phần mềm tính & cảnh báo** (soft walls, enforced ở service/UI layer).

| Bucket | Bản chất | Nguồn tín hiệu | Trần vốn |
|---|---|---|---|
| `core` | Defensive/quality, **scorer-driven** (Phase D: z-score DIST+LOWVOL) | Scorer deterministic | phần còn lại |
| `sleeve` | Swing/discretionary, ring-fenced | **Discretionary** tới khi Phase E momentum scorer validated | **≤10%** tài khoản, **hard cap 15%** |

- `sleeve_pct = sleeve_MV / total_MV` tính **live** từ giá hiện tại (không phải giá vốn).
  Cảnh báo khi > 10%, cờ đỏ cứng khi > 15%.

> **Cap và entitlement là 2 cơ chế khác nhau — cố ý dùng 2 mẫu số khác nhau:**
> **cap** đo *exposure* → dùng **MV** (sleeve phình vì lãi vẫn là exposure thật, vẫn cảnh báo).
> **entitlement** đo *funding* → dùng **cost basis** (lãi chưa chốt không phải tiền được cấp).

### 3 bức tường (software-enforced)
1. **Bucket label gắn lúc entry** — mỗi position có `portfolio_position.bucket ∈ {core, sleeve}` (DEFAULT `core`).
2. **Asymmetric funding — KHÔNG BAO GIỜ refill sleeve từ core.** Sleeve chỉ được cấp vốn từ:
   `alloc` (phân bổ ban đầu 1 lần) · `external_deposit` (tiền ngoài) · lãi/lỗ sleeve đã chốt.
   Core KHÔNG bao giờ là nguồn (DB CHECK trên `event_type` chặn thẳng `refill_from_core`).

   ```text
   sleeve_entitlement = SUM(sleeve_capital_ledger.amount)          -- vốn ngoại sinh, user nhập
                      + realized_pnl(position sleeve status='closed')  -- tính on-the-fly
   ```

   **`sleeve_realized_pnl` KHÔNG còn là event_type trong ledger** (bỏ 2026-07-31, xem
   decision table). Ledger chỉ giữ 2 loại: `alloc`, `external_deposit`.
3. **P&L tách 2 dòng** core/sleeve, **không trộn**. Mỗi bucket có đường P&L riêng.

### Reclassify bucket = sự kiện CÓ LOG, bắt buộc reason
- Mọi lần đổi bucket ghi vào `position_reclassification_log` (`from_bucket`, `to_bucket`, `reason NOT NULL`).
- Mục đích: **chống né stop** bằng cách đổi nhãn `sleeve → core` để khỏi phải cắt lỗ theo kỷ luật sleeve.
  Không cho reclassify không lý do.

### Theo dõi sleeve (KHÔNG chấm bằng defensive scorer)
- Sleeve **không** đi qua scorer defensive (khác mục tiêu). Track bằng:
  - **stop-distance** (giá so với `stop_loss`).
  - **holding-period alarm**: swing kỳ vọng 1–4 tuần → **giữ quá 40 ngày mà chưa thoát = cảnh báo
    "bag, không phải swing"** (đang ôm lỗ tự huyễn hoặc là swing).
- Tín hiệu sleeve = **discretionary** cho tới khi **Phase E momentum scorer** được validated (ngoài scope hiện tại).

### Portfolio screen spec (service/UI — CHƯA build, chỉ spec)
- **2 dòng P&L riêng** core vs sleeve (không trộn).
- **Live cap %**: hiển thị `sleeve_pct` realtime; vàng khi >10%, đỏ khi >15%.
- **Entitlement check**: cờ đỏ nếu `sleeve_COST_BASIS > sleeve_entitlement` (sleeve deploy quá vốn
  được cấp). Cost basis = vốn vào các position sleeve **đang mở**. KHÔNG dùng MV ở đây.
- **Holding-period alarm** cho position sleeve giữ > 40 ngày.
- **Reclassification log view**: xem lịch sử đổi bucket + reason.

> Trạng thái: doc + schema DONE. Service/repo/UI **chưa build** (chờ review schema).

## Out of scope (KHÔNG build)

- ML price prediction.
- Real-time intraday data.
- Auto order execution.
- Multi-user auth (v1).
- Redis (chưa cần).
- Zipline (deprecated).
- TA-Lib.
- **Risk penalty layer** (`final = technical - risk_penalty`) — đã có hard filter làm việc đó, tránh double-counting.
- **Graduated RSI scoring** (45-55=25, 40-45=15, ...) — giữ binary 0/25 cho dễ debug và backtest.
- **Market regime filter** (bull/bear macro detection) — defer Phase 3+, không phải v1.
- **Bulk Hurst compute** — chỉ tính on-demand cho BUY/WATCH.

---

## Commands

Setup:

```bash
cp .env.example .env
.venv_quantx/bin/pip install -r requirements.txt
python scripts/init_db.py
```

Backfill (one-off):

```bash
python scripts/backfill_history.py --market VN --years 10
python scripts/backfill_history.py --market US --years 10
```

Daily pipeline:

```bash
python scripts/sync_prices_vn.py
python scripts/sync_prices_global.py
python scripts/calc_indicators.py
python scripts/run_scoring.py
python scripts/morning_report.py
```

Dev:

```bash
uvicorn app.main:app --reload        # backend :8000
cd frontend && npm run dev           # frontend :3000
.venv_quantx/bin/python -m pytest tests/ -q    # 75 test (~50s cold)
```

Commit (mọi agent):

```bash
tools/commit.sh -a "fix(scope): mô tả"          # chạy 4 guard rồi commit — xem tools/README.md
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
- JSON column: DuckDB hỗ trợ native — `score_components JSON` query bằng `json_extract()`.
- `ALTER TABLE ADD COLUMN` an toàn cho cột mới (default NULL); với schema thay đổi lớn, drop + recreate sạch hơn.
- ⚠️ **duckdb `1.5.2` ném `INTERNAL Error: Attempted to access index 0 within vector of size 0`** ngẫu nhiên trong SELECT/upsert khi batch nhiều mã vào `price_daily` lớn (làm hỏng connection giữa chừng → mọi mã sau trong cùng run cũng lỗi). **Dùng `duckdb>=1.5.5`.** (Gặp 2026-09-10 khi backfill global.)

### Indicator pipeline
- **Warmup 400 trading days** trước `start_date` để EMA200/SMA200/rs_score_6m/Hurst ổn định. Cắt warmup khi ghi `indicator_daily`.
- ⚠️ **Warmup đếm theo PHIÊN, tuyệt đối không dùng `timedelta(days=400)`** — mã UPCOM thanh khoản thấp chỉ giao dịch <100 phiên trong 400 ngày lịch → EMA200 NULL dù DB thừa lịch sử, và **không ném lỗi**. Dùng `PriceRepository.get_warmup_start(ticker, bars, before)`. (Bug thật, fix 2026-08-04.)
- ⚠️ **`pandas-ta` trả `None` chứ không phải Series NaN** khi chuỗi ngắn hơn lookback → cột dtype=object → so sánh vỡ với `TypeError`. Mọi lời gọi `ta.*` phải bọc `safe_series`/`safe_column` trong [app/features/_ta_safe.py](app/features/_ta_safe.py).
- **Bắt buộc dùng `adj_close`** trong tất cả features, không phải `close` raw. Sai → false signal hàng loạt trên VN stocks chia cổ tức.
- **MACD/Stochastic event flags** phải so với row trước (`shift(1)`); state flag chỉ check row hiện tại.
- **`rs_rank_*`** là cross-sectional — pass tính sau cùng (sau khi mọi mã đã có rs_score).

### Hurst
- Yêu cầu tối thiểu 252 data points; mã mới list <1 năm → `confidence='low'` hoặc skip.
- R/S vs DFA cho kết quả khác — pin `compute_Hc(kind='price', simplified=True)`, không mix.
- H thay đổi theo regime — dùng rolling 252d, không all-history.
- Drop ngày `data_quality_flag=True` trước khi compute để tránh outlier méo H.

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
- hurst package: https://pypi.org/project/hurst/
- Project map: [docs/project_map.md](docs/project_map.md)
- Architecture: [docs/architecture.md](docs/architecture.md)
- Roadmap: [docs/roadmap.md](docs/roadmap.md)
