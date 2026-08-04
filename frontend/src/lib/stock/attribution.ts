/**
 * Đọc `signal_daily.score_components` thành cấu trúc hiển thị được.
 *
 * ⚠️ ĐƠN VỊ — đọc trước khi sửa file này:
 * `score_components` là **pass-through nguyên trạng** từ DB (xem
 * `app/services/stock_service.py`), KHÔNG đi qua `app/services/units.py` như
 * `price`/`indicators`. Nghĩa là mọi con số mang đơn vị tiền trong đây vẫn ở
 * **nghìn-VND** y như DB:
 *   - `close`, `ema_20`, `ema_50`, `ema_200`, `macd_hist` → đã là nghìn đồng,
 *     hiển thị thẳng, TUYỆT ĐỐI không chia thêm 1000 (khác với `formatPriceVN`
 *     vốn nhận VND thật).
 *   - `avg_value_20d`, `liquidity_threshold` → cũng nghìn-VND, nên phải nhân
 *     1000 trước khi đưa vào `formatLargeValue` (hàm đó giả định VND thật).
 *
 * Không có business logic ở đây: pass/fail và điểm số đều do backend quyết,
 * file này chỉ gắn nhãn tiếng Việt + mô tả luật để người đọc tự đối chiếu.
 */

/** Một component chấm điểm, đã chuẩn hoá từ JSON. */
export interface ScoreComponent {
  /** Khoá gốc trong JSON, ví dụ `rsi_pullback`. */
  key: string;
  /** Nhãn tiếng Việt; rơi về `key` nếu chưa có trong bảng nhãn. */
  label: string;
  /** Luật quyết định pass/fail — text mô tả, không phải code chạy. */
  rule: string;
  passed: boolean;
  weight: number;
  /** Các số liệu thực backend đã dùng để chấm, giữ nguyên thứ tự khai báo. */
  metrics: { name: string; value: number }[];
}

export interface ScoreBlock {
  components: ScoreComponent[];
  total: number;
  /** Chỉ có ở block position: `income` (VN) hoặc `growth`. */
  variant?: string;
}

export interface FilterInfo {
  passed: boolean;
  failures: string[];
  details: { name: string; value: number }[];
}

export interface Attribution {
  swing: ScoreBlock | null;
  position: ScoreBlock | null;
  weights: { swing: number; position: number } | null;
  filters: FilterInfo | null;
}

const LABELS: Record<string, { label: string; rule: string }> = {
  // Swing
  rsi_pullback: { label: "RSI pullback", rule: "rsi_14 trong [40, 60]" },
  macd_hist_cross_positive: {
    label: "MACD hist cắt lên",
    rule: "hist > 0 và phiên trước ≤ 0",
  },
  stoch_oversold_cross: {
    label: "Stoch cắt lên từ quá bán",
    rule: "%K cắt lên %D, có phiên %K < 20 trong 3 phiên gần nhất",
  },
  close_above_ema20: { label: "Giá trên EMA20", rule: "close > ema_20" },
  // Position — chung
  ema_alignment: { label: "EMA xếp tầng", rule: "ema_20 > ema_50 > ema_200" },
  adx_strong: { label: "ADX mạnh", rule: "adx_14 > 25" },
  // Position — variant income (VN)
  rs_positive: { label: "RS dương", rule: "rs_score_6m > 0" },
  income_yield_vs_rfr_positive: {
    label: "Cổ tức vượt lãi suất phi rủi ro",
    rule: "yield_vs_rfr > 0",
  },
  // Position — variant growth (US/HK/SG/JP)
  rs_strong: { label: "RS mạnh", rule: "rs_score_6m > 0 và rs_rank_6m ≥ 70" },
  risk_acceptable: {
    label: "Rủi ro chấp nhận được",
    rule: "volatility_60d < 60% và distance_52w_high > −25%",
  },
};

/** Nhãn tiếng Việt cho lý do bị hard filter loại. */
export const FILTER_FAILURE_LABELS: Record<string, string> = {
  liquidity: "Thanh khoản dưới ngưỡng",
  data_quality: "Dữ liệu có vấn đề (giá đứng / volume = 0)",
  severe_downtrend: "Downtrend nặng (xa đỉnh 52w và dưới EMA200)",
  drawdown: "Sụt giảm quá 50% từ đỉnh",
  volatility: "Biến động năm > 80%",
  abnormal: "Giá và khối lượng bất thường cùng lúc",
};

