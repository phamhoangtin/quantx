/**
 * Static content for the `/learning` screen — beginner-level lessons on the
 * indicators shown on the stock detail screen. Pure presentation copy: the
 * thresholds quoted here MIRROR the backend rules (AGENTS.md "Scoring logic"
 * + "Hard filters", `app/scoring/*`, `app/core/constants.py`); they are not
 * read by any scoring code. If a threshold changes in the backend, update
 * the text here too.
 *
 * Deliberately separate from `docs/indicators/*.md` (the short glossary in
 * the stock-detail popover): popovers need 2–3 lines, a lesson needs the
 * "what / how to read / how QuantX uses it / pitfall" structure.
 */

/** How QuantX uses an indicator — drives the badge on each lesson card. */
export type LessonRole = "score" | "filter" | "reference";

export type ScaleTone = "good" | "neutral" | "bad";

export interface ReadingBand {
  range: string;
  meaning: string;
  tone: ScaleTone;
}

export interface Lesson {
  /** Anchor id on the page (`/learning#<id>`). */
  id: string;
  name: string;
  /** Indicator column keys (`indicator_daily`) this lesson explains. */
  keys: string[];
  role: LessonRole;
  /** One sentence, no jargon. */
  simple: string;
  /** Everyday comparison — optional. */
  analogy?: string;
  reading: ReadingBand[];
  /** How QuantX actually uses it (scoring condition / hard filter). */
  inQuantX?: string;
  /** The most common misreading. */
  pitfall?: string;
}

export interface Chapter {
  id: string;
  title: string;
  /** The plain question this group of indicators answers. */
  question: string;
  intro: string;
  lessons: Lesson[];
}

export const ROLE_LABEL: Record<LessonRole, string> = {
  score: "Dùng để chấm điểm",
  filter: "Bộ lọc loại thẳng",
  reference: "Chỉ để tham khảo",
};

