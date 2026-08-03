# StockLens — Frontend brief

> Steering chung: [AGENTS.md](AGENTS.md) · Task state: [TASKS.md](TASKS.md)
> File này là **source of truth cho frontend**. Mọi quyết định UI/UX/component ghi vào đây.
> Backend contract chỉ ĐỌC từ `AGENTS.md`, KHÔNG tự định nghĩa lại schema.

---

## 0. Nguyên tắc bất di bất dịch

1. **Frontend KHÔNG chứa business logic.** Không tính điểm, không recompute indicator, không
   quyết định BUY/WATCH/AVOID. Toàn bộ đã có trong `signal_daily` / `indicator_daily`. FE chỉ
   render và format. Thấy mình sắp viết `if (rsi > 60)` → dừng, sai chỗ.
2. **Không gọi DuckDB trực tiếp.** Mọi data qua FastAPI endpoint. Repository pattern ở backend
   là ranh giới cứng.
3. **Ưu tiên UI theo đúng thứ tự**: clean & focused → mobile-friendly → visual-heavy →
   information density. Khi mâu thuẫn, cái đứng trước thắng.
4. **Server Component mặc định.** `'use client'` chỉ khi thật sự cần state/event.
5. **Doc-first.** Component mới hoặc pattern mới → ghi vào file này trước khi code.

---

## 1. Stack

| Layer | Choice |
|---|---|
| Framework | Next.js 15 (App Router) |
| Language | TypeScript strict |
| Styling | Tailwind CSS |
| Components | shadcn/ui — base color `zinc` |
| Icons | `lucide-react` |
| Charts | `lightweight-charts` (candlestick) · `recharts` (bar/line phụ trợ) |
| Fetching | Server Component `fetch` + `react-query` cho client-side refetch |
| Fonts | Inter (UI) · JetBrains Mono (mọi con số) |

Backend: FastAPI tại `http://localhost:8000`, base path `/api`.

---

## 2. Design tokens

**Font.** Inter cho chữ, JetBrains Mono cho **mọi số liệu không có ngoại lệ** — giá, điểm, %,
ticker, ngày. Số phải `tabular-nums` để cột không nhảy khi refresh.

**Màu.** Zinc scale làm nền. Semantic:

```
positive  green-600  / dark: green-400
negative  red-600    / dark: red-400
warning   amber-600  / dark: amber-400   → WATCH, cảnh báo holding period
accent    blue-600   / dark: blue-400    → link, focus ring
```

**Cấm tuyệt đối**: gradient, glow, glassmorphism, số nhảy animation, sparkline nhiều màu,
emoji, mọi thứ gợi app trading tiêu dùng. Đây là công cụ phân tích, không phải app cá cược.
Border `1px`, radius `8px` (card `12px`), shadow chỉ dùng cho popover/dialog.

**Dark mode bắt buộc**, mặc định theo hệ điều hành, có toggle.

**Quy ước hiển thị số:**
- Giá VN: `118.400` (dấu chấm phân nhóm nghìn, không thập phân)
- Phần trăm: `+1,72%` / `−3,28%` (dấu phẩy thập phân, dấu trừ thật `−` không phải hyphen)
- Giá trị lớn: `412 tỷ`, `380 triệu` — không bao giờ hiện `412000000000`
- Điểm: số nguyên
- Null/thiếu data: `—` (em dash), KHÔNG hiện `0` hay `N/A`

> **⚠️ NỢ KỸ THUẬT — formatter chưa phân biệt tiền tệ.** `lib/format.ts` hiện áp quy ước VN
> (dấu chấm phân nhóm nghìn, hậu tố `nghìn`/`triệu`/`tỷ`) cho **mọi** giá trị tiền, bất kể
> `market`. Đúng khi danh mục chỉ có VN — **sai ngay khi mở US/HK/SG/JP**: `5.000` USD sẽ đọc
> thành 5 nghìn VND, và `tỷ` là đơn vị vô nghĩa với USD.
>
> Hiện chưa im lặng sai: `GET /api/portfolio` trả `warnings[]` cảnh báo khi danh mục trộn nhiều
> thị trường và FE có render. Nhưng trước khi backfill Phase 3 (US/HK/SG), phải làm:
> - formatter nhận `market` (hoặc currency code) → chọn locale + ký hiệu + hậu tố đúng
> - quyết định có quy đổi về 1 base currency hay hiển thị tách theo từng thị trường
>   (**quy đổi cần tỷ giá — backend phải cấp, FE tuyệt đối không tự bịa tỷ giá**)
>
> Ai mở màn hình đa thị trường mà chưa xử lý mục này thì dừng lại làm trước.

