import type { ScaleTone } from "@/lib/learning/lessons";

/**
 * Worked examples for `/learning/vi-du` — real VN tickers, numbers FROZEN at
 * the close of `EXAMPLES_AS_OF`. Static copy, not live data: the numbers were
 * computed once with the production pipeline (`build_indicator_frame` +
 * `apply_hard_filters` + swing/position/composite scorers) on a fresh FULL
 * history pull from vnstock, so they can differ from the stock detail screen
 * if the DB is stale. Prices are in nghìn đồng, same as the stock screen.
 *
 * `swingPassed` / `positionPassed` follow the order of `SWING_RULES` /
 * `POSITION_RULES_VN` in `lessons.ts`; `filterFailures` uses the labels of
 * `HARD_FILTERS`.
 */

export const EXAMPLES_AS_OF = "2026-10-19";

export const MARKET_CONTEXT = {
  index: "VN-Index",
  close: "1.689,84",
  change1m: "−6,9%",
  change6m: "−7,1%",
  fromHigh: "−12,3%",
};

export interface ExampleCheck {
  question: string;
  tone: ScaleTone;
  answer: string;
  /** The numbers behind the answer, as shown on the stock detail screen. */
  evidence: string;
  lessonId: string;
}

export interface StockExample {
  ticker: string;
  name: string;
  /** The archetype this stock illustrates. */
  archetype: string;
  close: string;
  recommendation: "BUY" | "WATCH" | "AVOID";
  swing: number;
  position: number;
  composite: number;
  swingPassed: [boolean, boolean, boolean, boolean];
  positionPassed: [boolean, boolean, boolean, boolean];
  filterFailures: string[];
  checks: ExampleCheck[];
  /** What would have to change for the verdict to improve. */
  watchFor: string;
  lesson: string;
  /** Last 60 closes, nghìn đồng — sparkline only. */
  closes60: number[];
}