/**
 * Trường mang đơn vị GIÁ MỘT CỔ PHIẾU. Trong `score_components` chúng đã ở
 * nghìn-VND sẵn → in thẳng, KHÔNG chia 1000 lần nữa.
 */
const PRICE_FIELDS = new Set([
  "close",
  "ema_20",
  "ema_50",
  "ema_200",
  "sma_50",
  "sma_200",
  "macd_hist",
  "bb_upper",
  "bb_middle",
  "bb_lower",
  "atr_14",
  "vwap_20d",
  "rolling_high_252d",
  "rolling_low_252d",
]);

/** Trường mang đơn vị TIỀN GỘP, cũng ở nghìn-VND → phải ×1000 để ra VND thật. */
const BIG_MONEY_FIELDS = new Set([
  "avg_value_20d",
  "avg_value_60d",
  "liquidity_threshold",
]);

/** Trường là tỉ lệ dạng phân số (0,32 = 32%). */
const FRACTION_FIELDS = new Set([
  "ann_volatility_60d",
  "ann_volatility_20d",
  "volatility_20d",
  "volatility_60d",
]);

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}

/** Phân loại đơn vị của một trường trong `score_components`. */
export function metricKind(
  name: string
): "price" | "big-money" | "fraction" | "plain" {
  if (PRICE_FIELDS.has(name)) return "price";
  if (BIG_MONEY_FIELDS.has(name)) return "big-money";
  if (FRACTION_FIELDS.has(name)) return "fraction";
  return "plain";
}

function toNumber(v: unknown): number | null {
  if (typeof v === "number" && Number.isFinite(v)) return v;
  if (typeof v === "string") {
    const n = Number(v);
    return Number.isFinite(n) ? n : null;
  }
  return null;
}

function parseBlock(raw: unknown): ScoreBlock | null {
  if (!isRecord(raw)) return null;

  const components: ScoreComponent[] = [];
  for (const [key, value] of Object.entries(raw)) {
    // `total` và `variant` là metadata của block, không phải component.
    if (key === "total" || key === "variant") continue;
    if (!isRecord(value)) continue;

    const meta = LABELS[key];
    const metrics: { name: string; value: number }[] = [];
    for (const [name, v] of Object.entries(value)) {
      if (name === "passed" || name === "weight") continue;
      const n = toNumber(v);
      if (n !== null) metrics.push({ name, value: n });
    }

    components.push({
      key,
      label: meta?.label ?? key,
      rule: meta?.rule ?? "—",
      passed: value.passed === true,
      weight: toNumber(value.weight) ?? 0,
      metrics,
    });
  }

  if (components.length === 0) return null;

  return {
    components,
    total: toNumber(raw.total) ?? 0,
    variant: typeof raw.variant === "string" ? raw.variant : undefined,
  };
}

/**
 * Chuyển `score_components` (Record<string, unknown>) thành cấu trúc đã kiểm
 * kiểu. Trả về `null` cho từng phần nếu payload thiếu — màn hình tự ẩn phần đó
 * thay vì vỡ.
 */
export function parseAttribution(raw: Record<string, unknown>): Attribution {
  const weightsRaw = raw.weights;
  const weights = isRecord(weightsRaw)
    ? {
        swing: toNumber(weightsRaw.swing) ?? 0,
        position: toNumber(weightsRaw.position) ?? 0,
      }
    : null;

  const detailsRaw = raw.filter_details;
  const details: { name: string; value: number }[] = [];
  if (isRecord(detailsRaw)) {
    for (const [name, v] of Object.entries(detailsRaw)) {
      const n = toNumber(v);
      if (n !== null) details.push({ name, value: n });
    }
  }

  const failuresRaw = raw.filter_failures;
  const failures = Array.isArray(failuresRaw)
    ? failuresRaw.filter((f): f is string => typeof f === "string")
    : [];

  const hasFilterInfo = "filters_passed" in raw || details.length > 0;

  return {
    swing: parseBlock(raw.swing),
    position: parseBlock(raw.position),
    weights,
    filters: hasFilterInfo
      ? { passed: raw.filters_passed === true, failures, details }
      : null,
  };
}