---

## 3. Bảy màn hình

| # | Route | Mục đích | Ưu tiên |
|---|---|---|---|
| 1 | `/` | Today / Morning feed — danh sách tín hiệu hôm nay | 2 |
| 2 | `/stock/[ticker]` | Stock detail — 4 tab | 3 |
| 3 | `/watchlist` | Watchlist | 5 |
| 4 | `/portfolio` | Portfolio — core/sleeve | **1** |
| 5 | `/backtest` | Backtest / validation results | 6 |
| 6 | `/ask` | Q&A chat | 7 |
| 7 | `/settings` | Settings | 4 |

Portfolio là màn quan trọng nhất — build trước.

---

## 4. Stock detail — spec chi tiết

Reference visual: `docs/mockups/stock_detail_mockup.html` (mở bằng trình duyệt để xem
layout, spacing, hai state, popover glossary).

### 4.1 Ba tầng diễn giải — tách bạch tuyệt đối

Đây là kiến trúc cốt lõi của màn này. Gộp ba tầng làm một là lỗi thiết kế nghiêm trọng.

**Tầng 1 — Glossary tĩnh.** "RSI là gì" là kiến thức bất biến, không đổi theo mã hay theo ngày.
Nội dung nằm ở `docs/indicators/<column>.md`, ~50 file viết tay một lần, import lúc build.
**TUYỆT ĐỐI KHÔNG gọi LLM cho tầng này** — tốn tiền, chậm, và mỗi lần ra câu chữ khác nhau.
UI: click vào tên chỉ báo → popover.

**Tầng 2 — Score attribution.** Đọc `signal_daily.score_components` (JSON đã có sẵn trong DB,
hiện chưa UI nào đọc — đây là feature giá trị nhất đang bị bỏ phí). Render checklist 8 component.

**Tầng 3 — LLM contextual.** `explainer.py` sinh 3–5 câu tiếng Việt về mã này hôm nay, cache vào
`signal_daily.llm_explanation` theo `(ticker, date)`. **Một mã một ngày gọi đúng một lần.**
FE chỉ đọc cột đã cache. Nếu cột null → hiện nút "Tạo giải thích", không tự động gọi.

### 4.2 Thứ tự thông tin (progressive disclosure)

```
┌─ Header: ticker · tên · sàn · ngành · giá · %thay đổi · ngày
│  bên phải: pill recommendation · composite score · percentile
├─ 3 stat: swing (w 0,40) · position (w 0,60) · bucket phù hợp (core/sleeve)
├─ Banner filter: xanh "qua 6 filter" HOẶC đỏ liệt kê filter fail + số liệu + ngưỡng
├─ ★ Attribution checklist — 8 dòng, MỞ SẴN, đây là trung tâm màn hình
├─ LLM explanation (cached)
├─ 6 nhóm chỉ số — COLLAPSED sẵn, mỗi nhóm có 1 giá trị đại diện ở header
└─ Footer: percentile cross-sectional
```

**KHÔNG đổ 59 cột ra một trang.** Verdict + attribution trả lời 80% câu hỏi; phần còn lại chỉ
mở khi người dùng chủ động đào.

### 4.3 Attribution checklist — chi tiết

Mỗi dòng: `[icon] [tên component] [lane] ... [giá trị thực · ngưỡng] [+25 / 0]`

Ba trạng thái, **phân biệt màu bắt buộc**:

| State | Icon | Màu | Nghĩa | Ví dụ |
|---|---|---|---|---|
| `pass` | check | xanh | Đạt | `54,2 ∈ [40–60]` → `+25` |
| `fail` | x | **đỏ** | Không đạt ngưỡng — đây là điểm yếu | `18,3 · cần > 25` |
| `miss` | minus | **xám** | Event không xảy ra hôm nay — KHÔNG phải điểm yếu | `không có event phiên này` |

Phân biệt `fail` vs `miss` là bắt buộc. MACD cross không xảy ra ≠ ADX yếu. Gộp hai cái thành
"màu đỏ" là hiểu sai bản chất event-vs-state flag mà backend đã cố tình tách.

Cột giá trị **luôn kèm ngưỡng cần đạt**. `ADX 18,3` một mình vô nghĩa; `18,3 · cần > 25` mới là
phân tích.

Tên component là nút bấm được → mở glossary popover.

### 4.4 State bị hard filter loại

Đây là state gặp ~70% thời gian (632/880 mã fail liquidity trong lần chạy thật). Nếu chỉ hiện
"composite = 0" thì vô dụng và gây hoang mang.

- Banner đỏ liệt kê **từng filter fail** kèm giá trị thực và ngưỡng
- Checklist bên dưới vẫn render nhưng `opacity-40`
- Header đổi từ "Vì sao 55 điểm" → "Nếu không bị lọc thì mã này chấm thế nào"
- Bucket hiện "Không phù hợp"

Data: `score_components.filter_failures` là mảng đã có sẵn.

### 4.5 Percentile cross-sectional

Số tuyệt đối không nói lên gì nếu không biết vị trí so với thị trường. Hiện `p22`, `p94` cạnh
các chỉ số chính (volatility, liquidity, drawdown, RS rank). Backend tính bằng `PERCENT_RANK`
giống hệt `update_rs_ranks`, FE chỉ render.

### 4.6 Bốn tab

`Overview` (mọi thứ trên) · `Chart` (candlestick + overlay EMA/BB + volume, dùng
`close` raw cho chart, `adj_close` cho indicator) · `Indicators` (bảng đầy đủ + chuỗi lịch sử) ·
`News`.

---

## 5. Portfolio — core/sleeve

Đọc kỹ decision "Core/Sleeve split (logic-only)" trong `AGENTS.md` trước khi code.

Vì đây là logic-only (không có sub-account moomoo), **phần mềm phải nói to sự thật** — đó là
compensating control thay cho bức tường vật lý không tồn tại.

**Bắt buộc có:**

1. **Hai dòng P&L tách rời.** Core P&L và sleeve P&L luôn hiện riêng. **Không bao giờ** chỉ hiện
   tổng tài khoản — che mất cảnh core đang gánh cho sleeve thua là con đường nhanh nhất tới
   sleeve creep.
2. **Cap live.** `sleeve_MV / total_MV` hiện thường trực cạnh ngưỡng 10% (trần cứng 15%). Vượt →
   cảnh báo đỏ nổi bật. FE không chặn được (moomoo mới là chỗ khớp lệnh) nhưng phải làm cho việc
   vượt cap *không êm*.
3. **Entitlement check.** Nếu `sleeve_cost_basis > sleeve_entitlement` → cờ đỏ "đã bơm vốn core
   sang sleeve". Đây là lúc luật nạp bất đối xứng bị phá.

   > **Cap và entitlement là hai thước đo khác nhau, cố ý dùng hai mẫu số khác nhau:**
   > **cap** đo *exposure* → mẫu số là **`sleeve_MV`** (sleeve phình vì lãi vẫn là exposure thật).
   > **entitlement** đo *funding* → mẫu số là **`sleeve_cost_basis`** (vốn thực sự deploy vào
   > position sleeve đang mở). Dùng MV cho entitlement sẽ báo breach oan mỗi khi sleeve lãi —
   > lãi chưa chốt không phải là tiền được cấp thêm.
   >
   > `entitlement_breach` **do backend tính sẵn** và trả trong `GET /api/portfolio`. FE render
   > boolean đó, KHÔNG tự so lại (§0.1).
   >
   > Công thức entitlement (quyết định 2026-07-31, hướng (a)):
   > ```text
   > sleeve_entitlement = SUM(sleeve_capital_ledger.amount)              -- vốn ngoại sinh
   >                    + realized_pnl(position sleeve status='closed')  -- tính on-the-fly
   > ```
   > Ledger chỉ còn 2 `event_type`: `alloc`, `external_deposit`. `sleeve_realized_pnl` **không
   > còn** là event_type — nó suy ra được từ `portfolio_position`, ghi thêm vào ledger là
   > double-source, hai nguồn lệch nhau lúc nào không biết. Chi tiết: AGENTS.md decision table.