export const CHAPTERS: Chapter[] = [
  {
    id: "xu-huong",
    title: "Xu hướng",
    question: "Giá đang đi lên, đi xuống hay đi ngang?",
    intro:
      "Đây là câu hỏi quan trọng nhất. Mua một mã đang trong xu hướng giảm giống như bơi ngược dòng — có thể thắng, nhưng tốn sức và rủi ro cao. Các chỉ số dưới đây giúp nhìn ra dòng chảy đó.",
    lessons: [
      {
        id: "ema",
        name: "Đường trung bình EMA 20 / 50 / 200",
        keys: ["ema_20", "ema_50", "ema_200", "sma_50", "sma_200"],
        role: "score",
        simple:
          "Giá trung bình của N phiên gần nhất, vẽ thành một đường mượt trên biểu đồ. Nó lọc bớt dao động lặt vặt hằng ngày để thấy hướng đi chính.",
        analogy:
          "Giống nhiệt độ trung bình cả tuần: một ngày nóng bất thường không làm đổi mùa. EMA 20 ≈ 1 tháng, EMA 50 ≈ 1 quý, EMA 200 ≈ gần 1 năm giao dịch.",
        reading: [
          { range: "Giá nằm trên đường", meaning: "Phe mua đang chiếm ưu thế ở khung thời gian đó", tone: "good" },
          { range: "Giá quanh đường", meaning: "Đang giằng co, chưa rõ hướng", tone: "neutral" },
          { range: "Giá nằm dưới đường", meaning: "Phe bán đang chiếm ưu thế", tone: "bad" },
        ],
        inQuantX:
          "Hai điều kiện chấm điểm: (1) Giá đóng cửa > EMA 20 (+25 điểm swing). (2) EMA 20 > EMA 50 > EMA 200 — ba đường xếp đúng thứ tự ngắn trên, dài dưới, nghĩa là xu hướng tăng ở mọi khung thời gian (+25 điểm position).",
        pitfall:
          "SMA và EMA cùng là trung bình, chỉ khác cách tính: EMA coi trọng các phiên gần đây hơn nên phản ứng nhanh hơn. Đừng so EMA của mã này với SMA của mã khác. QuantX chấm điểm bằng EMA; SMA chỉ để tham khảo.",
      },
      {
        id: "ema-alignment",
        name: "Xếp hàng EMA (trend alignment)",
        keys: ["ema20_above_ema50", "ema50_above_ema200", "trend_alignment_flag"],
        role: "score",
        simple:
          "Ba ô Có/Không cho biết các đường EMA đã xếp đúng thứ tự của một xu hướng tăng hay chưa.",
        reading: [
          { range: "Cả hai đều Có", meaning: "Xu hướng tăng đồng thuận ngắn – vừa – dài hạn", tone: "good" },
          { range: "Chỉ EMA20 > EMA50", meaning: "Ngắn hạn đang hồi phục, dài hạn chưa xác nhận", tone: "neutral" },
          { range: "Cả hai đều Không", meaning: "Xu hướng giảm đồng thuận", tone: "bad" },
        ],
        inQuantX: "“Trend alignment = Có” chính là điều kiện EMA alignment (+25 điểm position).",
      },
      {
        id: "adx",
        name: "ADX 14 — độ mạnh xu hướng",
        keys: ["adx_14"],
        role: "score",
        simple:
          "Đo xu hướng mạnh hay yếu, KHÔNG cho biết tăng hay giảm. Thang 0–100.",
        analogy:
          "Như đồng hồ tốc độ mà không có la bàn: biết xe chạy nhanh, nhưng phải nhìn EMA mới biết xe đi về hướng nào.",
        reading: [
          { range: "Dưới 20", meaning: "Đi ngang, không có xu hướng", tone: "neutral" },
          { range: "20 – 25", meaning: "Xu hướng đang hình thành", tone: "neutral" },
          { range: "Trên 25", meaning: "Xu hướng rõ ràng", tone: "good" },
          { range: "Trên 40", meaning: "Xu hướng rất mạnh (có thể đã chạy xa)", tone: "neutral" },
        ],
        inQuantX: "ADX > 25 được +25 điểm position (cả VN lẫn thị trường quốc tế).",
        pitfall:
          "ADX cao + EMA xếp hàng giảm = xu hướng GIẢM mạnh. Luôn đọc ADX cùng với EMA, không bao giờ đọc một mình.",
      },
    ],
  },
  {
    id: "dong-luong",
    title: "Động lượng",
    question: "Lực mua đang mạnh lên hay yếu đi?",
    intro:
      "Xu hướng cho biết đang đi đâu; động lượng cho biết đi nhanh hay chậm lại. Các chỉ số này hữu ích nhất để chọn THỜI ĐIỂM vào lệnh trong một xu hướng đã đúng.",
    lessons: [
      {
        id: "rsi",
        name: "RSI 14",
        keys: ["rsi_14"],
        role: "score",
        simple:
          "So sánh độ lớn các phiên tăng với các phiên giảm trong 14 phiên gần nhất, quy về thang 0–100.",
        analogy:
          "Như mức độ mệt của người chạy: quá cao là đã chạy nước rút lâu (dễ phải nghỉ), quá thấp là đã kiệt sức.",
        reading: [
          { range: "Dưới 30", meaning: "Quá bán — giảm nhiều, có thể bật lại nhưng cũng có thể đang sập", tone: "bad" },
          { range: "40 – 60", meaning: "Vùng nghỉ lấy hơi — vùng QuantX thích", tone: "good" },
          { range: "Trên 70", meaning: "Quá mua — tăng nóng, dễ điều chỉnh", tone: "bad" },
        ],
        inQuantX:
          "RSI trong khoảng 40–60 được +25 điểm swing: mã chưa nóng quá, chưa gãy hẳn — kiểu “nghỉ giữa hiệp” trong xu hướng.",
        pitfall:
          "“RSI dưới 30 là rẻ, nên mua” là cách đọc nguy hiểm nhất. Trong xu hướng giảm, RSI có thể nằm dưới 30 rất lâu.",
      },
      {
        id: "macd",
        name: "MACD (line, signal, histogram)",
        keys: ["macd_line", "macd_signal", "macd_hist", "macd_hist_cross_positive", "macd_bullish_cross"],
        role: "score",
        simple:
          "Đo khoảng cách giữa một đường trung bình nhanh và một đường chậm. Histogram (cột) cho biết khoảng cách đó đang nới ra hay thu hẹp.",
        reading: [
          { range: "Histogram chuyển từ âm sang dương", meaning: "Động lượng vừa đảo chiều sang phía mua — đây là SỰ KIỆN", tone: "good" },
          { range: "Histogram dương", meaning: "Động lượng đang nghiêng về phe mua (trạng thái, không phải tín hiệu mới)", tone: "neutral" },
          { range: "Histogram âm", meaning: "Động lượng đang nghiêng về phe bán", tone: "bad" },
        ],
        inQuantX:
          "Chỉ cộng điểm khi có SỰ KIỆN: ô “Hist cross (event)” = Có, tức histogram vừa đổi dấu ngay phiên đó (+25 điểm swing). Histogram dương đã nhiều phiên thì không cộng — đó là tin cũ.",
        pitfall:
          "Giá trị MACD tính bằng đơn vị giá (nghìn đồng), nên không so MACD của mã giá 10 nghìn với mã giá 100 nghìn được. Chỉ nhìn DẤU và việc đổi dấu.",
      },
      {
        id: "stochastic",
        name: "Stochastic %K / %D",
        keys: ["stoch_k", "stoch_d", "stoch_oversold_cross"],
        role: "score",
        simple:
          "Cho biết giá đóng cửa đang nằm ở đâu trong biên độ cao – thấp của 14 phiên gần nhất. 0 = sát đáy, 100 = sát đỉnh. %D là đường trung bình của %K.",
        reading: [
          { range: "Dưới 20", meaning: "Đang ở đáy biên độ gần đây", tone: "neutral" },
          { range: "%K cắt lên trên %D từ vùng dưới 20", meaning: "Bắt đầu bật lên từ đáy — tín hiệu", tone: "good" },
          { range: "Trên 80", meaning: "Đang ở đỉnh biên độ gần đây", tone: "neutral" },
        ],
        inQuantX:
          "Ô “Stoch oversold cross” = Có khi %K vừa cắt lên %D VÀ trong 3 phiên gần nhất %K từng xuống dưới 20 (+25 điểm swing).",
      },
      {
        id: "cci",
        name: "CCI 20",
        keys: ["cci_20"],
        role: "reference",
        simple: "Đo giá đang lệch bao xa so với mức trung bình 20 phiên. Thường dao động −100 đến +100.",
        reading: [
          { range: "Trên +100", meaning: "Cao bất thường so với gần đây", tone: "neutral" },
          { range: "−100 đến +100", meaning: "Bình thường", tone: "neutral" },
          { range: "Dưới −100", meaning: "Thấp bất thường so với gần đây", tone: "neutral" },
        ],
        pitfall:
          "Khi giá gần như đứng yên nhiều phiên, CCI có thể ra con số cực lớn (hàng nghìn, hàng chục nghìn) — đó là do phép chia cho một số gần 0, không phải tín hiệu. QuantX không chấm điểm bằng CCI.",
      },
    ],
  },
  {
    id: "so-voi-thi-truong",
    title: "So với thị trường",
    question: "Mã này mạnh hơn hay yếu hơn thị trường chung?",
    intro:
      "Một mã tăng 10% nghe có vẻ tốt — nhưng nếu VN-Index tăng 15% cùng lúc thì tiền đang chảy sang chỗ khác. So tương đối quan trọng hơn so tuyệt đối.",
    lessons: [
      {
        id: "returns",
        name: "Lợi suất 1 tuần → 1 năm",
        keys: ["return_1w", "return_1m", "return_3m", "return_6m", "return_1y"],
        role: "reference",
        simple: "Giá đã thay đổi bao nhiêu % so với 1 tuần / 1 tháng / 3 tháng / 6 tháng / 1 năm trước.",
        reading: [
          { range: "Dương", meaning: "Giá cao hơn thời điểm đó", tone: "good" },
          { range: "Âm", meaning: "Giá thấp hơn thời điểm đó", tone: "bad" },
        ],
        pitfall:
          "Đọc nhiều khung cùng lúc: 1 năm âm nhưng 1 tháng dương có thể là đang hồi phục; 1 năm dương nhưng 1 tháng âm có thể là đang điều chỉnh. Đã tính trên giá điều chỉnh cổ tức.",
      },
      {
        id: "rs-score",
        name: "RS score 3m / 6m — sức mạnh tương đối",
        keys: ["rs_score_3m", "rs_score_6m"],
        role: "score",
        simple:
          "Lợi suất của mã TRỪ ĐI lợi suất của chỉ số thị trường (VN-Index với mã VN) trong cùng kỳ.",
        analogy: "Không hỏi “bạn chạy nhanh không” mà hỏi “bạn có nhanh hơn cả đoàn không”.",
        reading: [
          { range: "Dương", meaning: "Mạnh hơn thị trường — dòng tiền đang ưu tiên mã này", tone: "good" },
          { range: "Quanh 0", meaning: "Đi cùng thị trường", tone: "neutral" },
          { range: "Âm", meaning: "Yếu hơn thị trường, kể cả khi giá vẫn tăng", tone: "bad" },
        ],
        inQuantX:
          "Mã VN: RS score 6 tháng > 0 được +25 điểm position. Mã quốc tế: cần thêm RS rank 6 tháng ≥ 70.",
      },
      {
        id: "rs-rank",
        name: "RS rank 3m / 6m — thứ hạng",
        keys: ["rs_rank_3m", "rs_rank_6m"],
        role: "score",
        simple:
          "Xếp hạng RS score của mã so với tất cả các mã cùng thị trường, thang 0–100. 70 nghĩa là mạnh hơn 70% số mã.",
        reading: [
          { range: "Từ 70 trở lên", meaning: "Nhóm dẫn đầu thị trường", tone: "good" },
          { range: "30 – 70", meaning: "Nhóm giữa", tone: "neutral" },
          { range: "Dưới 30", meaning: "Nhóm yếu nhất", tone: "bad" },
        ],
        inQuantX: "Chỉ dùng cho thị trường quốc tế (US/HK/SG/JP): RS score 6m > 0 VÀ RS rank 6m ≥ 70 mới được +25 điểm.",
      },
    ],
  },
  {
    id: "rui-ro",
    title: "Rủi ro",
    question: "Nếu sai thì có thể mất bao nhiêu?",
    intro:
      "Nhóm này không giúp tìm mã tăng — nó giúp tránh mã nguy hiểm. Phần lớn các chỉ số ở đây là BỘ LỌC: vi phạm là bị loại thẳng, điểm kỹ thuật đẹp đến đâu cũng không cứu được.",
    lessons: [
      {
        id: "volatility",
        name: "Độ biến động (volatility)",
        keys: ["volatility_20d", "volatility_60d", "ann_volatility_20d"],
        role: "filter",
        simple:
          "Mức dao động giá trung bình mỗi ngày (độ lệch chuẩn của lợi suất ngày). Đo mức độ “sóng gió”, không đo hướng.",
        reading: [
          { range: "Dưới 1,5%/ngày (~25%/năm)", meaning: "Hiền, dao động ít", tone: "good" },
          { range: "1,5 – 3%/ngày", meaning: "Bình thường với cổ phiếu VN", tone: "neutral" },
          { range: "Trên 5%/ngày (~80%/năm)", meaning: "Cực kỳ sóng gió — bị loại", tone: "bad" },
        ],
        inQuantX:
          "Bộ lọc: biến động 60 phiên quy ra năm > 80% thì loại khỏi BUY/WATCH. Với mã quốc tế còn có điều kiện chấm điểm: < 60%/năm.",
        pitfall:
          "Ô “Volatility 20d/60d” trên app là con số MỖI NGÀY (ví dụ 1,9%). Muốn ra con số theo năm thì nhân khoảng 16 (√252) → ~30%/năm. Ô “Ann. volatility 20d” thì đã là con số theo năm.",
      },
      {
        id: "atr",
        name: "ATR 14 / ATR %",
        keys: ["atr_14", "atr_pct"],
        role: "reference",
        simple:
          "Biên độ dao động trung bình một phiên (từ thấp nhất đến cao nhất) trong 14 phiên. ATR tính bằng tiền; ATR % là ATR chia cho giá.",
        reading: [
          { range: "ATR % thấp (dưới 2%)", meaning: "Mỗi phiên giá chỉ nhích ít", tone: "good" },
          { range: "ATR % cao (trên 5%)", meaning: "Mỗi phiên giá có thể chạy rất xa", tone: "bad" },
        ],
        inQuantX:
          "Không chấm điểm. Rất hữu ích khi tự đặt cắt lỗ: đặt stop cách giá mua khoảng 2 × ATR để không bị “quét” bởi dao động bình thường.",
      },
      {
        id: "bollinger",
        name: "Dải Bollinger (upper / middle / lower, %B, width)",
        keys: ["bb_upper", "bb_middle", "bb_lower", "bb_pct_b", "bb_width"],
        role: "reference",
        simple:
          "Một “hành lang” quanh đường trung bình 20 phiên. Thị trường càng sóng gió, hành lang càng rộng. %B cho biết giá đang ở đâu trong hành lang.",
        reading: [
          { range: "%B gần 0", meaning: "Giá sát mép dưới hành lang", tone: "neutral" },
          { range: "%B quanh 0,5", meaning: "Giá ở giữa", tone: "neutral" },
          { range: "%B gần 1", meaning: "Giá sát mép trên hành lang", tone: "neutral" },
          { range: "Width rất hẹp", meaning: "Thị trường đang “nén” — thường trước một cú chạy mạnh (hướng nào thì chưa biết)", tone: "neutral" },
        ],
        pitfall: "%B là số thập phân 0–1, không phải phần trăm lợi suất. Có thể vượt ra ngoài 0–1 khi giá phá hành lang.",
      },
      {
        id: "drawdown",
        name: "Đỉnh / đáy 52 tuần & mức sụt giảm",
        keys: [
          "rolling_high_252d",
          "rolling_low_252d",
          "distance_52w_high",
          "distance_52w_low",
          "current_drawdown",
          "max_drawdown_252d",
        ],
        role: "filter",
        simple:
          "Giá hiện tại cách đỉnh cao nhất và đáy thấp nhất trong 1 năm qua bao xa. Drawdown = đang thấp hơn đỉnh bao nhiêu %.",
        analogy: "Nếu bạn đang ở −50%, giá phải tăng +100% mới về lại đỉnh cũ. Càng sâu càng khó hồi.",
        reading: [
          { range: "0% đến −15% so với đỉnh", meaning: "Gần đỉnh — mã khoẻ", tone: "good" },
          { range: "−15% đến −40%", meaning: "Đang điều chỉnh đáng kể", tone: "neutral" },
          { range: "Sâu hơn −40%", meaning: "Hư hại nặng", tone: "bad" },
        ],
        inQuantX:
          "Hai bộ lọc: drawdown hiện tại < −50% → loại. Cách đỉnh 52 tuần < −40% VÀ giá dưới EMA 200 cùng lúc → loại. Mã quốc tế còn cần cách đỉnh > −25% để được điểm “rủi ro chấp nhận được”.",
      },
      {
        id: "flags",
        name: "Cờ bất thường & chất lượng dữ liệu",
        keys: ["gap_pct", "abnormal_return_flag", "abnormal_volume_flag", "data_quality_flag"],
        role: "filter",
        simple: "Những ô Có/Không báo hiệu “hôm nay có chuyện lạ” hoặc “dữ liệu mã này không đáng tin”.",
        reading: [
          { range: "Abnormal return = Có", meaning: "Giá đổi hơn 10% trong một phiên", tone: "bad" },
          { range: "Abnormal volume = Có", meaning: "Khối lượng gấp hơn 5 lần trung bình 20 phiên", tone: "bad" },
          { range: "Data quality flag = Có", meaning: "Gap hơn 20%, giá đứng im nhiều phiên, hoặc gần như không ai giao dịch", tone: "bad" },
          { range: "Gap %", meaning: "Giá mở cửa chênh bao nhiêu so với giá đóng cửa hôm trước", tone: "neutral" },
        ],
        inQuantX:
          "Bộ lọc: data quality = Có → loại. Abnormal return VÀ abnormal volume cùng Có trong ngày → loại (thường là có tin lớn, chờ thị trường tiêu hoá đã).",
      },
    ],
  },
  {
    id: "dong-tien",
    title: "Dòng tiền & thanh khoản",
    question: "Có đủ người mua bán để vào – ra dễ dàng không?",
    intro:
      "Một mã tín hiệu đẹp mà mỗi ngày chỉ giao dịch vài trăm triệu thì lệnh của bạn sẽ tự đẩy giá lên khi mua và đạp giá xuống khi bán. Thanh khoản là điều kiện tiên quyết.",
    lessons: [
      {
        id: "avg-value",
        name: "Giá trị giao dịch bình quân 20 / 60 phiên",
        keys: ["avg_value_20d", "avg_value_60d"],
        role: "filter",
        simple: "Trung bình mỗi ngày có bao nhiêu TIỀN (giá × khối lượng) được giao dịch qua mã này.",
        reading: [
          { range: "Dưới 2 tỷ/ngày (VN)", meaning: "Quá kém thanh khoản — bị loại", tone: "bad" },
          { range: "2 – 10 tỷ/ngày", meaning: "Đủ cho tài khoản cá nhân, cần cẩn thận lệnh lớn", tone: "neutral" },
          { range: "Trên 10 tỷ/ngày", meaning: "Thanh khoản tốt", tone: "good" },
        ],
        inQuantX:
          "Bộ lọc: giá trị giao dịch 20 phiên dưới ngưỡng thị trường → loại. VN 2 tỷ đồng · US 5 triệu USD · HK 10 triệu HKD · SG 1 triệu SGD · JP 100 triệu JPY.",
      },
      {
        id: "avg-volume",
        name: "Khối lượng bình quân & volume ratio",
        keys: ["avg_volume_20d", "avg_volume_60d", "volume_ratio_20d"],
        role: "reference",
        simple:
          "Khối lượng = số CỔ PHIẾU (không phải tiền). Volume ratio = khối lượng hôm nay chia cho trung bình 20 phiên.",
        reading: [
          { range: "Ratio dưới 0,5", meaning: "Hôm nay rất ít người quan tâm", tone: "neutral" },
          { range: "Ratio quanh 1", meaning: "Bình thường", tone: "neutral" },
          { range: "Ratio trên 2", meaning: "Dòng tiền đổ vào bất thường — xem giá tăng hay giảm để biết ai đang thắng", tone: "neutral" },
        ],
        pitfall: "Giá tăng mà khối lượng thấp = tăng thiếu lực, dễ quay đầu. Giá tăng kèm khối lượng cao = có tiền thật đứng sau.",
      },
      {
        id: "obv-mfi-vwap",
        name: "OBV, MFI 14, VWAP 20",
        keys: ["obv", "mfi_14", "vwap_20d"],
        role: "reference",
        simple:
          "OBV cộng dồn khối lượng phiên tăng, trừ khối lượng phiên giảm. MFI giống RSI nhưng tính cả khối lượng (0–100). VWAP là giá trung bình có trọng số khối lượng — “giá vốn trung bình” của thị trường 20 phiên qua.",
        reading: [
          { range: "OBV đi lên", meaning: "Tiền đang tích luỹ vào mã (chỉ nhìn HƯỚNG, con số tuyệt đối vô nghĩa)", tone: "good" },
          { range: "MFI trên 80 / dưới 20", meaning: "Quá mua / quá bán có xác nhận bằng khối lượng", tone: "neutral" },
          { range: "Giá trên VWAP", meaning: "Đa số người mua 20 phiên qua đang có lãi", tone: "good" },
        ],
      },
    ],
  },
  {
    id: "co-tuc",
    title: "Cổ tức",
    question: "Cầm mã này có được trả tiền đều đặn không?",
    intro:
      "Với thị trường VN, QuantX ưu tiên mã trả cổ tức tốt (biến thể “income”). Cổ tức tiền mặt cao hơn lãi suất phi rủi ro nghĩa là chỉ cần giữ giá đi ngang đã có lời hơn gửi tiết kiệm.",
    lessons: [
      {
        id: "dividend",
        name: "Dividend yield & yield vs risk-free",
        keys: ["dividend_yield", "yield_vs_rfr", "yield_above_rfr_flag"],
        role: "score",
        simple:
          "Dividend yield = tổng cổ tức tiền mặt 12 tháng qua chia cho giá. Yield vs risk-free = dividend yield trừ lãi suất phi rủi ro (VN đang dùng 4,8%).",
        reading: [
          { range: "Yield vs risk-free dương", meaning: "Cổ tức cao hơn lãi suất phi rủi ro", tone: "good" },
          { range: "Yield vs risk-free âm", meaning: "Cổ tức thấp hơn — giữ mã chỉ để chờ tăng giá", tone: "bad" },
        ],
        inQuantX: "Chỉ mã VN: yield vs risk-free > 0 được +25 điểm position.",
        pitfall:
          "Lưu ý (10/2026): app chưa nạp dữ liệu cổ tức, nên MỌI mã VN đang hiện yield = 0 và yield vs risk-free = −4,8. Đây là thiếu dữ liệu, không phải mã đó không trả cổ tức.",
      },
    ],
  },
];

