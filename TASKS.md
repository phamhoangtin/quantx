# QuantX — Tasks

> Spec: **QuantX-mvp**. Steering: [AGENTS.md](AGENTS.md).
> Update mỗi khi hoàn thành 1 task hoặc có DB snapshot mới.

---

## Session 2026-10-11 — mở rộng universe global theo rổ chỉ số (moomoo) + hậu tố `.US`

Chốt với user: (1) mở rộng theo **rổ chỉ số**, không lấy toàn sàn; (2) mã US **kèm hậu tố `.US`**.
moomoo chỉ làm nguồn **danh sách mã**; giá lịch sử vẫn yfinance.

### Universe (161 → ~930 mã)
- [MoomooProvider](app/providers/global_markets/moomoo_provider.py) (hết là stub): `fetch_symbols(market, plates)` gộp
  thành phần các rổ qua `get_plate_stock`, đổi mã về ticker DB bằng `to_db_ticker`
  (`HK.00700`→`0700.HK`, `US.BRK.B`→`BRK-B.US`). Không phải `BaseProvider` — không kéo OHLCV.
  OpenD tắt → `MoomooError` ngay, không treo.
- Mã rổ **đã verify với OpenD thật** (`DEFAULT_INDEX_PLATES`): `US..SPX` (503) · `HK.800000`+`HK.800100`+`HK.800700`
  (HSI+HSCEI+HSTECH, 113 sau khử trùng) · `SG..STI`+`SG.LIST24223` (STI + Next 50, 80) · `JP..N225` (225).
  Mã index dạng `<MKT>..<SYM>` **không** có trong `get_plate_list` → `--list-plates` không dò ra, phải thử trực tiếp.
  REIT trong S&P 500 bị moomoo gắn `stock_type="ETF"` → KHÔNG lọc theo stock_type.
- **NEW** [scripts/sync_universe.py](scripts/sync_universe.py) — ghi bảng `symbol` (`--dry-run`, `--plates`, `--list-plates`).
  Không bật lại mã `active=false`; ticker đã thuộc sàn khác thì bỏ qua + cảnh báo.
- [backfill_history.py](scripts/backfill_history.py): market global đọc ticker từ bảng `symbol` (list curated chỉ còn
  là seed cho mã chưa có). Kèm fix: trước đây mỗi lần backfill HK lại bật `0011.HK` (Yahoo 404) về active.

### Hậu tố `.US` (decision mới trong AGENTS.md)
- **Vì sao**: `symbol.ticker` là khoá duy nhất toàn hệ thống; 49 mã S&P 500 trùng tên mã VN (CAT, ABT, UPS…).
  Đợt 09-10 đã gắn nhầm benchmark `SPY` cho `CAT`/`ABT` của VN (RS tính so với SPY) — giá không lẫn.
- `TICKER_SUFFIX` (thay `YFINANCE_SUFFIX`) + `US_TICKER_SUFFIX`; `YfinanceProvider.fetch_ohlcv` cắt `.US` trước
  khi gọi Yahoo. Benchmark US = `SPY.US` (constants, `MARKET_CONFIG_SEED`, `run_global_pipeline.sh`).
- **NEW** [scripts/migrate_us_ticker_suffix.py](scripts/migrate_us_ticker_suffix.py) — đổi `symbol` + bảng nhỏ; **xoá** dòng US ở
  `price_daily`/`indicator_daily`/`signal_daily` rồi nạp lại từ Yahoo (đổi tên tại chỗ 1,1M dòng trên bảng có
  unique index + FK chạy >17 phút/bảng). Đã chạy trên DB thật.
- Test 108 → **128**.

### Bài học vận hành
- **Máy ngủ giữa chừng làm job nền đứng hình** (pmset log: `Maintenance Sleep`) — JP indicator đứng 30 phút, không
  lỗi nào trong log. Job dài phải chạy `nohup caffeinate -is …` và cắm sạc.
- **Đừng sửa `tools/*.sh` khi nó đang chạy** — bash đọc lại file; đã gây cảnh báo giả "benchmark SPY.US thiếu".

Backup: `quantx.backup-20261011-pre-universe.duckdb` (trước mọi thay đổi) · `…-pre-us-suffix.duckdb` (đã mở rộng, chưa đổi hậu tố).

---

## Session 2026-09-10 — Phase 3 hạ tầng global markets (US/HK/SG/JP), code-only

Chốt với user: cả 4 sàn · **chỉ yfinance** (moomoo để sau) · frontend slice tối thiểu đa tiền
tệ **không FX** · **chưa** tự động hoá (chạy tay). Kế hoạch: `~/.claude/plans/l-n-k-ho-ch-cho-wobbly-ladybug.md`.

