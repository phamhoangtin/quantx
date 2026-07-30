# StockLens — Bối cảnh A/B testing cho scorer (brief cho claude.ai)

> Tài liệu tự chứa để dán vào claude.ai nhờ phân tích & lên kế hoạch lại việc validate scorer.
> Đọc giả không có repo — mọi thứ cần thiết nằm trong file này.

---

## 0. Câu hỏi cốt lõi cần trả lời

**"Bộ điểm (composite_score) do hệ thống chấm có thật sự dự báo được cổ phiếu nào sẽ tăng/giảm trong 1-3 tháng tới không?"**

Nếu có → dùng để lọc BUY/WATCH mỗi sáng. Nếu không → scorer chỉ là noise, cần thiết kế lại.
Lần validate đầu (mô tả bên dưới) **chưa trả lời được** vì thiết kế test có nhiều lỗ hổng. Cần
lên kế hoạch lại: **đo cái gì, trên tham số nào, benchmark ra sao, bao nhiêu mẫu.**

---

## 1. Sản phẩm & tín hiệu

StockLens: app phân tích cổ phiếu cá nhân, sinh tín hiệu mua hằng ngày cho thị trường Việt Nam
(HOSE/HNX/UPCOM, ~1,540 mã) + dự kiến mở rộng global. Tín hiệu **rule-based, deterministic**
(KHÔNG ML, KHÔNG dùng LLM cho signal — LLM chỉ giải thích). Dữ liệu giá EOD, dùng `adj_close`
(đã điều chỉnh cổ tức) cho mọi indicator.

Mỗi mã mỗi ngày được chấm 3 điểm: `swing_score` (ngắn hạn 1-4 tuần), `position_score`
(1-3 tháng), `composite_score` (tổng hợp) → phân loại **BUY / WATCH / AVOID**.

---

## 2. Phương pháp scoring (chi tiết — đây là thứ đang được validate)

### 2.1 Hard filters (áp TRƯỚC scoring — loại thẳng khỏi BUY/WATCH)

Mã bị loại (composite ép = 0, recommendation = AVOID) nếu **bất kỳ** điều kiện đúng:
1. `avg_value_20d < liquidity_threshold` (VN = 2 tỷ VND/ngày)
2. `data_quality_flag = TRUE`
3. `distance_52w_high < −40%` **AND** `close < ema_200` (severe downtrend)
4. `current_drawdown < −50%`
5. `volatility_60d > 80%` (annualized)
6. `abnormal_return_flag AND abnormal_volume_flag` (cùng ngày)

### 2.2 Swing score — 4 điều kiện binary × 25 điểm (0-100)
| Component | Điều kiện |
|---|---|
| RSI pullback | `rsi_14 ∈ [40, 60]` |
| MACD hist cross | `macd_hist_t > 0 AND macd_hist_{t-1} ≤ 0` (event) |
| Stoch oversold cross | `stoch_k > stoch_d` cross-up VÀ `min(stoch_k, 3 ngày) < 20` |
| Close > EMA20 | `close > ema_20` |

### 2.3 Position score — 4 binary × 25 điểm, branch theo market
**VN (`variant='income'`):** EMA alignment (`ema20>ema50>ema200`) + `adx_14>25` + `rs_score_6m>0` + `yield_vs_rfr>0`
**Global (`variant='growth'`):** EMA alignment + `adx_14>25` + (`rs_score_6m>0 AND rs_rank_6m≥70`) + (`vol_60d<60% AND distance_52w_high>−25%`)

### 2.4 Tổng hợp & ngưỡng
```
composite = 0.40 * swing + 0.60 * position    (nếu qua hard filter; ngược lại = 0)
composite ≥ 70 → BUY   |   ≥ 50 → WATCH   |   < 50 → AVOID
```
`rs_score_6m = return_6m − benchmark_return_6m` (benchmark = VNINDEX). `rs_rank_6m` = percentile
cross-sectional 0-100.

**Điểm mấu chốt về phân phối điểm**: vì swing/position đều là binary 4×25, composite chỉ nhận
các giá trị rời rạc {0, 10, 15, 20, 25, ..., 100}. Trên thực tế (xem §4) **hầu hết mã = 0**
(do hard filter), số qua filter có điểm thấp, **không mã nào đạt 70 (BUY)** trong ngày test.

---

## 3. Hạ tầng validation đã build (vectorbt)

- **Freeze rule (chống look-ahead)**: sinh & đóng băng signals tại as-of date TRƯỚC, rồi mới nạp
  giá forward (sau as-of) làm ground-truth. Indicator KHÔNG được tính vượt as-of.
- **Engine**: vectorbt `Portfolio.from_orders`, rổ **equal-weight buy-and-hold**, giữ H phiên.
- **4 "arm" (kiểu so sánh)**:
  - (a) `cohort_vs_bench`: rổ BUY∪WATCH vs VNINDEX
  - (b) `buy_vs_avoid`: rổ BUY vs rổ AVOID
  - (c) `score_decile`: chia universe theo composite thành 10 bậc → return có tăng theo điểm?
  - (d) `config_variant`: đổi trọng số `(w_swing, w_position)` in-memory → cohort thay thế
- **3 horizon**: 10 / 21 / 46 phiên (≈ 2 tuần / 1 tháng / toàn holdout)
- **2 mức phí**: 0 bps (edge thuần) và 35 bps (round-trip VN)
- **Metric**: mean/median forward return, win-rate (% mã dương), hit-rate (% mã > benchmark),
  Sharpe/Sortino/MaxDD (thứ yếu vì window ngắn), excess return vs benchmark.

---

## 4. Thí nghiệm đã chạy & kết quả

**Setup**: as-of = **2026-05-07** (1 ngày duy nhất). Holdout = 05-08 → 07-14 (~46-48 phiên).
Universe chấm điểm: **880 mã** (số mã có đủ dữ liệu tại đúng ngày 05-07).
Phân loại: **854 AVOID, 26 WATCH, 0 BUY**.
Bối cảnh thị trường: **VNINDEX GIẢM** trong holdout (−0.63% ở H10 → −4.23% ở H46).