export const EXAMPLES: StockExample[] = [
  {
    ticker: "VIC",
    name: "Tập đoàn Vingroup",
    archetype: "Mã mạnh dài hạn đang bị điều chỉnh",
    close: "207",
    recommendation: "AVOID",
    swing: 0,
    position: 25,
    composite: 15,
    swingPassed: [false, false, false, false],
    positionPassed: [false, false, true, false],
    filterFailures: [],
    checks: [
      {
        question: "Xu hướng",
        tone: "neutral",
        answer:
          "Dài hạn vẫn tăng (giá còn trên EMA 200), nhưng ngắn hạn đã gãy: giá rơi xuống dưới cả EMA 20 lẫn EMA 50, và EMA 20 đã tụt xuống dưới EMA 50.",
        evidence: "Giá 207 · EMA 20 224 · EMA 50 225 · EMA 200 191,6 · ADX 21",
        lessonId: "ema",
      },
      {
        question: "Động lượng",
        tone: "bad",
        answer:
          "Bị bán mạnh: RSI sát vùng quá bán, Stochastic gần đáy, giá thủng cả mép dưới dải Bollinger. Chưa có tín hiệu đảo chiều nào.",
        evidence: "RSI 31,3 · Stoch %K 5 / %D 11 · MACD hist −2,28 · BB %B −0,07",
        lessonId: "rsi",
      },
      {
        question: "So với thị trường",
        tone: "good",
        answer:
          "Vẫn là một trong những mã mạnh nhất: 1 năm tăng gấp đôi, 6 tháng vẫn hơn VN-Index 16,5 điểm %. Riêng tháng vừa rồi giảm 14%, tức gấp đôi mức giảm của thị trường.",
        evidence: "Return 1y +101,6% · 6m +9,4% · 1m −14,2% · RS score 6m +16,5",
        lessonId: "rs-score",
      },
      {
        question: "Rủi ro",
        tone: "neutral",
        answer:
          "Cách đỉnh 19%, chưa nguy hiểm. Nhưng biên độ mỗi phiên lớn (3,4%), nên nếu mua thì cắt lỗ phải đặt xa.",
        evidence: "Cách đỉnh 52w −19,2% (đỉnh 256,1) · ATR 3,4% · Biến động ~37%/năm",
        lessonId: "drawdown",
      },
      {
        question: "Dòng tiền",
        tone: "good",
        answer: "Thanh khoản thuộc hàng lớn nhất thị trường, vào ra không có vấn đề gì.",
        evidence: "GTGD 20 phiên ~607 tỷ/ngày · Volume ratio 0,78",
        lessonId: "avg-value",
      },
    ],
    watchFor:
      "Chờ dấu hiệu lực bán cạn: Stochastic %K cắt lên %D (đang ở dưới 20, rất gần điều kiện), hoặc MACD histogram chuyển sang dương. Mỗi tín hiệu +25 điểm swing. Giá vượt lại EMA 20 (~224) thêm +25 nữa.",
    lesson:
      "“Mã tốt” và “thời điểm tốt” là hai chuyện khác nhau. VIC mạnh nhất nhóm nhưng đang rơi, và hệ thống không mua theo kiểu “bắt dao rơi”. Nó chờ tín hiệu đảo chiều thật sự rồi mới cộng điểm.",
    closes60: [214, 213.1, 213.5, 213.8, 219.4, 220, 214.1, 213, 218, 220, 218.8, 215, 208.5, 208.5, 215.5, 207.9, 200.4, 198, 200, 200, 202, 205, 214.5, 220.5, 230, 236, 236, 244.5, 256.1, 245, 249.6, 247.7, 247.7, 243.3, 241.4, 241.3, 241.2, 241.2, 241.2, 235, 243.8, 236, 230, 232, 231.9, 230, 227.9, 220, 224, 232, 232, 230, 228, 225.5, 219, 222, 218.4, 218, 215, 207],
  },
  {
    ticker: "MWG",
    name: "Thế Giới Di Động",
    archetype: "Đi ngang, chưa chọn hướng",
    close: "74,2",
    recommendation: "AVOID",
    swing: 50,
    position: 25,
    composite: 35,
    swingPassed: [true, false, false, true],
    positionPassed: [false, false, true, false],
    filterFailures: [],
    checks: [
      {
        question: "Xu hướng",
        tone: "neutral",
        answer:
          "Không có xu hướng: ba đường EMA chụm vào nhau trong khoảng 2%, ADX dưới 20. Giá nhích trên EMA 20/50 nhưng vẫn dưới EMA 200.",
        evidence: "Giá 74,2 · EMA 20 73,6 · EMA 50 73,0 · EMA 200 74,7 · ADX 17,2",
        lessonId: "adx",
      },
      {
        question: "Động lượng",
        tone: "good",
        answer: "Cân bằng: RSI ở giữa vùng 40–60, không nóng không lạnh.",
        evidence: "RSI 54,2 · Stoch %K 45 / %D 45 · MACD hist −0,05",
        lessonId: "rsi",
      },
      {
        question: "So với thị trường",
        tone: "neutral",
        answer: "Nhỉnh hơn VN-Index một chút trong 6 tháng, và vẫn tăng trong tháng vừa rồi dù thị trường giảm.",
        evidence: "Return 1m +3,7% · 6m −6,1% · RS score 6m +1,1",
        lessonId: "rs-score",
      },
      {
        question: "Rủi ro",
        tone: "good",
        answer: "Cách đỉnh 18,5%, dao động vừa phải.",
        evidence: "Cách đỉnh 52w −18,5% · ATR 2,0% · Biến động ~32%/năm",
        lessonId: "drawdown",
      },
      {
        question: "Dòng tiền",
        tone: "neutral",
        answer:
          "Thanh khoản tốt, nhưng hôm nay khối lượng chỉ bằng 60% bình thường, tức là thị trường chưa quan tâm.",
        evidence: "GTGD 20 phiên ~210 tỷ/ngày · Volume ratio 0,60",
        lessonId: "avg-volume",
      },
    ],
    watchFor:
      "Cần giá đi lên đủ lâu để EMA 20 và EMA 50 vượt lên trên EMA 200 (~74,7), tức ba đường xếp hàng tăng, kèm ADX lên trên 25. Khi đó position lên 75 điểm và tổng điểm = 0,4 × 50 + 0,6 × 75 = 65 → WATCH.",
    lesson:
      "Điểm swing cao (50) chưa đủ. Hệ thống đặt nặng position (60%), vì vào lệnh đúng lúc trong một mã không có xu hướng thì cũng không đi được xa. Mã đi ngang là mã “chờ”, chưa phải mã “mua”.",
    closes60: [69.48, 66.08, 61.51, 63.35, 65.62, 68.88, 68.98, 71.54, 71.15, 71.25, 70.26, 70.06, 72.04, 72.23, 73.02, 72.63, 71.44, 72.53, 71.84, 71.25, 71.74, 74.01, 74.11, 72.92, 74.5, 74.9, 74.01, 72.23, 72.14, 71.05, 71.35, 70.65, 71.94, 70.36, 68.88, 70.26, 70.56, 72.14, 71.54, 70.75, 71.84, 72.23, 71.94, 72.43, 71.05, 70.95, 71.44, 71.64, 72.23, 73.42, 75, 76.9, 76.1, 75.9, 75.6, 74.8, 73.5, 72.8, 73.9, 74.2],
  },
  {
    ticker: "VCB",
    name: "Vietcombank",
    archetype: "Mã phòng thủ trong thị trường giảm",
    close: "56,2",
    recommendation: "AVOID",
    swing: 0,
    position: 25,
    composite: 15,
    swingPassed: [false, false, false, false],
    positionPassed: [false, false, true, false],
    filterFailures: [],
    checks: [
      {
        question: "Xu hướng",
        tone: "bad",
        answer:
          "Đang giảm từ từ: giá dưới cả ba đường EMA, và các đường xếp theo thứ tự ngược (EMA 20 < 50 < 200).",
        evidence: "Giá 56,2 · EMA 20 57,2 · EMA 50 58,0 · EMA 200 59,5 · ADX 22,7",
        lessonId: "ema-alignment",
      },
      {
        question: "Động lượng",
        tone: "neutral",
        answer: "Yếu nhưng chưa hoảng loạn: RSI dưới 40, Stochastic quanh vùng đáy 20.",
        evidence: "RSI 36,3 · Stoch %K 21 / %D 19 · MACD hist −0,06",
        lessonId: "stochastic",
      },
      {
        question: "So với thị trường",
        tone: "good",
        answer:
          "Giá giảm 4,6% trong 6 tháng, nhưng VN-Index giảm 7,1%. Vì giảm ít hơn thị trường nên RS vẫn DƯƠNG.",
        evidence: "Return 6m −4,6% · VN-Index 6m −7,1% · RS score 6m +2,5",
        lessonId: "rs-score",
      },
      {
        question: "Rủi ro",
        tone: "good",
        answer:
          "Rất hiền: biến động chỉ ~20%/năm, mỗi phiên dao động 1,5%. Cách đỉnh 25%.",
        evidence: "Biến động ~20%/năm · ATR 1,5% · Cách đỉnh 52w −25,4%",
        lessonId: "volatility",
      },
      {
        question: "Dòng tiền",
        tone: "good",
        answer: "Hôm nay khối lượng cao hơn bình thường 40% khi giá ở vùng thấp, nghĩa là có người bắt đầu để ý.",
        evidence: "GTGD 20 phiên ~170 tỷ/ngày · Volume ratio 1,40",
        lessonId: "avg-volume",
      },
    ],
    watchFor:
      "Cần một tín hiệu đảo chiều ngắn hạn (Stochastic hoặc MACD cắt lên), sau đó giá lấy lại EMA 20 (~57,2). Lúc đó swing lên 50 và tổng điểm khoảng 35. Muốn lên WATCH thì xu hướng dài hạn phải tốt lên.",
    lesson:
      "RS dương KHÔNG có nghĩa là giá đang tăng, chỉ có nghĩa là giảm ít hơn thị trường. Đó đúng là tính chất của mã phòng thủ: không giúp bạn kiếm lời khi thị trường giảm, nhưng giúp bạn mất ít hơn.",
    closes60: [54, 54.1, 54, 54.1, 54.6, 56.5, 59.3, 60.8, 60, 59.3, 59, 59.7, 60.3, 59.8, 59.7, 59.5, 58.5, 58.2, 58, 57.4, 57.8, 59.1, 59.2, 59.4, 60.3, 60.1, 60.1, 58.7, 58.9, 58, 58.1, 58.7, 59, 58.2, 58.5, 60, 59.3, 59.6, 59.9, 58.9, 58.9, 58.5, 58.1, 58, 58.3, 58, 58, 57.6, 57.1, 57, 57.3, 57.2, 56.6, 56.7, 56.7, 56.3, 56.3, 56.5, 56.9, 56.2],
  },
  {
    ticker: "FPT",
    name: "FPT",
    archetype: "Xu hướng giảm mạnh, và cái bẫy ADX",
    close: "57,1",
    recommendation: "AVOID",
    swing: 0,
    position: 25,
    composite: 15,
    swingPassed: [false, false, false, false],
    positionPassed: [false, true, false, false],
    filterFailures: [],
    checks: [
      {
        question: "Xu hướng",
        tone: "bad",
        answer:
          "Giảm rõ ràng và MẠNH: ba đường EMA xếp ngược, giá thấp hơn EMA 200 tới 18%. ADX 42 cho biết xu hướng này rất mạnh. Ở đây “mạnh” là giảm mạnh.",
        evidence: "Giá 57,1 · EMA 20 60,3 · EMA 50 62,4 · EMA 200 69,5 · ADX 42,1",
        lessonId: "adx",
      },
      {
        question: "Động lượng",
        tone: "bad",
        answer: "RSI chạm ngưỡng quá bán 30. Bị bán liên tục, chưa có lực bật lên.",
        evidence: "RSI 30,1 · Stoch %K 23 / %D 19 · MACD hist −0,35",
        lessonId: "rsi",
      },
      {
        question: "So với thị trường",
        tone: "bad",
        answer: "Yếu hơn thị trường: 6 tháng giảm 14% so với mức −7% của VN-Index, 1 năm mất gần 1/3 giá trị.",
        evidence: "Return 6m −14,1% · 1y −31,6% · RS score 6m −6,9",
        lessonId: "rs-score",
      },
      {
        question: "Rủi ro",
        tone: "bad",
        answer:
          "Cách đỉnh đúng −39,98%, chỉ còn 0,02 điểm % là chạm bộ lọc “gãy xu hướng dài hạn” (−40% và dưới EMA 200). Chỉ cần giảm thêm một phiên nhẹ là bị loại thẳng.",
        evidence: "Cách đỉnh 52w −39,98% (đỉnh 95,1) · Đáy 52w 56,3 · Biến động ~28%/năm",
        lessonId: "drawdown",
      },
      {
        question: "Dòng tiền",
        tone: "neutral",
        answer: "Thanh khoản rất tốt. Khối lượng hôm nay hơi thấp hơn bình thường.",
        evidence: "GTGD 20 phiên ~304 tỷ/ngày · Volume ratio 0,83",
        lessonId: "avg-value",
      },
    ],
    watchFor:
      "Trước hết cần ngừng rơi: giữ được vùng đáy 52 tuần (~56,3) và có tín hiệu đảo chiều. Muốn quay lại xu hướng tăng thì giá phải vượt EMA 200 (~69,5), tức còn hơn 20% nữa.",
    lesson:
      "25 điểm position của FPT đến từ ADX > 25, mà ADX ở đây đang đo một xu hướng GIẢM. Vì vậy luôn đọc ADX cùng với EMA. Một mã tên tuổi, “ai cũng biết” không tự động là mã an toàn.",
    closes60: [58.82, 57.18, 56.55, 57.27, 59.18, 60.91, 61, 65.18, 65, 63.91, 64.27, 64.36, 65.27, 64.73, 64.36, 62.91, 62.09, 62.55, 62.73, 62.64, 63.46, 65.46, 64.91, 64.27, 66, 65.64, 66.55, 65.64, 66.18, 65.82, 65.64, 65.82, 67.73, 66.09, 65.82, 66.09, 67.09, 67.55, 65.18, 66.4, 66.6, 66.1, 65.3, 64.7, 63.7, 63.2, 63, 62.7, 62.1, 61.9, 60.4, 59.7, 59.7, 57.9, 57.1, 56.3, 57.1, 58, 58.2, 57.1],
  },
  {
    ticker: "KDH",
    name: "Nhà Khang Điền",
    archetype: "Bị loại thẳng dù tín hiệu ngắn hạn đẹp",
    close: "14,15",
    recommendation: "AVOID",
    swing: 50,
    position: 25,
    composite: 0,
    swingPassed: [true, false, false, true],
    positionPassed: [false, true, false, false],
    filterFailures: ["Gãy xu hướng dài hạn", "Sụt quá sâu"],
    checks: [
      {
        question: "Xu hướng",
        tone: "bad",
        answer:
          "Dài hạn giảm rất sâu: giá thấp hơn EMA 200 tới 28%. Ngắn hạn vừa nhích lên trên EMA 20.",
        evidence: "Giá 14,15 · EMA 20 13,96 · EMA 50 14,96 · EMA 200 19,68 · ADX 39,3",
        lessonId: "ema",
      },
      {
        question: "Động lượng",
        tone: "good",
        answer:
          "Nhìn riêng thì đẹp: RSI về giữa vùng 40–60, MACD histogram đã dương, Stochastic đang đi lên. Đây là một nhịp hồi.",
        evidence: "RSI 49,7 · MACD hist +0,14 · Stoch %K 74 / %D 58",
        lessonId: "macd",
      },
      {
        question: "So với thị trường",
        tone: "bad",
        answer: "Yếu nhất nhóm: 6 tháng thua VN-Index 34 điểm %, 1 năm mất hơn một nửa giá trị.",
        evidence: "Return 6m −40,8% · 1y −52,2% · RS score 6m −33,7",
        lessonId: "rs-score",
      },
      {
        question: "Rủi ro",
        tone: "bad",
        answer:
          "Cách đỉnh −56,6%. Từ đây giá phải tăng +130% mới về lại đỉnh cũ. Vi phạm cùng lúc 2 bộ lọc.",
        evidence: "Cách đỉnh 52w −56,6% (đỉnh 32,6) · Drawdown −56,6%",
        lessonId: "drawdown",
      },
      {
        question: "Dòng tiền",
        tone: "neutral",
        answer: "Thanh khoản đủ tốt. Thanh khoản không phải vấn đề của mã này.",
        evidence: "GTGD 20 phiên ~52 tỷ/ngày · Volume ratio 0,82",
        lessonId: "avg-value",
      },
    ],
    watchFor:
      "Bộ lọc chỉ gỡ khi drawdown thu hẹp về trên −50% VÀ giá cách đỉnh dưới 40% hoặc lấy lại EMA 200. Tức là phải hồi phục rất nhiều trước khi hệ thống chịu xét điểm.",
    lesson:
      "Nếu không có bộ lọc, KDH được 35 điểm, cao ngang MWG. Bộ lọc tồn tại chính vì những nhịp hồi trong một mã đã sụp hơn 50% rất dễ khiến người ta tưởng là “đáy”. Bị lọc nghĩa là hệ thống không cần xét tiếp.",
    closes60: [16.36, 15.82, 14.91, 15.41, 15.41, 15.91, 15.86, 16.36, 16.36, 16.5, 16.18, 16.32, 16.5, 16.55, 16.5, 16.14, 16.09, 16.36, 16.09, 15.82, 15.59, 16.36, 16.86, 16.55, 16.73, 16.73, 16.55, 16, 15.73, 15.77, 15.64, 15.45, 15.45, 14.82, 14.27, 14.18, 13.91, 14.18, 14.36, 14.41, 14.55, 14.41, 14.27, 14.27, 13.91, 13.95, 13.95, 13.77, 13.73, 13.64, 13.5, 13.55, 13.25, 13.4, 13.7, 13.5, 13.5, 13.65, 14.15, 14.15],
  },
  {
    ticker: "VAB",
    name: "Ngân hàng Việt Á",
    archetype: "Giá đứng im, và cờ chất lượng dữ liệu",
    close: "9,00",
    recommendation: "AVOID",
    swing: 25,
    position: 25,
    composite: 0,
    swingPassed: [true, false, false, false],
    positionPassed: [false, false, true, false],
    filterFailures: ["Dữ liệu không đáng tin"],
    checks: [
      {
        question: "Xu hướng",
        tone: "neutral",
        answer:
          "Không có xu hướng: ADX chỉ 8, thấp nhất trong 6 ví dụ. Các đường EMA nằm sát nhau, giá nằm sát ngay dưới chúng.",
        evidence: "Giá 9,00 · EMA 20 9,02 · EMA 50 9,11 · EMA 200 9,29 · ADX 8,4",
        lessonId: "adx",
      },
      {
        question: "Động lượng",
        tone: "neutral",
        answer: "Trung tính hoàn toàn: các chỉ số động lượng đều nằm ở giữa.",
        evidence: "RSI 44,0 · Stoch %K 42 / %D 41 · MACD hist +0,004",
        lessonId: "rsi",
      },
      {
        question: "So với thị trường",
        tone: "neutral",
        answer: "Đứng yên trong lúc thị trường giảm, nên RS hơi dương.",
        evidence: "Return 6m −3,9% · 1y −12,8% · RS score 6m +3,2",
        lessonId: "rs-score",
      },
      {
        question: "Rủi ro",
        tone: "bad",
        answer:
          "Giá đóng cửa đúng 9.000 đ suốt 5 phiên liền (13–19/10). Bộ lọc chất lượng dữ liệu coi “giá đứng im ≥ 4/5 phiên” là dấu hiệu không đáng tin, nên loại.",
        evidence: "Data quality flag = Có · Biến động chỉ ~13%/năm · Cách đỉnh −16,7%",
        lessonId: "flags",
      },
      {
        question: "Dòng tiền",
        tone: "neutral",
        answer: "Thanh khoản mỏng, chỉ gấp đôi ngưỡng tối thiểu 2 tỷ. Mỗi phiên vẫn có khoảng 250–330 nghìn cổ phiếu sang tay.",
        evidence: "GTGD 20 phiên ~3,9 tỷ/ngày · Volume ratio 0,76",
        lessonId: "avg-value",
      },
    ],
    watchFor:
      "Cờ sẽ tự tắt khi giá dao động trở lại. Ngay cả khi không bị cờ, VAB cũng chỉ được 0,4 × 25 + 0,6 × 25 = 25 điểm, vẫn là AVOID.",
    lesson:
      "Cờ “giá đứng im” vốn để bắt mã sắp bị đình chỉ hoặc mã không còn ai giao dịch. VAB thì vẫn có người mua bán, nên đây là trường hợp hệ thống cẩn thận hơi quá. Nhưng giá đứng im tuyệt đối nhiều phiên cũng có nghĩa là không có lực nào đẩy giá, và kết luận vẫn là chưa có gì để mua.",
    closes60: [9.1, 9.1, 8.96, 8.87, 8.97, 9.28, 9.14, 9.14, 9.14, 9.1, 9.03, 9.1, 9.14, 9.19, 9.23, 9.1, 9.1, 9.1, 9.05, 9.01, 9.05, 9.19, 9.14, 9.25, 9.24, 9.17, 9.15, 9.14, 9.14, 9.05, 9.08, 9.08, 9.05, 9.02, 9.02, 9.05, 9.04, 9.03, 9.25, 9.17, 9.14, 9.13, 9, 9.05, 9.01, 9.03, 9, 9, 9, 8.98, 9.03, 9.03, 9, 8.99, 9.01, 9, 9, 9, 9, 9],
  },
];
