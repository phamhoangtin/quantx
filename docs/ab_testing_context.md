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