### Bảng kết quả (H46, phí 0)
| Arm | mean fwd% | excess vs VNINDEX | Ghi chú |
|---|---|---|---|
| (a) 26 WATCH vs bench | −3.71 | +0.51 | H10/H21 TỆ HƠN index (excess −2.06 / −0.90); chỉ hoà ở H46 |
| (b) 842 AVOID vs bench | −2.03 | +2.19 | AVOID rơi ÍT hơn index — **nghi là artifact weighting** |
| (c) score_decile | — | top−bottom = **−1.97%**, **monotonic = FALSE** | điểm cao KHÔNG → return cao |
| (d) variant 0.5/0.5 | −2.73 | +1.50 | alt cohort 94-98 mã, excess dương nhưng vẫn âm tuyệt đối |

### Bảng decile (H46) — hé lộ vấn đề gốc
| decile | n | mean_composite | mean_fwd_ret% |
|---|---|---|---|
| 0 | 88 | 0.0 | −1.69 |
| 1 | 88 | 0.0 | −2.94 |
| 2 | 88 | 0.0 | −2.94 |
| 3 | 88 | 0.0 | −1.96 |
| 4 | 88 | 0.0 | −3.58 |
| 5 | 88 | 0.0 | **+3.20** |
| 6 | 88 | 0.0 | −1.07 |
| 7 | 88 | 1.36 | −2.86 |
| 8 | 88 | 15.6 | −3.36 |
| 9 (cao nhất) | 88 | 40.8 | −3.65 |

**Đọc bảng này**: 7/10 decile có `composite = 0` → việc "chia 10 bậc theo điểm" thực chất chỉ
đang chia ngẫu nhiên nhóm điểm-0. Gradient điểm thật chỉ tồn tại ở decile 7-9 (1.4 → 40.8),
và ngay cả nhóm điểm cao nhất (40.8) cũng return −3.65% (kém hơn cả nhóm điểm 0). **Decile cao
nhất KHÔNG bao giờ chạm ngưỡng BUY (70).**

---

## 5. Vấn đề của thiết kế test hiện tại (tại sao chưa kết luận được)

1. **n = 1 as-of date.** 1 ngày + 1 cửa sổ 2 tháng = 1 quan sát. Không có phân phối, không có ý
   nghĩa thống kê. Kết quả có thể chỉ do đúng/sai 1 giai đoạn thị trường cụ thể (VNINDEX đang giảm).
2. **0 BUY.** Arm chính (BUY signal) không có mẫu để test. Chỉ test được WATCH (tier yếu nhất).
   Ngưỡng BUY=70 gần như không đạt được với thang điểm binary 4×25 hiện tại.
3. **Benchmark không công bằng.** Cohort equal-weight so với VNINDEX cap-weight. Kết quả arm (b)
   "AVOID thắng index" nhiều khả năng chỉ là artifact: index bị chi phối bởi vài large-cap giảm
   mạnh, còn rổ equal-weight 842 mã nhỏ giảm ít hơn — KHÔNG phải scorer giỏi.
4. **Decile bị hard filter nuốt chửng.** 70%+ universe có composite=0 (fail liquidity/downtrend).
   Việc chia decile trên toàn universe = chia nhóm zeros. Gradient điểm thật (nhóm pass-filter)
   quá nhỏ và quá ít mã để đo.
5. **Thang điểm rời rạc & dồn cục.** composite chỉ nhận vài giá trị rời rạc, phần lớn dồn ở 0 và
   các mức thấp → khó tính rank correlation liên tục, khó tách top/bottom.

---

## 6. Các tham số / lựa chọn cần đánh giá lại (menu để claude.ai phân tích)

### A. Tham số THIẾT KẾ TEST (cách đo)
- **Số as-of date & tần suất**: 1 → nhiều (rolling). Mỗi tuần? mỗi tháng? Khoảng thời gian nào
  (cần đủ cả bull & bear regime)? Bao nhiêu date thì đủ significance?
- **Benchmark**: VNINDEX cap-weight vs **equal-weight toàn universe** vs sector-neutral vs
  risk-free. Cái nào tách được "skill" khỏi "weighting/size effect"?
- **Weighting rổ**: equal-weight vs score-weighted vs liquidity-weighted vs cap-weight.
- **Horizon**: 10/21/46 có khớp mục tiêu tín hiệu (swing 1-4 tuần, position 1-3 tháng)? Có nên
  thêm 63 (3 tháng) / 5 (1 tuần)?
- **Universe cho decile**: toàn bộ vs **chỉ nhóm pass hard-filter** (loại nhiễu composite=0).
- **Rebalance**: single buy-hold vs rebalance định kỳ.
- **Phí/slippage**: 0 / 35bps đã hợp lý? VN có thêm thuế bán 0.1%.

### B. Metric ĐÁNH GIÁ (thống kê nào đáng tin hơn decile)
- **Information Coefficient (IC)**: Spearman rank-corr giữa score và forward return, tính mỗi
  as-of date → phân phối IC (mean, t-stat, % dương). Chuẩn ngành cho continuous signal.
- **Quantile spread** chỉ trên nhóm pass-filter.
- **Hit-rate & batting average** qua nhiều date.
- **Regime-conditional**: tách kết quả theo VNINDEX tăng/giảm.
- **Long-short**: return(top) − return(bottom) qua nhiều date.

### C. Tham số SCORER (thứ thực sự muốn tune — sau khi có cách đo tin cậy)
- Trọng số `swing_weight / position_weight` (hiện 0.40/0.60).
- Ngưỡng `BUY=70 / WATCH=50` — có quá cao khiến 0 BUY?
- Thang điểm binary 4×25 vs graduated (đang cố ý giữ binary cho dễ debug — có nên đổi?).
- Ngưỡng từng component (RSI band 40-60, ADX>25, rs_rank≥70…).
- Ngưỡng hard filter (liquidity 2 tỷ, vol 80%, drawdown 50%…) — có quá gắt, loại 70% universe?
- Variant income vs growth cho VN.