/** One row of the "how QuantX scores" checklist. */
export interface ScoreRule {
  label: string;
  plain: string;
  lessonId: string;
}

export const SWING_RULES: ScoreRule[] = [
  { label: "RSI nghỉ lấy hơi", plain: "RSI 14 nằm trong 40 – 60", lessonId: "rsi" },
  { label: "MACD vừa đảo chiều", plain: "Histogram vừa chuyển từ âm sang dương ngay phiên này", lessonId: "macd" },
  { label: "Stochastic bật đáy", plain: "%K vừa cắt lên %D, 3 phiên gần nhất từng dưới 20", lessonId: "stochastic" },
  { label: "Giá trên EMA 20", plain: "Giá đóng cửa cao hơn đường trung bình 1 tháng", lessonId: "ema" },
];

export const POSITION_RULES_VN: ScoreRule[] = [
  { label: "EMA xếp hàng tăng", plain: "EMA 20 > EMA 50 > EMA 200", lessonId: "ema-alignment" },
  { label: "Xu hướng đủ mạnh", plain: "ADX 14 > 25", lessonId: "adx" },
  { label: "Mạnh hơn VN-Index", plain: "RS score 6 tháng > 0", lessonId: "rs-score" },
  { label: "Cổ tức hơn lãi tiết kiệm", plain: "Yield vs risk-free > 0", lessonId: "dividend" },
];