4. **Holding-period alarm cho sleeve.** Sleeve là swing 1–4 tuần. Quá 40 ngày chưa thoát →
   cảnh báo "đây là bag, không phải swing nữa". Đây là sleeve creep ở cấp một vị thế.

   > **Ngưỡng nằm ở BACKEND, không phải FE** (chốt 2026-08-03). `SLEEVE_HOLDING_ALARM_DAYS = 40`
   > trong [app/core/constants.py](app/core/constants.py); `GET /api/portfolio` trả sẵn
   > `holding_period_alarm: bool` cho từng position (điều kiện: `bucket='sleeve'` **và** position
   > đang mở **và** `holding_days > 40`). FE chỉ render cờ đó — **không** tự so `holding_days > 40`.
   >
   > Lý do: ngưỡng nghiệp vụ để 2 nơi là double-source, y hệt vụ `sleeve_realized_pnl` ở mục 3.
   > Sửa ngưỡng ở backend mà FE vẫn giữ số cũ thì màn hình nói dối mà không ai biết.
5. **Reclassification log.** Đổi bucket sleeve→core phải nhập lý do và hiện thành log có ngày.
   Mục đích không phải chặn — mà để người dùng *nhìn thấy pattern né stop của chính mình*.

**Theo dõi khác nhau cho hai bucket:**
- Core → state machine score-drift: `thesis-intact` / `warning` / `alert` (so score-at-purchase
  vs current score)
- Sleeve → **KHÔNG dùng score-drift** (sai category — sleeve là momentum/discretion, chấm bằng
  defensive scorer là vô nghĩa). Dùng: khoảng cách tới stop + holding-period alarm.

---

## 6. Component contract

Đặt tại `components/stocklens/`, tất cả nhận data đã format từ server, không tự fetch:

```
ScoreBadge          composite + recommendation → pill + số — CHƯA build (attribution/scorer
                    v2 đang redesign, xem AttributionPlaceholder bên dưới)
AttributionRow      1 component: state/tên/lane/giá trị/ngưỡng/điểm — CHƯA build, lý do như trên
AttributionList     8 rows + tổng — CHƯA build, lý do như trên
FilterBanner        pass (xanh) | fail (đỏ + danh sách) — CHƯA build
AttributionPlaceholder  placeholder tạm thời thay ScoreBadge/AttributionList/FilterBanner —
                    1 dòng chữ mờ "Attribution — chờ scorer v2", không đọc `score_components`
IndicatorGroup      collapsible (`<details>/<summary>`, không cần JS), header có giá trị đại
                    diện — nhận 1 nhóm từ `lib/stock/indicator-groups.ts` + raw `indicators` dict
IndicatorCell       nhãn (nút mở GlossaryPopover) + giá trị đã format + percentile (nếu có)
GlossaryPopover     `'use client'` — chỉ phần trigger/portal; đọc `docs/indicators/*.md` được
                    `lib/glossary.ts` (server-only, `node:fs`) resolve sẵn rồi truyền vào qua
                    props. File thiếu → "Chưa có giải thích cho chỉ báo này", không crash.
                    Đóng bằng Esc/click-outside miễn phí từ Radix Popover.
RecommendationPill  BUY → positive, WATCH → warning, còn lại (kể cả null) → pill trung tính —
                    CỐ Ý không có style AVOID riêng. Dùng chung Today + Stock Detail header.
SignalCard          1 card tín hiệu Today — ticker/tên/giá tại `price_date`/composite/pill,
                    cả card là `<Link>` tới `/stock/[ticker]`
StockHeader         header Stock Detail — hiện 2 mốc `as_of` TÁCH BIỆT (giá vs chỉ báo, có
                    thể lệch ~2 tháng), pill/composite đọc từ `/signal` (null → "—", không bịa AVOID)
PriceChart          `'use client'` (chart canvas không SSR được) — candlestick + volume,
                    lightweight-charts v5 (`chart.addSeries(CandlestickSeries/HistogramSeries, ...)`),
                    dùng `open/high/low/close` RAW từ `/prices`, KHÔNG dùng `adj_close`. Nhận
                    `bars` đã fetch server-side qua props — biên client thu nhỏ tối đa.
BucketBadge         core | sleeve — nhận `bucket: string` ở boundary (không tin type `Bucket`
                    tĩnh của caller), tự check lại bằng `isKnownBucket()` (`lib/portfolio/bucket.ts`),
                    giá trị lạ → `—` chứ không in raw string. `PortfolioPosition.bucket` giờ
                    là union `Bucket` (fix 2026-08-03) nhưng union bị erase lúc runtime — đây là
                    lớp phòng thủ thật, không phải chỉ dựa vào type.
PnLSplit            2 dòng core/sleeve, không bao giờ chỉ hiện tổng gộp — nhận
                    `PortfolioBucketSummary | undefined` cho từng bucket (map có thể thiếu key)
CapMeter            sleeve % vs cap 10%/15%, đỏ khi vượt — nhận `capPct` + `capStatus`
                    (server-computed, KHÔNG tự suy ra ok/warn/breach từ capPct)
EntitlementPanel    entitlement/headroom/breach + breakdown `entitlement_sources` — nhận
                    `PortfolioSleeveSummary`, render `entitlement_breach` boolean, không tự so lại
MigrationBanner     banner khi `schema_status.migration_pending` — render `schema_status.notes`
                    nguyên văn từ backend, không tự diễn giải thêm
PositionsTable      bảng vị thế đầy đủ — `<table>` overflow-x-auto ở `md+`, stack card dưới `md`
HoldingPeriodAlarm  cảnh báo "bag, không phải swing nữa" — nhận thẳng `holding_period_alarm:
                    boolean` từ `GET /api/portfolio` (server-computed) và render, KHÔNG tự so
                    `holding_days > 40`. Ngưỡng `SLEEVE_HOLDING_ALARM_DAYS = 40` nằm ở
                    `app/core/constants.py` (backend), không còn hằng số nào ở FE nữa.
```

`WarningsBanner` (render `warnings: string[]`) và `ErrorState`/`EmptyState` dùng chung nằm ở
`components/shared/`, không phải `components/stocklens/` — chúng không gắn với type nghiệp vụ
nào (Portfolio, Stock...), chỉ nhận string/props generic nên không thuộc component contract này.

`lib/stock/indicator-groups.ts` — config 6 nhóm (Xu hướng/Động lượng/Biến động/Khối lượng/
Sức mạnh tương đối/Rủi ro & chất lượng), khớp nhóm cột trong
`app/storage/repositories/indicator_repo.py` (Returns+RS gộp 1 nhóm, Dividend gộp vào Risk vì
chỉ 3 cột và chỉ áp dụng variant `income`). Đây là config hiển thị (nhãn, chọn formatter nào)
— không phải business logic.

Giá trị `null` → `—`. Loading → skeleton, không spinner. Empty state → nói việc cần làm, không
xin lỗi.

---

## 7. API endpoints cần (nếu chưa có, báo trước khi tự tạo)

```
✅ GET /api/signals/today?market=VN&rec=BUY,WATCH&date=
✅ GET /api/stock/{ticker}                    → symbol + giá mới nhất (404 nếu không có mã)
✅ GET /api/stock/{ticker}/signal?date=       → signal_daily + score_components
✅ GET /api/stock/{ticker}/indicators?date=   → indicator_daily 1 row + percentile
✅ GET /api/stock/{ticker}/prices?from=&to=   → OHLCV cho chart
✅ GET /api/portfolio                         → positions + bucket + P&L split + cap + entitlement
✅ POST /api/portfolio/positions              → mở vị thế mới (giá VND THẬT), trả lại snapshot đầy đủ
✅ GET /api/symbols?q=&market=&limit=         → tìm mã cho ô đổi ticker (metadata, KHÔNG kèm giá)
✅ GET /api/backtest/runs?market=&strategy=   → run A/B (params đã bóc, bỏ `tickers`)
✅ GET /api/backtest/runs/{id}                → 1 run đầy đủ + equity_curve
✅ GET /api/watchlist?market=&suggestions=    → items (user chọn) + suggestions (cohort BUY/WATCH) — HAI mảng riêng
✅ POST /api/watchlist                        → thêm mã (idempotent theo ticker)
✅ DELETE /api/watchlist/{ticker}             → bỏ theo dõi
⬜ Q&A                                        → CHƯA CÓ SPEC ENDPOINT
```

**Endpoint GHI dùng connection riêng** (`get_db_write`, read_only=False) chứ không nâng cả
serving layer lên read-write: DuckDB single-writer, mọi request đọc mà giữ write-lock sẽ chặn
script sync/indicator chạy nền. Khi script đang giữ lock → 503 kèm thông báo tiếng Việt.

**Tiền trong body POST là VND THẬT** (68000), không phải nghìn-VND (68) — khớp `portfolio_position`
và `watchlist.target_price`. Convention nghìn-VND chỉ tồn tại trong `price_daily` + `indicator_daily`.

**Validate nằm ở service, không ở route** (`portfolio_service` / `watchlist_service`) để API, script
CLI và UI dùng chung một luật. FE hiện thẳng `detail` tiếng Việt của backend, không tự chế thông báo.

**Quy ước chung của mọi endpoint có tham số ngày:** thiếu `date`, hoặc `date` không có dữ liệu,
thì backend **lùi về phiên gần nhất** và trả kèm `as_of` (ngày thực dùng) + `requested_date`
(ngày caller hỏi) + `warnings[]`. FE **phải hiện `as_of`** — không được ngầm hiểu là hôm nay.

**`/api/signals/today` trả kèm giá** (thêm 2026-08-03): `close`, `prev_close`, `change_pct`,
`price_date`. Giá gắn với **chính `signal_date`**, KHÔNG phải giá mới nhất — card mô tả phiên đó,
trộn giá hôm nay vào điểm của phiên cũ là đọc sai. FE phải ghi nhãn rõ để người dùng không tưởng
đây là giá realtime.

> **Cảnh báo lệch ngày `as_of`:** `price_daily` chạy tới 2026-07-16 nhưng `indicator_daily` đang
> **freeze @2026-05-07**. Nên `/stock/{ticker}` (giá) và `/stock/{ticker}/indicators` trả hai
> `as_of` **khác nhau ~2 tháng**. Màn stock detail phải hiện **cả hai mốc, ghi rõ mốc nào của cái
> gì** — gộp làm một là nói với người dùng rằng chỉ báo được tính trên giá hôm nay, điều đó sai.

FE **không** được tự thêm logic bù cho endpoint thiếu. Thiếu → dừng, báo, chờ backend.

---

## 8. Chất lượng tối thiểu

- Responsive tới 375px. Bảng chỉ số chuyển thành stack trên mobile.
- Keyboard focus nhìn thấy được; popover đóng bằng `Esc`.
- `prefers-reduced-motion` được tôn trọng.
- Không layout shift khi số refresh (tabular-nums + width cố định cho cột số).
- Copy: sentence case, tiếng Việt cho user-facing, không dấu chấm than, không "vui lòng".
  Lỗi nói rõ chuyện gì xảy ra và làm gì tiếp, không xin lỗi.

---

## 9. Guardrail khi build

- **Không** `git commit` trừ khi được yêu cầu rõ ràng.
- **Không** đụng `app/` (backend Python), `scripts/`, `app/storage/schema.py`.
- Component mới → cập nhật mục 6 của file này trong cùng lần chạy.
- Xong một màn hình thì **dừng để review**, đừng build liền bảy màn.