---

## 7. Câu hỏi cụ thể nhờ claude.ai giúp

1. Với thang điểm rời rạc + 70% universe bị filter về 0, **metric nào** (IC? quantile? long-short?)
   là đúng đắn để đo sức mạnh dự báo? Decile có phải lựa chọn sai không?
2. Thiết kế **multi-date rolling** tối thiểu: cần bao nhiêu as-of date, cách nhau bao lâu, trải
   giai đoạn nào để có kết luận đáng tin (tránh over-fit vào 1 regime)?
3. Làm sao **tách "skill" khỏi "size/weighting artifact"** (vấn đề #3, #4)? Benchmark & weighting
   nào công bằng cho một scorer chủ yếu ra mã small/mid-cap?
4. Vấn đề **0 BUY**: nên hạ ngưỡng, đổi thang điểm, hay chấp nhận và chỉ đánh giá dạng continuous
   (bỏ nhãn BUY/WATCH, đo trực tiếp score→return)?
5. Thứ tự ưu tiên: nên **sửa cách đo trước** (metric + multi-date + fair benchmark) rồi mới tune
   scorer, hay song song? Roadmap tối giản để đi từ "không biết scorer tốt/xấu" → "có bằng chứng".

---

## 8. Ràng buộc dữ liệu (để đề xuất khả thi)

- **Dữ liệu có**: giá EOD OHLCV (raw + adj_close) từ 2008 → hiện tại cho ~1,540 mã VN + VNINDEX.
  Volume đầy đủ. ~50 cột indicator/mã/ngày đã tính sẵn trong DB (`indicator_daily`), gồm returns
  1w-1y, RS, volatility, drawdown, v.v.
- **Có thể sinh signal cho BẤT KỲ ngày lịch sử nào** (pipeline deterministic, chỉ cần chạy lại
  scoring với `--date`). → multi-date rolling hoàn toàn khả thi mà không cần data mới.
- **Chi phí tính**: mỗi as-of date = 1 lần scoring (~vài giây/toàn universe) + đọc giá forward
  (đã có sẵn trong DB nếu ngày < hôm nay). Rolling 24 tháng ≈ 24 date → rẻ.
- DB: DuckDB embedded. Backtest engine: vectorbt (đã chạy được). Metric tính bằng pandas/numpy.
- **Giới hạn**: hiện chỉ có VN. Global (US/HK/SG/JP) chưa có data. Không intraday. Không ML.

---

## 9. Tóm tắt 1 dòng cho claude.ai

*"Có infra vectorbt để validate 1 rule-based scorer VN out-of-sample; lần chạy đầu (1 ngày,
equal-weight vs VNINDEX cap-weight, decile trên toàn universe) cho thấy không có sức dự báo
monotonic NHƯNG thiết kế test có 5 lỗ hổng lớn. Cần thiết kế lại: metric (IC?), multi-date
rolling, fair benchmark, xử lý 0-BUY & 70% universe bị filter. Data lịch sử đầy đủ, sinh signal
mọi ngày được. Hãy đề xuất phương án đo đáng tin + roadmap tối giản."*

---

## 10. Phụ lục — Metadata thực tế trong DB (DuckDB embedded)

> Nguồn gốc trong repo: schema DDL đầy đủ ở `app/storage/schema.py`; mô tả ý nghĩa cột +
> logic scoring ở `AGENTS.md`. Dưới đây là **danh sách cột LIVE** trích trực tiếp từ DB (2026-07-15)
> — đây là toàn bộ feature sẵn có để có thể dùng cho scorer/validation.

### `indicator_daily` (62 cột) — ~50 feature/mã/ngày, tính bằng `adj_close`, warmup 400d
`id, ticker, calc_date` +
- **Trend (8)**: `ema_20, ema_50, ema_200, sma_50, sma_200, adx_14, ema20_above_ema50, ema50_above_ema200, trend_alignment_flag`
- **Momentum (10)**: `rsi_14, macd_line, macd_signal, macd_hist, macd_hist_cross_positive, macd_bullish_cross, stoch_k, stoch_d, stoch_oversold_cross, cci_20`
- **Volatility (10)**: `bb_upper, bb_middle, bb_lower, bb_pct_b, bb_width, atr_14, atr_pct, volatility_20d, volatility_60d, ann_volatility_20d`
- **Volume (8)**: `obv, vwap_20d, mfi_14, avg_volume_20d, avg_volume_60d, avg_value_20d, avg_value_60d, volume_ratio_20d`
- **Returns (5)**: `return_1w, return_1m, return_3m, return_6m, return_1y`
- **Relative strength (4)**: `rs_score_3m, rs_score_6m, rs_rank_3m, rs_rank_6m` (rank = percentile 0-100 cross-sectional)
- **Risk (10)**: `rolling_high_252d, rolling_low_252d, distance_52w_high, distance_52w_low, current_drawdown, max_drawdown_252d, gap_pct, abnormal_return_flag, abnormal_volume_flag, data_quality_flag`
- **Dividend (3)**: `dividend_yield, yield_vs_rfr, yield_above_rfr_flag`

*(units: giá ở nghìn-VND; `avg_value_20d` = raw_close×volume ở nghìn-VND; return/rs/distance/drawdown ở %; volatility ở fraction annualized)*

### `signal_daily` (10 cột) — output scorer, 1 row/mã/ngày
`id, ticker, signal_date, market, swing_score, position_score, composite_score, recommendation(BUY|WATCH|AVOID), score_components(JSON), llm_explanation`