export const POSITION_RULES_GLOBAL: ScoreRule[] = [
  { label: "EMA xếp hàng tăng", plain: "EMA 20 > EMA 50 > EMA 200", lessonId: "ema-alignment" },
  { label: "Xu hướng đủ mạnh", plain: "ADX 14 > 25", lessonId: "adx" },
  { label: "Thuộc nhóm dẫn đầu", plain: "RS score 6m > 0 và RS rank 6m ≥ 70", lessonId: "rs-rank" },
  { label: "Rủi ro chấp nhận được", plain: "Biến động < 60%/năm và cách đỉnh 52 tuần > −25%", lessonId: "volatility" },
];

export const HARD_FILTERS: ScoreRule[] = [
  { label: "Thanh khoản quá thấp", plain: "Giá trị giao dịch 20 phiên dưới ngưỡng (VN: 2 tỷ/ngày)", lessonId: "avg-value" },
  { label: "Dữ liệu không đáng tin", plain: "Data quality flag = Có", lessonId: "flags" },
  { label: "Gãy xu hướng dài hạn", plain: "Cách đỉnh 52 tuần < −40% và giá dưới EMA 200", lessonId: "drawdown" },
  { label: "Sụt quá sâu", plain: "Đang thấp hơn đỉnh hơn 50%", lessonId: "drawdown" },
  { label: "Quá sóng gió", plain: "Biến động 60 phiên > 80%/năm", lessonId: "volatility" },
  { label: "Có biến hôm nay", plain: "Giá đổi > 10% và khối lượng > 5 lần bình thường cùng ngày", lessonId: "flags" },
];

/** Indicator column key → lesson anchor, for "Học thêm" links from the stock screen. */
export const LESSON_ID_BY_KEY: Record<string, string> = Object.fromEntries(
  CHAPTERS.flatMap((chapter) =>
    chapter.lessons.flatMap((lesson) => lesson.keys.map((key) => [key, lesson.id] as const))
  )
);