### Backend
- [YfinanceProvider](app/providers/global_markets/yfinance_provider.py) viết lại: universe US 55 / HK 50 / SG 26 / **JP 30 (trước rỗng)**; `fetch_symbols` trả `ticker` **đã kèm suffix** `.HK/.SI/.T` (fix bug [price_ingestion.py:94](app/ingestion/price_ingestion.py#L94) gọi `fetch_ohlcv` không suffix — Option A: lưu ticker kèm suffix vào DB); HK/SG/JP kèm 1 pseudo-row index (`^HSI/^STI/^N225`) để RS không degraded. Xoá `fetch_ohlcv_with_market` (code chết).
- Thống nhất tên benchmark: `MARKET_CONFIG_SEED` `HSI/STI/NKY` → `^HSI/^STI/^N225` (khớp `constants.MARKET_BENCHMARKS`). `_seed_market_config` upsert nên `init_schema` tự cập nhật DB thật.
- [backfill_history.py](scripts/backfill_history.py): benchmark single-ticker `"VNINDEX" if VN else "SPY"` → `MARKET_BENCHMARKS.get(market)`; tách delay — non-VN dùng hằng số yfinance 0.5s, không lấy tier vnstock theo API key.
- **NEW** [scripts/sync_prices_global.py](scripts/sync_prices_global.py) — daily delta sync US/HK/SG/JP (mô phỏng `sync_prices_vn.py`, load ticker từ bảng `symbol`, không look-ahead guard).
- **NEW** `GET /api/markets` — [routes/markets.py](app/api/routes/markets.py) + [services/market_config_service.py](app/services/market_config_service.py) (bỏ stub) expose currency/benchmark/variant/threshold cho FE.
- Cleanup: [validation.py:56](app/backtesting/validation.py#L56) HK/SG/JP hết lấy nhầm US risk-free (`MARKET_RISK_FREE_RATES.get`).

### Frontend (slice tối thiểu, `tsc`+`lint`+`build` sạch)
- [format.ts](frontend/src/lib/format.ts): `MARKET_MONEY` map + `formatMoney`/`formatLargeMoney`/`marketMoney`/`priceDivisor`/`moneyUnitLabel` theo sàn (VN giữ `/1000`+`tỷ/triệu`; US/HK/SG/JP dùng `Intl` currency, JP 0 decimals). Wrapper VN cũ (`formatPriceVN`, `VN_PRICE_UNIT*`, `formatLargeValue`) giữ nguyên.
- `price-chart.tsx` nhận `market` → chia `priceDivisor` (VN 1000, else 1) + precision/minMove theo sàn. `stock-header`/`signal-card`/`score-attribution`(+`ComponentRow`/`Block`) + stock detail page thread `market`.
- **NEW** `market-switcher.tsx` — link `?market=` trên feed "Hôm nay"; `page.tsx` đọc `searchParams.market` (default VN).
- `client.ts`/`types.ts`: `getMarkets()` + `MarketConfigItem`.

### Test: 75 → **108** (`.venv_quantx/bin/python -m pytest tests/ -q`)
- **NEW** [tests/test_providers/test_yfinance.py](tests/test_providers/test_yfinance.py) (17) — suffix, JP universe non-empty, pseudo-row index, `_normalise_df` schema (mock `yf.download`).
- **NEW** [tests/test_scoring/test_position_scorer.py](tests/test_scoring/test_position_scorer.py) (16) — nhánh `growth` lần đầu có test: biên `>`/`>=`/`<`, `rs_strong` là AND, volatility so **sau** annualize, variant lạ → fallback `income`, NaN không vỡ.

### Tool chạy Part E
**NEW** [tools/run_global_pipeline.sh](tools/run_global_pipeline.sh) — 1 lệnh cho 4 sàn: backfill
(kèm benchmark index riêng) → calc_indicators → run_scoring (`--date` auto = max calc_date) →
verify. Smoke `--markets "US" --limit 3 --years 2` đã pass: SPY 501 rows, AAPL composite=55 WATCH,
`variant=growth` ✓. Xem [tools/README.md](tools/README.md).

### Overnight run 2026-09-10 — XONG (data + indicator + signal @2026-09-08 cho cả 5 sàn)

**NEW** [tools/overnight_run.sh](tools/overnight_run.sh) — orchestrator tuần tự, cap tại **2026-09-08**:
backup DB → backfill giá intl → xoá rows > 09-08 → sync VN **537 mã** tụt (`max_date ∈ [08-03, 09-08)`;
791 mã đã xong hôm qua, 212 mã kẹt < 08-03 bỏ qua) → `calc_indicators` VN + intl → `run_scoring` → verify.
Backup: `data/duckdb/quantx.backup-20260910-011330-pre-overnight.duckdb`.

Thêm cờ: `backfill_history.py --end`, `sync_prices_vn.py --end --tickers-file`,
`sync_prices_global.py --end`, `run_global_pipeline.sh --end`.

**Sự cố + khắc phục:** DuckDB **1.5.2** ném `INTERNAL Error: index 0 within vector of size 0` ngẫu
nhiên trong SELECT/upsert → HK/SG backfill crash sớm, JP/HK `calc_indicators` chỉ xong 2/31 & 8/49.
**Nâng `duckdb` 1.5.2 → 1.5.5** (unpinned trong requirements.txt) → chạy lại HK/SG/JP → `errors=0`.
Mã `0011.HK` (Hang Seng Bank) Yahoo trả 404 → `active=false`.

**Trạng thái cuối (signal_date = 2026-09-08):**
| sàn | mã có giá | ind@09-08 | benchmark | signal | BUY/WATCH/AVOID |
|---|---|---|---|---|---|
| VN | 1540 | 857¹ | VNINDEX 4613 | 857 | 0 / 25 / 832 |
| US | 56 | 56 | SPY 500 | 56 | 2 / 21 / 33 |
| HK | 49 | 49 | ^HSI 2459 | 49 | 7 / 15 / 27 |
| SG | 25 | 25 | ^STI 2510 | 25 | 5 / 3 / 17 |
| JP | 31 | 31 | ^N225 2442 | 31 | 2 / 13 / 16 |

¹ VN: 857 = số mã thực sự giao dịch phiên 09-08 (UPCOM thanh khoản thấp không giao dịch mỗi ngày →
indicator mới nhất < 09-08 → `run_scoring --date 09-08` skip). Khớp hành vi cohort 08-03 (880 signal).
`variant=growth` xác nhận cho cả 4 sàn intl. Intl data = **full 10 năm** (2016-09-08 → 2026-09-08).

### ⏸ CHƯA làm
Frontend chưa migrate label "VND" cứng ở `add-position-form`/`watchlist-manager`/`positions-table`
(portfolio còn VN-only, no-FX). Universe intl đang là list curated trong `yfinance_provider.py`
(US 56 / HK 49 / SG 25 / JP 31) — mở rộng khi cần.

---

## Session 2026-08-05 — phủ test tầng logic tiền + sync lại doc với DB thật

### ✅ 55 test mới (20 → **75**, pass hết trong 2,7s)

Chọn đúng phần **chưa có test mà sai thì im lặng**: tiền và filter. Cả 3 file đều là logic
thuần (không I/O ngoài DuckDB in-memory) nên chạy nhanh, không cần fixture nặng.

| File | Test | Khoá cái gì |
|---|---|---|
| [tests/test_services/test_units.py](tests/test_services/test_units.py) | 13 | Cột nào là TIỀN. Bẫy thật: `atr_14` là tiền / `atr_pct` là %; `bb_middle` là tiền / `bb_pct_b`+`bb_width` là ratio; `avg_value` là tiền / `avg_volume` là số cổ phiếu; **`macd_hist` LÀ tiền** (hiệu 2 EMA giá). Cộng cả bug Decimal→float (không ép kiểu thì FastAPI trả **chuỗi** `"74.9963"`). |
| [tests/test_scoring/test_risk_filter.py](tests/test_scoring/test_risk_filter.py) | 17 | 6 hard filter: biên `<` vs `<=` (đúng ngưỡng phải PASS), filter 3 và 6 là **AND không phải OR**, volatility so sánh **sau khi × √252**, NaN/None/row rỗng không được vỡ giữa vòng 1.500 mã, `failures[]` liệt kê đủ lý do chứ không dừng ở cái đầu. |
| [tests/test_services/test_portfolio_service.py](tests/test_services/test_portfolio_service.py) | 25 | `PRICE_SCALE` áp vào `last_close` chứ không vào `cost_basis`; **cap dùng MV / entitlement dùng cost basis** (2 test ngược chiều nhau: sleeve lãi ×4 → cap breach nhưng entitlement KHÔNG breach; sleeve lỗ → MV tụt dưới entitlement mà vẫn breach vì cost vượt); entitlement = ledger + realized on-the-fly; `entitlement=None` khi chưa migrate **khác** `0.0`; holding alarm chỉ sleeve-đang-mở; sanity guard nghìn-VND; validate `create_position`. |

**Mutation-test 6 lỗi cố ý — bắt được cả 6** (test xanh mà không chặn được gì thì vô nghĩa):
entitlement đổi sang MV → 2 fail · quên scale `last_close` → 5 fail · nhét `atr_pct` vào cột tiền
→ 1 fail · liquidity `<`→`<=` → 1 fail · volatility quên annualize → 2 fail · `severe_downtrend`
AND→OR → 5 fail. Revert xong về lại 75 pass.

### 🔧 Sửa 2 claim SAI trong chính file này
Cùng loại với 2 claim đã sửa 2026-08-03, chỉ là lần đó chưa quét hết `wc -l` toàn repo:
- `MoomooProvider` đánh `[x]` — thực tế [moomoo_provider.py](app/providers/global_markets/moomoo_provider.py)
  **1 dòng comment**. Kéo theo: Phase 3 global markets chưa có provider nào cho HK/SG/JP.
- `exceptions.py` nằm trong dòng "Core ✅" — cũng **1 dòng comment**, `QuantXError` chưa tồn tại.
  Mọi chỗ đang raise exception thuần Python.
- (`app/services/market_config_service.py` cũng rỗng nhưng chưa từng được claim — repo tương ứng
  `market_config_repo.py` thì có thật và đang được scoring dùng.)

### 📊 Bảng DB snapshot đã lỗi thời → cập nhật (xem dưới)
Bảng cũ đề "2026-07-17" và ghi `indicator_daily` **FREEZE @2026-05-07**. Mốc freeze đó **không còn
tồn tại trong DB** — session 08-04 đã tính tới 2026-08-03 (tác động đã đo: `ema_200`/`rsi_14`/
`adx_14`/`rs_score_6m` giống hệt, chỉ `rs_rank_6m` xê dịch ≤2 điểm). Ai cần cohort freeze để
so lại kết quả A/B cũ thì lấy từ `data/duckdb/quantx.backup-2026-08-03.duckdb`.

---

## Session 2026-08-04 — chạy pipeline tới hiện tại + 2 bug indicator

**Data đã cập nhật tới 2026-08-03.** `price_daily` 3,46M · `indicator_daily` **3.458.595**
(1.540 mã, trước là 1.511) · `signal_daily` +911 dòng @2026-08-03.

### 🐞 Bug 1 — pandas-ta trả `None`, code không lường (395/1541 mã fail)
`ta.ema(close, length=200)` trả **`None`** (không phải Series NaN) khi chuỗi ngắn hơn lookback
→ gán vào DataFrame tạo cột dtype=object → `TypeError: '>' not supported between float and NoneType`
([trend.py:42](app/features/trend.py#L42)); với hàm trả DataFrame thì `None.columns` → AttributeError.

Fix: **NEW** [app/features/_ta_safe.py](app/features/_ta_safe.py) — `safe_series` / `safe_column` quy
mọi kết quả về Series NaN. Áp cho `trend.py`, `momentum.py`, `volatility.py`, `volume.py`.
KHÔNG fallback về 0 (0 là giá trị có nghĩa với MACD hist / CCI / OBV).

### 🐞 Bug 2 — warmup đếm nhầm đơn vị (im lặng, nguy hiểm hơn)
AGENTS.md ghi "warmup **400 trading days**" nhưng code là `last_calc_date - timedelta(days=400)`
= 400 **ngày lịch**. Đo thực tế trong 400 ngày lịch: 329 mã chỉ có 100-199 phiên, **310 mã <100 phiên**
→ EMA200/SMA200 NULL dù DB thừa lịch sử. DP2 nạp 12 phiên, BCP 90 phiên, cả FPT cũng chỉ 271/400.

Hệ quả nếu không phát hiện: ~639 mã vĩnh viễn fail `ema_alignment` → không bao giờ có điểm position,
**mà không hề ném lỗi**. Chạy resume ra kết quả khác chạy full.

Fix: **NEW** [`PriceRepository.get_warmup_start()`](app/storage/repositories/price_repo.py#L145)
đếm đúng PHIÊN (`ORDER BY trade_date DESC LIMIT n`). `WARMUP_DAYS` → `WARMUP_BARS`.

### ✅ Test đầu tiên của repo — 20 test, pass hết
- [tests/test_features/test_ta_safe.py](tests/test_features/test_ta_safe.py) — chuỗi 5/30/186 phiên
  không được vỡ; chốt chặn ngược: chuỗi đủ dài vẫn phải ra số thật (fix không được biến hết thành NaN).
- [tests/test_repositories/test_price_repo_warmup.py](tests/test_repositories/test_price_repo_warmup.py)
  — mã giao dịch 1 phiên/tuần vẫn phải đủ 400 bar; ít hơn `bars` → None để caller nạp full.

### Dọn hậu quả lần chạy hỏng
56.098 dòng ghi bằng warmup hỏng đã bị xoá; `indicator_daily` khôi phục từ
`quantx.backup-2026-08-03.duckdb` rồi tính lại → `errors=0`, processed 1426.

**Tác động lên mốc freeze 05-07 (đã đo):** `ema_200`/`rsi_14`/`adx_14`/`rs_score_6m` **giống hệt
từng byte**. Chỉ `rs_rank_6m` xê dịch 641/880 mã, **tối đa 2 điểm rank**, TB 0,84 — tất yếu vì
universe tăng 1.511→1.540 mã. VN dùng variant `income` (đọc `rs_score_6m`, KHÔNG đọc `rs_rank`)
→ 880 dòng `signal_daily` @05-07 không bị ảnh hưởng.

### Kết quả scoring @2026-08-03
`processed=1540, skipped=1, errors=0` → **891 AVOID, 20 WATCH, 0 BUY**. Top composite = 65
(ABB/MSB/SCL/TDM), dưới ngưỡng BUY 70.

Filter loại: liquidity 1.297 · volatility>80% 486 · severe_downtrend 427 · drawdown<−50% 260 ·
data_quality 200 · abnormal 39.

→ **0 BUY lần nữa xác nhận kết luận Phase 2.6**: scorer binary 4×25 không dùng được. Data tươi
không sửa được điều đó, cần Phase D.

### ⚠️ Phát hiện phụ — `--date latest` là "latest CỦA TỪNG MÃ"
`run_scoring --date latest` chấm mỗi mã tại ngày indicator mới nhất *của chính nó*, nên
`signal_daily` giờ có ~120 signal_date rải rác (38 dòng @2024-07-25 của mã đã ngừng giao dịch).
Serving layer dùng `max(signal_date)` nên UI vẫn đúng (as_of=2026-08-03, 20 tín hiệu), nhưng
KHÔNG có cohort "toàn universe cùng một as-of date" cho ngày mới. Cần quyết định: `latest` nên là
ngày giao dịch chung, hay giữ per-ticker? Ảnh hưởng trực tiếp tới validation nhiều as-of date của Phase 2.6b.

---

## Session 2026-08-03 (b) — dọn dẹp trước khi bắt đầu Phase D

**Gỡ Streamlit hoàn toàn.** `app/ui/` xoá hẳn (10 file — trong đó 6 file là stub 1 dòng,
chỉ `01_morning_feed.py` có code thật nhưng đã bị `frontend/src/app/page.tsx` thay).
`streamlit` + `plotly` gỡ khỏi `requirements.txt`. `scripts/init_project.py` cũng gỡ
phần sinh `app/ui/` để chạy lại không hồi sinh code chết.

**Xoá scaffold rỗng đội lốt "đã xong"** — file 1-dòng-comment do `init_project.py` sinh, chưa
bao giờ có code, không file nào được import:
- `app/api/routes/analysis.py`, `market_data.py` (không wire vào `main.py`; `stock.py` đã phục vụ)
- `app/services/market_data_service.py` (đã bị `stock_service` thay)
- 7 file `tests/test_*.py` — **cả 7 đều 0 byte**, khiến `pytest` báo xanh với 0 test

**Gỡ dependency không dùng**: `sqlalchemy` (AGENTS chốt DuckDB không PostgreSQL),
`redis` + `psycopg2` (nằm trong Out of scope).

**Sửa 2 claim SAI trong doc này:**
1. Mục "Agents (LLM)" đánh `[x]` — thực tế cả 5 file agent là stub rỗng, tầng LLM chưa tồn tại.
2. P0 frozen guard ghi "Unit-tested" — không có test nào.

**⚠️ Test coverage = 0.** `pytest tests/ --collect-only` → *no tests collected*. Trước khi
redesign scorer (Phase D) nên có test cho `risk.py` frozen guard + `risk_filter.py` + scoring,
vì đó là phần sắp sửa nhiều nhất.

**Còn rỗng nhưng CỐ Ý GIỮ** (entry-point tương lai có tên trong cron table AGENTS.md):
`scripts/morning_report.py`, `scripts/sync_prices_global.py`, `app/ingestion/scheduler.py`,
`app/services/notification_service.py`, `app/agents/*.py`. Tất cả đã đánh `[ ]` đúng trạng thái.

---

## Session 2026-08-03 (a) — serving layer + 4 màn frontend

**Migration core/sleeve ĐÃ APPLY trên DB thật** (verify: `portfolio_position.bucket`,
`sleeve_capital_ledger`, `position_reclassification_log` đều tồn tại). Cổng "chờ review schema"
ở phần dưới đã được gỡ — mục Current state bên dưới còn ghi "chờ review" là đã cũ.

**Backend mới** (route → service → repo, giữ nguyên repository pattern):
- `GET /api/symbols?q=` — search ticker/tên, xếp hạng exact → prefix → tên. Metadata thuần,
  không kèm giá để mỗi phím gõ không phải quét `price_daily`.
- `GET /api/backtest/runs` + `/runs/{id}` — đọc 24 row `backtest_run` có sẵn. Bóc `params` tóm tắt,
  tính `excess_vs_benchmark = total_return - benchmark_ret`, **loại `params.tickers`** ở endpoint
  danh sách (1 row arm b chứa 842 mã).
- `watchlist` — bảng MỚI (đã tạo trên DB thật) + repo + service + GET/POST/DELETE. Hybrid:
  `items` (user chọn) và `suggestions` (cohort BUY/WATCH) là **hai mảng riêng**, không trộn.
- `POST /api/portfolio/positions` — mở vị thế từ UI. Validate ở service (bucket, qty>0,
  stop < entry, ticker tồn tại), trả nguyên snapshot mới để cap breach hiện ngay.
- `get_db_write` — dependency connection GHI tách riêng, chỉ endpoint ghi mới dùng.

**Frontend**: stock detail (mặc định 1Y + tabs 3M/6M/1Y/3Y/ALL, fetch 4 endpoint song song,
ô đổi mã Cmd+K), màn Backtest (bảng A/B), màn Watchlist (thêm/xoá + gợi ý), form thêm vị thế.
Payload chart FPT **337 KB → 31,6 KB** (2.687 → 249 nến). `tsc --noEmit`, `eslint`, `next build` sạch.

**Chưa làm**: đóng/sửa vị thế (chỉ có tạo), reclassify bucket qua UI, equity curve chart ở màn
Backtest (endpoint `/runs/{id}` đã có, FE chưa vẽ), Q&A endpoint.

---

## Current state

- **Phase**: 2.6 ✅ (OOS A/B validation + scorer research HỘI TỤ) → **Phase D redesign scorer** (chờ chốt định vị). Portfolio core/sleeve: schema ĐÃ apply, service/repo/API xong, UI còn thiếu đóng/sửa vị thế + reclassify.
- **Last session**: 2026-09-10 (Phase 3 hạ tầng global markets, code-only — xem session entry đầu file)
- **Test**: 108 pass (`_ta_safe` 12 · warmup 8 · units 13 · risk_filter 17 · portfolio_service 25 ·
  **yfinance 17** · **position_scorer/growth 16**).
  **Vẫn chưa có test**: `swing_scorer`/`composite_scorer`, `risk.py` frozen guard,
  `pipeline.py`, các repo còn lại. Đây là danh sách nên bù trước khi Phase D sửa scorer.
- **Đang làm**: Xong toàn bộ validation scorer (kết luận: scorer binary cũ yếu; **v2 = z-score DIST+LOWVOL là defensive/quality factor thật, validated 7 năm/4 regime**). Đã build P0 frozen guard + doc+schema core/sleeve. Đang đứng ở 2 cổng quyết định của user.

**Kết quả validation (chi tiết đầy đủ 16 phần: [docs/ab_testing_context.md](docs/ab_testing_context.md)):**
- Scorer binary 4×25 cũ: IC ~0, OOS lật âm — **không dùng được**.
- **v2 (z DIST + z LOWVOL)**: IC-IR 1.35, qua GATE regime (alpha thật không chỉ beta), tradeable (turnover 35%/th < alpha). **Multi-year 2017-2023: up-alpha −0.29%/th, down +2.69%/th → DEFENSIVE THUẦN**. Product fork: v2 = "giữ vốn, gồng bear" KHÔNG phải "bắt sóng tăng".
- Scripts research: `analyze_ic.py`, `factor_combine.py`, `regime_ic.py`, `prototype_v2.py`, `survivorship_a2.py`.

**Đã build (session 2026-08-03):**
- ✅ **P0 frozen guard** — fold vào `data_quality_flag` ([app/features/risk.py](app/features/risk.py)): loại mã ≥3/5 phiên volume=0 hoặc ≥4/5 phiên giá đứng. (Có hiệu lực khi recompute indicator.) **⚠️ CHƯA có unit test** — bản ghi cũ ghi "Unit-tested" là SAI, đã sửa 2026-08-03.
- ✅ **Core/sleeve doc+schema** — [AGENTS.md](AGENTS.md) section + [schema.py](app/storage/schema.py) (bucket col + `sleeve_capital_ledger` + `position_reclassification_log` + `_alter_portfolio_position`). **Migration ĐÃ apply trên DB thật** (verify: cả 3 đều tồn tại). Repo + service + API xong; service có test từ 2026-08-05. UI còn thiếu đóng/sửa vị thế + reclassify.

**⏸ CỔNG QUYẾT ĐỊNH đang chờ user:**
  1. **Chốt định vị sản phẩm** (defensive/quality core — data nghiêng hẳn về đây) → mở Phase D redesign scorer.
  2. **`--date latest` nên là ngày giao dịch chung hay per-ticker?** (xem Session 08-04) — chặn
     Phase 2.6b vì chưa có cohort "toàn universe cùng một as-of date" cho ngày mới.
  > Cổng "review schema core/sleeve" đã đóng — migration applied, không còn chờ gì.

### DB snapshot (2026-08-05, đo trực tiếp trên `data/duckdb/quantx.duckdb`)

| Bảng | Rows | Note |
|---|---|---|
| `symbol` | 1,541 | VN + VNINDEX |
| `price_daily` | 3.460.794 | 2008-02-21 → **2026-08-03** |
| `indicator_daily` | 3.458.595 | calc_date tới 2026-08-03 — **mốc freeze 05-07 KHÔNG còn**, muốn cohort freeze thì dùng `quantx.backup-2026-08-03.duckdb` |
| `signal_daily` | 2.420 | 911 @08-03 (891 AVOID / 20 WATCH / **0 BUY**) · 880 @05-07 · ~120 signal_date rải rác do `--date latest` per-ticker |
| `ingestion_log` | 7.491 | audit ETL |
| `backtest_run` | 24 | A/B (4 arm × 3 horizon × 2 phí) |
| `market_config` | 5 | VN threshold = 2.000.000 (nghìn-VND) |
| `indicator_hurst` | 0 | Phase 2.5 chưa chạy |
| `watchlist`, `portfolio_position`, `sleeve_capital_ledger`, `position_reclassification_log`, `market_event`, `dividend` | 0 | schema có, chưa có dữ liệu thật |

`signal_daily.llm_explanation`: **0/2.420 dòng có nội dung** — tầng LLM (`app/agents/*`) vẫn là 5 stub rỗng.

---

## ✅ Done

### Foundation
- [x] Project scaffold — 110+ files, 30 folders (`init_project.py`)
- [x] Core: `config.py` (pydantic), `constants.py`, `logging.py` (loguru)
- [ ] `app/core/exceptions.py` — **stub 1 dòng** (sửa 2026-08-05: trước đây bị gộp vào dòng trên và đánh `[x]`). `QuantXError` chưa tồn tại; hiện `PortfolioError` tự định nghĩa trong service.
- [x] Storage: `schema.py` (10 bảng — v1), `database.py`, repos (`symbol`, `price`, `indicator`, `signal`)

### Providers
- [x] `BaseProvider` abstract
- [x] `VnstockProvider` — VCI source, Community API key, rate-limit retry
- [x] `YfinanceProvider` — auto_adjust, end+1day fix
- [ ] `MoomooProvider` — **stub 1 dòng, CHƯA build** (sửa 2026-08-05: bản ghi cũ đánh `[x]` là SAI). Hệ quả: HK/SG/JP chưa có provider nào; Phase 3 phụ thuộc `yfinance` hoặc phải viết provider này trước.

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
- [ ] `morning_report.py` — **file 1 dòng comment, CHƯA build** (cron 07:00 không chạy được)

### Agents (LLM) — ⚠️ CHƯA BUILD (sửa 2026-08-03)
> Bản ghi cũ đánh `[x]` là SAI: cả 5 file đều là scaffold 1-dòng-comment, 0 dòng code.
> Toàn bộ tầng LLM chưa tồn tại — kéo theo `signal_daily.llm_explanation` luôn NULL.

- [ ] `base_agent.py` — Anthropic client wrapper (stub rỗng)
- [ ] `explainer.py`, `news_tagger.py`, `report_writer.py`, `qa_agent.py` (stub rỗng)
- [x] Prompt templates × 4 trong `app/agents/prompt_templates/` — cái này có thật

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

- [x] **Fix VN unit issue** — chọn hướng (a): seed VN `liquidity_threshold` = `2_000_000` (nghìn-VND), document convention trong `MARKET_CONFIG_SEED`. Re-seed DB xong, verify filter đúng.
- [x] **Backfill VNINDEX** — 4,528 rows (2008→2026-05-07) + symbol self-benchmark. RS thoát degraded mode (verified 6 mã).
- [ ] Chạy `calc_indicators.py` full cho 1,538 VN ticker (sau khi schema v2 ready)
- [ ] Chạy `run_scoring.py` full → expect ~1,538 signals/ngày, breakdown JSON đầy đủ
- [ ] Verify `screener.py` trả ra top BUY/WATCH list hợp lý — filter pass/fail count phải có log
- [ ] Sanity check 10 BUY signals đầu tiên: variant đúng, hard filter logic đúng, score_components đầy đủ
- [x] ~~Update UI page `app/ui/pages/01_morning_feed.py`~~ — moot: Streamlit đã gỡ 2026-08-03, `screener.py` giờ chỉ có FastAPI gọi.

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
- [x] `scripts/sync_prices_global.py` — daily US/HK/SG/JP sync (yfinance, resume, load từ `symbol`) — session 2026-09-10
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
- [ ] Wire `qa_agent.py` — cần endpoint `POST /api/ask` trước; màn `frontend/src/app/ask/` đang là placeholder

---

### Notification

- [ ] `app/services/notification_service.py` — Telegram sender (stub 1 dòng)

---

### UI (Next.js — `frontend/`)

> **Streamlit gỡ bỏ 2026-08-03**, `app/ui/` xoá hẳn. Mọi UI mới làm ở `frontend/src/app/`,
> lấy dữ liệu qua REST `/api`, KHÔNG query DuckDB trực tiếp.

Đã có: morning feed (`page.tsx`), stock detail, watchlist, portfolio, backtest,
**learning** (`/learning`, 2026-10-19 — bài học tĩnh cho người mới, nội dung ở
`frontend/src/lib/learning/lessons.ts`; popover chỉ số ở stock detail có link "Học kỹ hơn").
Tab **Ví dụ thực tế** `/learning/vi-du`: 6 mã VN (VIC/MWG/VCB/FPT/KDH/VAB) chốt phiên 2026-10-19,
số liệu TĨNH trong `lib/learning/examples.ts` — tính 1 lần bằng pipeline production trên lịch sử
tải mới toàn bộ từ vnstock (không ghi DB). Không tự cập nhật.
Ngưỡng trong bài học là bản CHÉP của rule backend — đổi ngưỡng scoring/filter thì sửa cả file này.

- [ ] Stock detail: nút **Hurst on-demand** + hiển thị LLM explain (chờ Phase 2.5 + agents)
- [ ] Backtest: vẽ equity curve — endpoint `/api/backtest/runs/{id}` đã có, FE chưa gọi
- [ ] Portfolio: đóng/sửa vị thế, reclassify bucket (hiện chỉ tạo mới được)
- [ ] `ask/` + `settings/` — đang là placeholder `EmptyState`

---

### Portfolio: core/sleeve infra (core-satellite, logic-only)

> Decision locked trong [AGENTS.md](AGENTS.md) section "Portfolio — Core/Sleeve split". Core=defensive scorer-driven;
> sleeve=swing/discretionary ring-fenced ≤10% (hard 15%). Không sub-account moomoo → soft walls do phần mềm enforce.

- [x] **doc** — AGENTS.md: decision entry + section đầy đủ (3 walls, reclassify-log, holding-period alarm, screen spec).
- [x] **schema** — `app/storage/schema.py` (ALTER-only, không drop-recreate):
  - `portfolio_position` ADD COLUMN `bucket` (core|sleeve, DEFAULT core, CHECK fresh-install; backfill core cho row cũ).
  - NEW `sleeve_capital_ledger` (event_type CHECK chặn `refill_from_core` — asymmetric funding).
  - NEW `position_reclassification_log` (reason NOT NULL — chống né stop).
  - `_alter_portfolio_position()` idempotent, wire vào `init_schema`. Verified in-memory (fresh + ALTER + idempotent).
- [ ] **⏸ CHỜ REVIEW SCHEMA** — chưa chạy migration trên DB thật; chưa build service/repo/UI.
- [ ] service/repo (sau review): `PortfolioRepository` (bucket-aware), `SleeveCapitalRepository`, entitlement calc,
  reclassify-with-log, holding-period alarm. Tuân repository pattern, loguru, không query DuckDB trực tiếp.
- [ ] UI `04_portfolio.py`: 2 dòng P&L riêng, live cap %, entitlement red-flag, holding-period alarm, reclass-log view.

---

### Phase 2.6 — OOS A/B validation (vectorbt) — hạ tầng ĐÃ BUILD (session 2026-07-15)

> Mục tiêu: validate scorer out-of-sample. Signals freeze @2026-05-07, chấm điểm trên holdout
> 05-08→07-14 (~46-48 phiên). vnstock có forward data (verified). VNINDEX giảm trong holdout
> (H10 −0.63%, H21 −3.67%) → test tốt xem scorer tránh downside không.

**Thứ tự chạy (freeze TRƯỚC, sync forward SAU — tránh look-ahead):**
`calc_indicators` → `run_scoring --date 2026-05-07` (freeze) → `sync_prices_vn.py` → `run_validation.py`.

- [x] `scripts/sync_prices_vn.py` — daily sync + resume + look-ahead guard (cảnh báo nếu indicator > freeze date).
- [x] `app/backtesting/engine.py` — **vectorbt-primary** (`Portfolio.from_orders` equal-weight buy-hold) + fallback pandas. `build_price_matrix` ép Decimal→float. Edge: mã thiếu forward obs bị drop (không ffill thành 0%).
- [x] `app/backtesting/metrics.py` — `compute_metrics` (Sharpe/Sortino/MaxDD/CAGR) + `forward_return_stats` (mean/median/win-rate/hit-rate cross-sectional).
- [x] `app/backtesting/report.py` — `build_run_payload` (→ backtest_run) + `build_summary_row`.
- [x] `app/backtesting/validation.py` — harness 4 arm × 3 horizon (10/21/46) × 2 phí (0/35bps): (a) cohort_vs_bench, (b) buy_vs_avoid, (c) score_decile monotonicity, (d) config_variant in-memory. Pre-flight look-ahead + benchmark-forward guard.
- [x] `app/storage/repositories/backtest_repo.py` — `BacktestRun` + insert/get.
- [x] `app/storage/repositories/signal_repo.py::get_cohort` — cohort recommendation-filtered, no limit.
- [x] `app/core/config.py` — `backtest_initial_capital/commission_bps/holding_periods`.
- [x] `scripts/run_validation.py` — CLI (`--arms --horizons --commissions --variant-weights --limit --no-persist`).
- [x] Verify: vbt là engine thật (không fallback), forward-return khớp tuyệt đối (FPT H21=4.15%), harness dry-run OK.
- [x] Forward sync xong (1538 ok, 3 lỗi delisted, tới 2026-07-14; cohort 878/880 có forward).
- [x] Chạy full `run_validation.py --market VN --variant-weights 0.5,0.5` → **24 rows persist vào backtest_run**, vbt engine xuyên suốt.

**Kết quả A/B (run 2026-07-15, holdout 05-08→07-14):**
| arm | H46 mean% | H46 excess vs VNINDEX | Ghi chú |
|---|---|---|---|
| (a) cohort_vs_bench (26 WATCH) | −3.71 | +0.51 | Ngắn hạn (H10/H21) TỆ HƠN index (excess −2.06/−0.90); chỉ hoà ở H46 |
| (b) buy_vs_avoid (842 AVOID) | −2.03 | +2.19 | AVOID basket rơi ÍT hơn VNINDEX — **artifact equal-weight vs cap-weight**, không phải skill |
| (c) score_decile | — | top−bottom H46 = **−1.97%**, **monotonic=False** | **Composite_score KHÔNG dự báo forward return** trên ngày này |
| (d) config_variant 0.5/0.5 | −2.73 | +1.50 | Alt cohort 94-98 mã, excess dương H21/H46 nhưng vẫn âm tuyệt đối |

**Diễn giải (QUAN TRỌNG — chưa kết luận được):**
1. **n=1 as-of date** → không đủ thống kê. Cần chạy nhiều as-of date (rolling) mới đánh giá được scorer.
2. **0 BUY** → arm (a) chỉ có WATCH (tier yếu nhất); arm (b) không có phía BUY.
3. **Benchmark chưa công bằng**: cohort equal-weight vs VNINDEX cap-weight → nên thêm baseline "equal-weight toàn universe" để tách skill khỏi weighting artifact.
4. **Decile bị chi phối bởi liquidity filter** (632 mã composite=0 do fail liquidity) → gradient điểm giữa nhóm pass-filter mới là cái cần xem.

**Next (Phase 2.6b — làm scorer đánh giá được):**
- [ ] Multi-date validation: loop nhiều as-of date (vd mỗi tháng 2024-2025) → phân phối excess return, không chỉ 1 điểm.
- [ ] Thêm baseline equal-weight universe (fair benchmark) bên cạnh VNINDEX cap-weight.
- [ ] Decile chỉ trên nhóm pass hard-filter (loại nhiễu composite=0).
- [ ] UI `03_backtest.py` đọc backtest_run (equity curve + bảng A/B).

---

### Phase 3 — Global markets (US/HK/SG/JP)

**Hạ tầng code XONG (session 2026-09-10)** — xem session entry đầu file. Còn lại là chạy pipeline + polish:

- [x] `YfinanceProvider` — universe 4 sàn (JP mới), suffix trong `fetch_symbols`, pseudo-row index
- [x] `scripts/sync_prices_global.py` · benchmark thống nhất `^HSI/^STI/^N225` · `GET /api/markets`
- [x] Test: `test_yfinance.py` (17) + `test_position_scorer.py` nhánh `growth` (16) — 75→108
- [ ] **Chạy backfill** `--market {US,HK,SG,JP} --years 10` (yfinance) → DB global còn trống
- [ ] `calc_indicators --market <M>` → verify log KHÔNG có `benchmark ... missing` (RS non-degraded)
- [ ] `run_scoring --market <M> --date <trading_day>` → verify `score_components.position.variant == growth`
- [ ] Test `YfinanceProvider` end-to-end với data thật (mock đã có, live chưa chạy)
- [ ] Frontend: migrate label "VND" cứng ở `add-position-form`/`watchlist-manager`/`positions-table` (portfolio đa tiền tệ + FX — Phase 3+)
- [ ] **Build** `MoomooProvider` (stub 1 dòng) — cần OpenD gateway local. Không chặn Phase 3 (yfinance đủ EOD)

---

## Open issues / debt

- 32 file modified + nhiều file mới (`PROJECT_CONTEXT.md`, `_morning_feed_loader.py`, ...) chưa commit kể từ commit `8a1405a`. **Nên commit baseline trước khi bắt đầu Phase 2.0 refactor.**
- vnstock 4.x deprecation: `Vnstock().stock()` → `vnstock.api.quote.Quote`. Hiện vẫn chạy nhưng warn mỗi request.
- 6 ingestion errors trong `ingestion_log` từ session backfill cũ (mã delisted) — chưa cleanup.
- `indicator_daily` (4,420 rows test) + `signal_daily` (2 rows test) — sẽ drop khi Phase 2.0 refactor.
- `market_config` cần re-seed thêm `scoring_variant` + `liquidity_threshold` (làm trong Phase 2.0).