**`score_components` JSON** lưu breakdown đầy đủ từng component (passed/weight + giá trị raw),
filter pass/fail, weights, hurst placeholder. Cấu trúc mẫu (1 mã WATCH, composite=65):
```json
{
 "swing":   {"rsi_pullback":{"passed":false,"weight":25,"rsi_14":67.4}, "macd_hist_cross_positive":{"passed":true,...}, "stoch_oversold_cross":{"passed":false,...}, "close_above_ema20":{"passed":true,...}, "total":50},
 "position":{"ema_alignment":{"passed":true,...}, "adx_strong":{"passed":true,"adx_14":32.9}, "rs_positive":{"passed":true,"rs_score_6m":11.7}, "income_yield_vs_rfr_positive":{"passed":false,"yield_vs_rfr":-4.8}, "total":75, "variant":"income"},
 "weights": {"swing":0.4,"position":0.6},
 "filters_passed": true, "filter_failures": [],
 "filter_details": {"avg_value_20d":10980028, "liquidity_threshold":2000000, "ann_volatility_60d":0.221},
 "hurst": null
}
```

### `price_daily` (10 cột) — OHLCV, 2008→hiện tại, ~3.45M rows
`id, ticker, trade_date, open, high, low, close, adj_close, volume, source`  *(dùng `adj_close` cho tính toán, OHLC raw cho chart, volume raw)*

### `backtest_run` (16 cột) — kết quả validation, hiện 24 rows
`id, run_at, strategy_name, market, start_date, end_date, initial_capital, params(JSON), total_return, cagr, sharpe_ratio, sortino_ratio, max_drawdown, win_rate, total_trades, equity_curve(JSON)`

### `symbol` (7) & `market_config` (7)
- `symbol`: `ticker, market, name, sector, benchmark, active, created_at` — **có `sector`** (dùng được cho sector-neutral benchmark) và `benchmark` per mã.
- `market_config`: `market, benchmark, risk_free_rate, currency, scoring_variant(income|growth), liquidity_threshold`

### Các bảng khác (chưa dùng cho A/B): `indicator_hurst` (on-demand Hurst, hiện rỗng), `dividend`, `market_event`, `portfolio_position`, `ingestion_log`.

---

## 11. Kiểm tra tính toàn vẹn data (đã chẩn đoán trên DB thật 2026-07-15)

> 4 kiểm tra bắt buộc TRƯỚC khi tin bất kỳ con số IC nào. Số dưới đây là thực tế từ DB.

### 🔴 (1) Survivorship bias — CÓ, nặng dần khi lùi về quá khứ
- `symbol`: cả **1,541 mã đều `active=TRUE`** → flag active vô dụng để phát hiện delisted.
- Năm giao dịch **cuối** mỗi mã: **2024: 46 mã, 2025: 41 mã, 2026: 1,453 mã**. KHÔNG mã nào có
  last-trade < 2024.
- **Kết luận**: universe lấy từ danh sách niêm yết gần đây rồi backfill giá về 2008 cho chính
  những mã đó. Mọi mã **huỷ niêm yết/chết trong 2008-2023 KHÔNG có trong DB**.
  → As-of date 2024-2026: bias nhỏ. As-of date < 2024: survivor-biased, càng lùi càng nặng.
  → **Cửa sổ survivorship-sạch thực tế: 2024-2026.** Muốn backtest xa hơn phải đi lấy giá mã
  delisted (khó — cần point-in-time listing snapshot).

### 🔴 (2) Bảng `dividend` RỖNG → income component đang GÃY
- `dividend`: **0 rows**. `dividend_yield > 0`: **0/880 mã** tại 2026-05-07.
- Component thứ 4 của VN position score (`yield_vs_rfr > 0`) **không bao giờ pass** (yield=0 →
  0 − 4.8% < 0). VN position score thực chất chỉ còn **3/4 component** (max 75) → góp phần vào
  **0 BUY**. Đây là data cần backfill (vnstock có API dividend) HOẶC đổi component thứ 4.

### 🟡 (3) Risk-free rate hard-code 4.8%
- `VN_RISK_FREE_RATE=0.048` cố định trong config. Chỉ ảnh hưởng income variant — mà income đang
  gãy sẵn (#2) → chưa phải nút thắt. Nếu sau này test income đa-năm: 2008-2011 lãi suất VN cao
  (14%+), dùng 4.8% của 2026 là sai.

### 🟠 (4) Data trước 2016 quá mỏng cho cross-sectional
- Distinct tickers/năm: **2010: 6, 2013: 23, 2016: 934, 2019: 1,359, 2021+: ~1,450-1,484.**
- IC cross-sectional cần nhiều mã/ngày → **chỉ dùng được từ ~2016 trở đi** (trước đó 6-23 mã).

### Tổng kết sufficiency
| Yếu tố | Trạng thái |
|---|---|
| Giá + indicator cho IC | ✅ đủ (sinh signal mọi ngày được) |
| Cửa sổ survivorship-sạch | ⚠️ chỉ 2024-2026 (~1,450 mã, đủ regime tăng+giảm) |
| Cửa sổ cross-sectional đủ mã | ✅ 2016+ |
| Dividend (income variant) | 🔴 rỗng — cần backfill hoặc bỏ component |
| Adjustment quality | ⬜ chưa spot-check (nên bốc 3-4 mã corporate-action lớn đối chiếu adj_close) |

**Khuyến nghị**: IC study ĐẦU TIÊN giới hạn **2024-2026** → đáng tin ngay, không cần lấy data mới.
Song song backfill `dividend`. Chỉ khi muốn backtest 2016-2023 mới phải giải bài toán mã delisted.

---

## 12. KẾT QUẢ IC per-component (đã chạy — `scripts/analyze_ic.py`, 2024-2026)

**Setup**: 29 as-of date hằng tháng (2024-01 → 2026-04), universe **pass hard-filter** (~267 mã/ngày),
Spearman rank-IC cross-sectional mỗi ngày, tổng hợp mean/IC-IR/%+. ⚠️ t-stat H≥21 bị overlap
(spacing ~21 phiên < horizon 46) → đọc **IC-IR & %+**, không chỉ t-stat.

### Phát hiện quyết định

**A. Scorer KHÔNG phải noise — nhưng edge YẾU và đến từ phía POSITION, không phải swing.**
- `composite`: mean_IC **+0.045**, IC-IR 0.33, %+ 66% (H46). Có edge dương thật, nhưng nhỏ.
- Position components dương yếu ổn định (H46): `c_ema_align` +0.038 (IR 0.31), `c_rs_positive` +0.038,
  `rs_score_6m/rs_rank_6m` +0.042, `position_total` +0.036. → xương sống nằm ở đây.
- Swing timeframe (H10): **gần như TẤT CẢ ≈ noise** (|IC|<0.018). Swing components vô dụng ở 2 tuần.

**B. Một component đang CHẠY NGƯỢC (harmful) — phải bỏ/đảo:**
- `c_stoch_cross` (stoch oversold cross): mean_IC **−0.033 đến −0.036**, IC-IR −0.50 đến −0.59, %+ ~30%
  ở H21 & H46. "Tín hiệu mua" này thực chất **dự báo underperform**. Đảo chiều hoặc loại.

**C. HAI factor MẠNH NHẤT toàn bộ dataset lại KHÔNG được scorer chấm điểm — chỉ dùng làm hard filter:**
- **Low volatility** (`atr_pct` IC **−0.16**, `volatility_60d` IC **−0.15**; IC-IR −1.1, %+ 14%, H46):
  vol thấp → return cao (low-vol anomaly). Cực mạnh & ổn định. Scorer hiện chỉ dùng vol làm filter
  (>80% loại), KHÔNG chấm điểm → **bỏ phí factor mạnh nhất**.
- **`distance_52w_high`** (IC **+0.11**, IC-IR +0.82, %+ 79%, H46): càng gần đỉnh 52w → return càng cao
  (momentum/trend persistence). Scorer chỉ dùng trong filter severe-downtrend, KHÔNG chấm điểm.

### Bảng top factor theo |IC| (H46, phiên position timeframe)
| factor | mean_IC | IC-IR | %+ | ghi chú |
|---|---|---|---|---|
| atr_pct | −0.162 | −1.13 | 14% | ★ low-vol, MẠNH, chưa dùng làm score |
| volatility_60d | −0.154 | −1.07 | 14% | ★ low-vol, MẠNH |
| distance_52w_high | +0.107 | +0.82 | 79% | ★ trend, MẠNH, chưa dùng làm score |
| composite | +0.045 | +0.33 | 66% | scorer hiện tại — edge dương nhỏ |
| rs_score_6m / rs_rank_6m | +0.042 | +0.27 | 62% | · dùng rồi, đóng góp thật |
| c_ema_align | +0.038 | +0.31 | 62% | · component tốt nhất trong scorer |
| c_stoch_cross | −0.033 | −0.50 | 29% | ✗ CHẠY NGƯỢC, phải bỏ/đảo |

### Hàm ý hành động (ưu tiên)
1. **Dividend/income là thứ yếu.** Technical đã có xương sống (position side), nhưng win lớn nhất là
   **tái phân bổ factor có sẵn**, không phải thêm value factor yếu. → hạ ưu tiên backfill dividend.
2. **Thiết kế lại scorer quanh 2 factor mạnh**: đưa low-volatility & distance-52w-high thành **scoring
   factor liên tục**, thay vì chỉ hard filter. Đây là alpha đang bị vứt.
3. **Bỏ/đảo `c_stoch_cross`** (đang trừ điểm ngược).
4. **Swing (H10) cần thiết kế lại toàn bộ** — mọi swing component hiện ≈ noise ở 2 tuần.
5. Xác nhận lại lý thuyết: composite IC dương nhỏ + có factor mạnh → **đáng đầu tư mở rộng** (multi-year,
   fair benchmark). Scorer có tiềm năng, chỉ đang dùng sai feature.

---

## 13. Factor combination + OOS test (`scripts/factor_combine.py`) — kết quả QUYẾT ĐỊNH

**Kỷ luật áp dụng**: (a) ma trận tương quan trước khi gộp, (b) split IS 2024-25 (24 tháng) vs
**OOS 2026 (5 tháng: Jan-May)**, (c) z-score liên tục. IC in-sample là trần trên lạc quan; **OOS mới là thật**.

### Ma trận tương quan factor (Spearman, đã align hướng)
| | LOWVOL | DIST | RS | TREND | ADX |
|---|---|---|---|---|---|
| LOWVOL | 1.00 | +0.15 | −0.32 | −0.34 | −0.10 |
| DIST | +0.15 | 1.00 | +0.64 | +0.62 | +0.13 |
| RS | −0.32 | +0.64 | 1.00 | +0.85 | +0.15 |
| TREND | −0.34 | +0.62 | +0.85 | 1.00 | +0.11 |

- **LOWVOL ↔ LOWATR = +0.85** (bỏ 1) ; **RS ↔ RSRANK = +1.00** (identical) ; **RS ↔ TREND = +0.85** (trùng).
- **LOWVOL ↔ DIST = +0.15** (gần trực giao → gộp là ADDITIVE thật, không double-count).
- **LOWVOL ↔ RS = −0.32** (âm → đa dạng hoá tốt).
→ Core độc lập = **LOWVOL + DIST**. RS/TREND/RSRANK trùng nhau, thêm vào ít giá trị.

### IC composite (Spearman, per as-of, mean)
| composite | IC_all (H46) | IR | IC_IS(2024-25) | **IC_OOS(2026)** | %+_OOS |
|---|---|---|---|---|---|
| **OLD_composite (scorer hiện tại)** | +0.045 | 0.33 | +0.065 | **−0.051** 🔴 | 20% |
| single_LOWVOL | +0.154 | 1.07 | +0.145 | **+0.197** ⭐ | 100% |
| single_DIST | +0.107 | 0.82 | +0.124 | +0.025 | 60% |
| v2_lowvol_dist_rs | +0.153 | 1.13 | +0.174 | +0.055 | 80% |
| v4_volheavy (0.5/0.25/0.25) | +0.186 | 1.33 | +0.201 | +0.114 | 80% |
| **v5_lowvol_dist (2 factor trực giao)** | +0.181 | **1.35** | +0.189 | **+0.145** ⭐ | 100% |

### Kết luận (đã qua kỷ luật hoài nghi)
1. 🔴 **Scorer CŨ THẤT BẠI out-of-sample**: IC lật **ÂM** (−0.051 @H46, %+ chỉ 20%). Edge dương +0.045
   trước đây là ảo giác in-sample. Scorer binary hiện tại **không dùng được**.
2. ⭐ **Low-vol là alpha THẬT, bền OOS**: single_LOWVOL OOS IC **+0.197 @H46, 100% tháng dương** — OOS
   còn MẠNH HƠN in-sample (không sụp). Low-volatility anomaly, tái phát hiện độc lập + validate OOS.
3. ⭐ **v5 (LOWVOL+DIST) là composite tốt nhất**: IR 1.35, OOS +0.145, 100% dương. 2 factor trực giao (corr 0.15).
4. ⚠️ **RS/momentum/trend KHÔNG bền OOS**: v2/v4 in-sample cao nhưng OOS sụt mạnh (v2: 0.174→0.055).
   Đúng bài học IS-vs-OOS: **cao nhất in-sample ≠ tốt nhất OOS**. v4_volheavy IS cao nhất (0.201) nhưng
   OOS (0.114) < v5 (0.145) vì bị RS kéo xuống. → dè chừng RS, low-vol mới là trụ.
5. ⚠️ **Caveat OOS**: chỉ **5 tháng 2026** (n nhỏ), lại toàn giai đoạn VNINDEX giảm → low-vol thắng có thể
   một phần do tính phòng thủ. Cần multi-year (cả bull market) để chắc. Nhưng dấu hiệu rất mạnh.

### Redesign scorer (đề xuất, theo bằng chứng)
- **Trụ = z-score low-vol** (primary) + **distance-52w-high** (secondary, trực giao) → composite liên tục.
- **Low-vol giữ CẢ 2 vai trò**: filter (loại vol>80%) + factor (thưởng dần vol thấp phần còn lại).
- **Bỏ OLD binary composite + `c_stoch_cross`** (chạy ngược). RS/EMA-align: giữ nhẹ hoặc bỏ (OOS yếu).
- **Test thật tiếp theo**: multi-year OOS 2016-2023 (xử lý survivorship) để xác nhận qua nhiều regime.

> ⚠️ §13 bị confound 1-regime (OOS toàn down-market) — xem §14 GATE test đã tách alpha/beta & ĐÍNH CHÍNH.

---

## 14. GATE — Regime-conditional IC (`scripts/regime_ic.py`) — tách ALPHA khỏi DEFENSIVE BETA

**Vấn đề §13**: OOS 2026 = 5 tháng toàn down-market → "low-vol thắng / OLD thua" CÓ THỂ chỉ do regime.
**Test**: chia 29 as-of month thành UP/DOWN theo forward VNINDEX return (căn đúng horizon), IC riêng từng regime.

### Kết quả (H46: 17 UP months, 12 DOWN months)
| factor | IC_UP | IC_DOWN | verdict |
|---|---|---|---|
| **LOWVOL** | **+0.113** | +0.213 | ★ ALPHA — dương MẠNH cả trong UP-market (không chỉ phòng thủ) |
| **DIST (distance-52w)** | **+0.102** | +0.114 | ★★ ALPHA REGIME-NEUTRAL — gần như bằng nhau 2 regime |
| **v5_lowvol_dist** | **+0.150** | +0.225 | ★ ALPHA — mạnh cả 2 |
| MOM_rs6m | +0.040 | +0.047 | · yếu, regime-neutral |
| OLD_composite | +0.047 | +0.042 | · YẾU nhưng DƯƠNG cả 2 regime |

### Kết luận GATE (đã qua)
1. ✅ **LOW-VOL LÀ ALPHA THẬT, không chỉ defensive beta**: IC_UP = **+0.11 (H46)** dương mạnh trong
   up-market. Có tilt phòng thủ (DOWN > UP) nhưng alpha up-market là thật → **redesign quanh low-vol CÓ CƠ SỞ**.
2. ★★ **DIST là factor SẠCH NHẤT — regime-neutral**: +0.102 UP vs +0.114 DOWN (gần bằng). Distance-to-52w-high
   cho alpha như nhau ở bull & bear → ứng viên trụ tốt hơn cả low-vol vì KHÔNG lệch phòng thủ.
3. ✅ **Confound thanh khoản BỊ LOẠI**: low-vol top-quintile median avg_value = 11.8M vs universe 16.5M
   = **0.72×** (không phải <0.5×) → low-vol KHÔNG do mã mỏng/giá đứng. Kết quả sạch.
4. ⚠️ **ĐÍNH CHÍNH §13**: "OLD failed OOS (−0.051)" là **nhiễu small-sample của 5 tháng 2026**. Nhìn
   regime-conditional (29 tháng, cân bằng): OLD **+0.047 UP / +0.042 DOWN — YẾU nhưng DƯƠNG cả 2 regime,
   KHÔNG gãy**. Momentum cũng không phải "regime victim" — chỉ là factor yếu. → **KHÔNG cần regime-switch
   cho momentum**; và không nên tuyên bố "scorer cũ vô dụng" mạnh như §13.

### Hàm ý cập nhật (đã qua GATE — được phép đề xuất redesign)
- **Trụ = DIST (regime-neutral) + LOWVOL (alpha + phòng thủ)** — v5 mạnh cả 2 regime (IR cao, IC_UP +0.15).
- **Product concern giảm nhẹ**: lo ngại "low-vol bỏ lỡ mã tăng mạnh trong sóng" được DIST bù (DIST thưởng
  mã gần đỉnh = đang tăng). v5 cân bằng phòng thủ + trend.
- **Momentum/OLD**: yếu nhưng không hại → giữ trọng số nhỏ, không cần vứt, không cần regime-switch layer.
- **Còn thiếu để chắc chắn**: n mỗi regime vẫn modest (17/12, overlapping), toàn 2024-2026. **Test cuối** =
  multi-year 2016-2023 (xử lý survivorship) xác nhận qua nhiều chu kỳ. Nhưng GATE đã đủ để KHÔNG còn là ảo giác regime.

---

## 15. Prototype scorer v2 — backtest quintile portfolio (`scripts/prototype_v2.py`)

**Mục đích**: IC đẹp ≠ tradeable. Test 4 câu hỏi IC không trả lời được. Score v2 = z(DIST)+z(LOWVOL),
rebalance hằng tháng, giữ 21 phiên, universe pass-filter. Phí round-trip 0.45% (35bps + 10bps thuế bán VN).

### Return tháng TB (%) — cột giao dịch = **v2_top** (top-quintile)
| period | n_th | v2_TOP | v2_bot | spread | EW_univ | alpha* | net_top | VNINDEX |
|---|---|---|---|---|---|---|---|---|
| 2024-25 (IS) | 24 | +2.11 | +0.01 | +2.11 | +1.23 | +0.88 | +1.97 | +2.31 |
| **2026 (OOS)** | 5 | −2.38 | −5.56 | **+3.18** | −3.53 | **+1.16** | −2.51 | −1.29 |
| ALL | 29 | +1.34 | −0.95 | +2.29 | +0.41 | +0.93 | +1.20 | +1.69 |

*alpha = v2_top − equal-weight universe (benchmark CÔNG BẰNG, không phải VNINDEX cap-weight).

### Trả lời 4 câu hỏi
- **Q1 (top-quintile spread OOS)** ✅: OOS spread **+3.18%** (dương, còn lớn hơn IS). Top-quintile tách bạch
  bottom cả OOS. Nhưng v2_top OOS vẫn **âm tuyệt đối** (−2.38%) vì 2026 down-market → "thua ít hơn", không "thắng".
- **Q2 (turnover)** ✅: **31%/tháng → phí ~0.14%/tháng (~1.6%/năm)**. DIST+LOWVOL đổi chậm → phí **KHÔNG ăn
  hết alpha** (0.14% << 0.93% alpha thô). Đây là nút thắt thường giết factor — v2 qua được.
- **Q3 (alpha vs EW universe sau phí)** ✅: net_top (1.20% ALL) > EW_univ (0.41%). OOS alpha +1.16%. Beats
  benchmark công bằng sau phí. ~11%/năm alpha thô vs equal-weight universe (NẾU giữ).
- **Q4 (bull/bear)** ⚠️ **ĐỊNH TÍNH QUAN TRỌNG**: alpha **UP-month chỉ +0.24%**, **DOWN-month +2.24%**.
  → v2 là **HỆ THỐNG PHÒNG THỦ**: edge dồn hết vào bear market ("thua ít hơn"), gần như KHÔNG hơn trong bull.

### v2 vs OLD (scorer cũ)
- IS 2024-25 (bull): v2_top +2.11 vs old_top +2.35 → v2 **kém nhẹ** (OLD tilt momentum, hợp bull).
- OOS 2026 (bear): v2_top −2.38 vs old_top −5.20 → v2 **hơn hẳn +2.83%** (phòng thủ).
- → Giá trị của v2 so với cũ = **bảo vệ downside**, không phải upside.

### Kết luận (product-level)
1. ✅ **v2 TRADEABLE**: turnover thấp, phí không ăn edge, top-quintile spread dương OOS, beats EW-universe sau phí.
   Vượt qua 3/3 cổng của giao thức đọc harness.
2. ⚠️ **v2 là QUALITY/DEFENSIVE TILT**, xác nhận ở cấp portfolio (không chỉ IC): "thua ít hơn, gồng bear tốt"
   (down-alpha +2.24%) chứ KHÔNG "bắt sóng tăng" (up-alpha chỉ +0.24%). IC §14 hơi thổi phồng edge up-market.
3. 📌 **Quyết định sản phẩm**: nếu StockLens muốn "sáng nay mua mã tăng mạnh" → v2 một mình KHÔNG đủ (thiếu
   upside capture). Nếu định vị "giữ vốn, chọn mã chất lượng, gồng bear" → v2 là core tốt. Cần chọn định vị.
4. ⚠️ **Vẫn cần multi-year**: up-alpha +0.24% đo trên 19 tháng IS (gần in-sample); OOS chỉ 5 tháng bear.
   Multi-year 2016-2023 mới xác nhận tính cách & alpha qua nhiều chu kỳ.

**Trạng thái tổng**: đã đi từ "0 BUY, không biết scorer tốt/xấu" → **có scorer v2 tradeable, biết rõ nó là
defensive tilt, biết turnover/phí/alpha thật**. Việc còn lại: (1) quyết định định vị sản phẩm, (2) multi-year OOS.

---

## 16. Phase A GATE — Survivorship scoping + A2 stress test (`scripts/survivorship_a2.py`)

### Gate data-availability (probe vnstock)
- vnstock **KHÔNG có point-in-time listing / delisting API** — `symbols_by_exchange` chỉ trả danh sách
  hiện tại (3,331 mã, không có status/delisting-date).
- NHƯNG vnstock **LẤY ĐƯỢC giá lịch sử mã đã huỷ niêm yết**, tôn trọng ngày chết (ROS dừng đúng 2022-08-11).
- → **Nút thắt = DANH SÁCH mã chết, KHÔNG phải giá.** (tốt hơn dự đoán). A1 cần danh sách delisting ngoài
  (scrape HOSE/HNX / vendor); giá thì fetch được.

### A2 stress test (35 mã delisted, chấm 126 phiên TRƯỚC khi chết, percentile trong survivor)
**Kết quả LƯỠNG CỰC (bimodal) — median v2_pct 35% che giấu 2 nhóm ngược nhau:**

| nhóm | ví dụ | vol_pct | dist_pct | v2_pct | ý nghĩa |
|---|---|---|---|---|---|
| **Suy giảm thật** | PVA, FTM, PPI, ROS, PSH, VHG, POM | cao (55-99%) | thấp (2-17%) | **0-20%** | ✅ v2 TRÁNH đúng (downside-avoidance thật) |
| **Đóng băng/đình chỉ** | FLC, HAI, GAB, ART, KLF, AMD, HVG | **0%** | cao (34-92%) | **67-96%** | ⚠️ v2 BỊ LỪA — mua nhầm |

- 54% mã chết ở v2 <40%ile, 37% ở <20%ile — v2 tránh được **quá nửa**, nhưng KHÔNG phải tất cả.

### Kết luận (KHÁC verdict tự động của script — phải đọc bimodal)
1. **v2 tránh đúng mã SUY GIẢM** (vol cao, xa đỉnh) → downside-avoidance thật, xác nhận độc lập defensive tilt.
2. ✅ **"Lỗ hổng v2 mua mã đóng băng" = TEST ARTIFACT, KHÔNG phải lỗ hổng thật** (đã kiểm & đóng vòng):
   FLC/HAI/GAB/ART/KLF/AMD/HVG tại score_date có **volume=0, avg_value=0** (đã đình chỉ). **Liquidity filter
   (avg_value<2 tỷ) chặn thẳng** trước khi v2 chấm. A2 cho điểm cao vì nó BỎ QUA filter khi test — pipeline thật
   loại chúng trước. → v2 KHÔNG mua mã đóng băng. (Vẫn nên theo dõi mã thanh khoản thấp-nhưng-chưa-0, filter có thể chưa bắt hết.)
3. ⚠️ **Sample KHÔNG đại diện 2016-2023**: 34/35 mã chết 2024-2025 (vnstock trả data stale/UPCOM-continued tới
   2024 cho nhóm FLC lẽ ra chết 2022); chỉ ROS là 2022 sạch. → A2 candidate-based KHÔNG phải proxy tốt cho
   survivorship lịch sử. A1 sạch đòi **danh sách delisting THẬT + ngày chết chính xác**, không đoán ticker.

### Hàm ý nhánh (cập nhật)
- **Trước khi làm bất cứ multi-year nào**: thêm **staleness/frozen-price guard** vào v2 (lỗ hổng #2 nguy hiểm
  hơn cả bias — v2 có thể MUA mã sắp đình chỉ). Kiểm liquidity filter hiện tại có chặn không.
- **A1 (multi-year sạch)** cần nguồn danh sách delisting HOSE/HNX + ngày chết — data-engineering thật, chưa có sẵn.
- **Resonance bias xác nhận CÓ nhưng phức tạp**: mã suy giảm → đáy v2 (bias thổi phồng v2); mã đóng băng → đỉnh v2
  (nguy hiểm ngược). Không đơn giản 1 chiều.

### CHỐT Phase A GATE
v2 xác nhận defensive downside-avoidance qua **3 đường đo độc lập** (IC regime §14, portfolio quintile §15,
delisted stress §16) — hội tụ, tin được. "v2 mua mã đóng băng" = A2 artifact + một khe hở-trễ 20 phiên thật
(avg_value_20d là MA20 → trễ ~20 phiên sau ngày treo) → bịt bằng **same-day frozen guard (P0)**. Survivorship bias
có **hướng CONSERVATIVE** cho factor phòng thủ (loại mã suy giảm khỏi đáy → spread đo được HẸP hơn thật → giấu bớt
edge, KHÔNG tạo edge giả) → A1 hạ từ **blocker xuống hardening**. Bằng chứng up-market lấy được RẺ bằng backtest
2017-2023 trên survivor universe đo **alpha vs EW-cùng-universe** (bias phần lớn triệt tiêu trong hiệu số).

### P1 — Multi-year 2017-2023 (survivor universe, alpha vs EW-cùng-universe) — GIẢI QUYẾT up-market
84 tháng, qua 4 regime (2018 siết margin, 2020 COVID, 2021 bull, 2022 sập BĐS/trái phiếu):

| | v2_top | EW_univ | **alpha** |
|---|---|---|---|
| ALL (84th) | +1.38%/th | +0.54% | **+0.84%** (net sau phí +1.22% > EW) |
| **UP (52th)** | +4.03% | +4.32% | **−0.29%** ⬅ hơi thua bull |
| **DOWN (32th)** | −2.93% | −5.62% | **+2.69%** 🛡 thắng lớn bear |

Turnover 35%/th (~1.9%/năm) < alpha → tradeable. v2 vs OLD ALL: +1.38 vs +1.16 (v2 hơn cả chu kỳ 7 năm).

**→ KẾT LUẬN CUỐI (data-quyết định, qua 7 năm 4 regime):** v2 là **LOW-VOL DEFENSIVE FACTOR THUẦN**. Up-alpha
= **−0.29%/th** (không phải +0.24% lạc quan của §15) — hơi LAG bull. Toàn bộ edge từ down-market (+2.69%/th).
Product fork được giải: v2 SAI cho "mua mã tăng mạnh"; ĐÚNG cho "giữ vốn, chọn mã chất lượng, gồng bear".
Nút thắt chuyển từ **thống kê → quyết định định vị sản phẩm** (phải chốt trước khi đầu tư thêm validation).

### Next steps (thứ tự)
- **[P0 ✅ DONE] Same-day frozen/staleness guard** — fold vào `data_quality_flag` ([app/features/risk.py](app/features/risk.py)):
  loại mã nếu ≥3/5 phiên gần nhất volume=0 HOẶC ≥4/5 phiên adj_close đứng im. Bịt khe hở-trễ 20 phiên của MA20.
  Unit-test synthetic OK (frozen→flag, normal→sạch). Có hiệu lực khi indicator recompute (Phase D/daily).
- **[P0, quyết định] Chốt định vị sản phẩm** (defensive-quality — mọi bằng chứng nghiêng về đây). Không code.
- **[P1] ĐÃ XONG** — 2017-2023 survivor, alpha vs EW: up-alpha −0.29%, down +2.69%.
- **[P2, defer] A1 thật** (danh sách delisting HOSE/HNX + ngày chết) — chỉ khi cần absolute/short-side return.
