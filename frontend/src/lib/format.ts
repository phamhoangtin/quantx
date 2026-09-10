/**
 * Number formatting utilities — front_end.md §2 ("Quy ước hiển thị số").
 *
 * Pure formatters only. No business logic here (front_end.md §0.1): nothing
 * in this file decides BUY/WATCH/AVOID, computes a score, or evaluates a
 * threshold — it only turns numbers the backend already computed into the
 * strings the UI shows.
 */

const EM_DASH = "—";
/** Real minus sign (U+2212), never a hyphen-minus. */
const MINUS_SIGN = "−";

function isNullish(value: unknown): value is null | undefined {
  return (
    value === null ||
    value === undefined ||
    (typeof value === "number" && Number.isNaN(value))
  );
}

/**
 * Đơn vị hiển thị giá VN — **nghìn đồng**.
 *
 * Backend luôn trả VND thật (serving layer đã nhân `PRICE_SCALE`, xem
 * `app/services/units.py`); UI chia lại cho 1000 vì đó là cách người Việt đọc
 * bảng giá: `18000` → `18`, `71600` → `71,6`.
 *
 * Đây là quy ước TRÌNH BÀY, không phải business logic (front_end.md §0.1):
 * giá trị đã chia chỉ đi thẳng ra string, không có phép tính nào ăn theo nó.
 * Mọi so sánh/ngưỡng vẫn làm ở backend trên VND thật.
 */
export const VN_PRICE_UNIT = 1000;

/** Nhãn đơn vị đi kèm khi hiển thị giá — dùng cho caption/tooltip. */
export const VN_PRICE_UNIT_LABEL = "nghìn đ";

/**
 * VN price theo đơn vị nghìn đồng, e.g. `118,4` — dấu phẩy thập phân, tối đa
 * 2 chữ số (bước giá VN nhỏ nhất là 10đ = 0,01 nghìn). Null/undefined → `—`.
 */
export function formatPriceVN(value: number | null | undefined): string {
  if (isNullish(value)) return EM_DASH;
  return new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 }).format(
    value / VN_PRICE_UNIT
  );
}

// ─────────────────────────────────────────────────────────────────────────────
// Money formatting THEO THỊ TRƯỜNG.
//
// Backend luôn trả tiền ở đơn vị bản địa của sàn: VN → VND thật (serving layer
// đã nhân PRICE_SCALE), US → USD, HK → HKD, SG → SGD, JP → JPY. VN có thêm quy
// ước hiển thị riêng: chia 1000 để đọc theo "nghìn đồng". Các sàn khác hiển thị
// thẳng theo ký hiệu tiền tệ. KHÔNG quy đổi tỷ giá ở FE — mỗi sàn một đơn vị.
// ─────────────────────────────────────────────────────────────────────────────
interface MarketMoney {
  locale: string;
  /** Chia giá cho số này trước khi hiển thị (chỉ VN = 1000). */
  divide: number;
  /** Số chữ số thập phân mặc định cho giá. */
  decimals: number;
  /** Ký hiệu đứng trước số ở dạng rút gọn (`$412M`, `71,6` cho VN). */
  symbol: string;
  /** Nhãn đơn vị cho caption/tooltip. */
  unitLabel: string;
  /** Hậu tố rút gọn [1e9, 1e6, 1e3]. */
  big: [string, string, string];
}

const MARKET_MONEY: Record<string, MarketMoney> = {
  VN: {
    locale: "vi-VN",
    divide: VN_PRICE_UNIT,
    decimals: 2,
    symbol: "",
    unitLabel: VN_PRICE_UNIT_LABEL,
    big: ["tỷ", "triệu", "nghìn"],
  },
  US: {
    locale: "en-US",
    divide: 1,
    decimals: 2,
    symbol: "$",
    unitLabel: "USD",
    big: ["B", "M", "K"],
  },
  HK: {
    locale: "en-HK",
    divide: 1,
    decimals: 2,
    symbol: "HK$",
    unitLabel: "HKD",
    big: ["B", "M", "K"],
  },
  SG: {
    locale: "en-SG",
    divide: 1,
    decimals: 2,
    symbol: "S$",
    unitLabel: "SGD",
    big: ["B", "M", "K"],
  },
  JP: {
    locale: "ja-JP",
    divide: 1,
    decimals: 0,
    symbol: "¥",
    unitLabel: "JPY",
    big: ["B", "M", "K"],
  },
};

/** Config tiền tệ cho một sàn — rơi về VN nếu market lạ/thiếu. */
export function marketMoney(market: string | null | undefined): MarketMoney {
  return MARKET_MONEY[(market ?? "VN").toUpperCase()] ?? MARKET_MONEY.VN;
}

/** Hệ số chia giá khi hiển thị (VN = 1000, còn lại = 1). */
export function priceDivisor(market: string | null | undefined): number {
  return marketMoney(market).divide;
}

/** Nhãn đơn vị tiền cho caption ("nghìn đ" / "USD" / ...). */
export function moneyUnitLabel(market: string | null | undefined): string {
  return marketMoney(market).unitLabel;
}

/**
 * Giá theo đơn vị của sàn. VN: chia 1000, dấu phẩy thập phân, không ký hiệu
 * (`71,6`). Sàn khác: `Intl` currency (`$184.25`, `¥1,234`). Null → `—`.
 */
export function formatMoney(
  value: number | null | undefined,
  market: string | null | undefined,
  { decimals }: { decimals?: number } = {}
): string {
  if (isNullish(value)) return EM_DASH;
  const m = marketMoney(market);
  const maxFrac = decimals ?? m.decimals;

  if (m.divide !== 1) {
    return new Intl.NumberFormat(m.locale, {
      maximumFractionDigits: maxFrac,
    }).format(value / m.divide);
  }

  const currency = m.unitLabel;
  try {
    return new Intl.NumberFormat(m.locale, {
      style: "currency",
      currency,
      maximumFractionDigits: maxFrac,
      minimumFractionDigits: 0,
    }).format(value);
  } catch {
    // currency code không hợp lệ → rơi về số + ký hiệu tự đặt
    return `${m.symbol}${new Intl.NumberFormat(m.locale, {
      maximumFractionDigits: maxFrac,
    }).format(value)}`;
  }
}

/**
 * Tiền lớn dạng rút gọn theo sàn: VN `412 tỷ` / `380 triệu`; sàn khác
 * `$1.2B` / `S$45M`. `value` là số tiền bản địa. Null → `—`.
 */
export function formatLargeMoney(
  value: number | null | undefined,
  market: string | null | undefined
): string {
  if (isNullish(value)) return EM_DASH;
  const m = marketMoney(market);
  const abs = Math.abs(value);
  const sign = value < 0 ? MINUS_SIGN : "";
  const [b, mil, k] = m.big;
  const sep = m.divide !== 1 ? " " : "";
  const pre = m.divide !== 1 ? "" : m.symbol;

  if (abs >= 1_000_000_000) return `${sign}${pre}${formatRounded(abs / 1_000_000_000)}${sep}${b}`;
  if (abs >= 1_000_000) return `${sign}${pre}${formatRounded(abs / 1_000_000)}${sep}${mil}`;
  if (abs >= 1_000) return `${sign}${pre}${formatRounded(abs / 1_000)}${sep}${k}`;
  return `${sign}${pre}${formatRounded(abs)}`;
}

/**
 * Percent, e.g. `+1,72%` / `−3,28%`. `value` is a fraction (0.0172 = 1.72%),
 * matching how returns are stored in `indicator_daily` / `signal_daily`.
 * Comma decimal separator, real minus sign, `signDisplay: exceptZero` (0 gets
 * no sign). Null/undefined → `—`.
 */
export function formatPercent(
  value: number | null | undefined,
  { decimals = 2 }: { decimals?: number } = {}
): string {
  if (isNullish(value)) return EM_DASH;
  const formatted = new Intl.NumberFormat("vi-VN", {
    style: "percent",
    signDisplay: "exceptZero",
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
  return formatted.replace("-", MINUS_SIGN);
}

/**
 * Large VND values, e.g. `412 tỷ`, `380 triệu` — never a raw number like
 * `412000000000`. Tiers: tỷ (≥1e9) → triệu (≥1e6) → nghìn (≥1e3) → raw.
 * Rounded to 1 decimal, trailing `,0` dropped. Null/undefined → `—`.
 */
export function formatLargeValue(value: number | null | undefined): string {
  if (isNullish(value)) return EM_DASH;
  const abs = Math.abs(value);
  const sign = value < 0 ? MINUS_SIGN : "";

  if (abs >= 1_000_000_000) {
    return `${sign}${formatRounded(abs / 1_000_000_000)} tỷ`;
  }
  if (abs >= 1_000_000) {
    return `${sign}${formatRounded(abs / 1_000_000)} triệu`;
  }
  if (abs >= 1_000) {
    return `${sign}${formatRounded(abs / 1_000)} nghìn`;
  }
  return `${sign}${formatRounded(abs)}`;
}

function formatRounded(n: number): string {
  const rounded = Math.round(n * 10) / 10;
  const hasDecimal = !Number.isInteger(rounded);
  return new Intl.NumberFormat("vi-VN", {
    minimumFractionDigits: hasDecimal ? 1 : 0,
    maximumFractionDigits: 1,
  }).format(rounded);
}

/**
 * Score (composite / swing / position) — always an integer. Null/undefined
 * → `—`, never `0`.
 */
export function formatScore(
  value: number | string | null | undefined
): string {
  // Chấp nhận cả string: `/api/signals/today` trả số (`65.0`) nhưng
  // `/api/stock/{ticker}/signal` pass-through Decimal của DuckDB nên ra chuỗi
  // (`"25.00"`). Ép kiểu ở đây để mọi chỗ gọi khỏi phải biết khác biệt đó.
  const n = typeof value === "string" ? Number(value) : value;
  if (isNullish(n)) return EM_DASH;
  return new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 }).format(
    Math.round(n)
  );
}

/**
 * Generic decimal number for indicator values (RSI, ADX, EMA...), e.g.
 * `54,2`, `18,3`. Comma decimal separator. Null/undefined → `—`.
 */
export function formatNumber(
  value: number | null | undefined,
  { decimals = 1 }: { decimals?: number } = {}
): string {
  if (isNullish(value)) return EM_DASH;
  return new Intl.NumberFormat("vi-VN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

/**
 * Generic thousands-grouped integer — quantity, holding days, counts. Same
 * shape as `formatPriceVN` but named for its actual use (not a price).
 * Null/undefined → `—`.
 */
export function formatInt(value: number | null | undefined): string {
  if (isNullish(value)) return EM_DASH;
  return new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 }).format(
    Math.round(value)
  );
}

/**
 * Plain (unsigned) percent — for magnitudes like "share of portfolio"
 * (e.g. `sleeve.cap_pct`), not directional returns. No forced `+`, since
 * a proportion isn't a gain. Real minus sign if ever negative.
 * Null/undefined → `—`.
 */
export function formatPercentPlain(
  value: number | null | undefined,
  { decimals = 2 }: { decimals?: number } = {}
): string {
  if (isNullish(value)) return EM_DASH;
  const formatted = new Intl.NumberFormat("vi-VN", {
    style: "percent",
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
  return formatted.replace("-", MINUS_SIGN);
}

/**
 * ISO date string (`YYYY-MM-DD`, as sent by the backend) → `dd/mm/yyyy`.
 * Null/undefined → `—`. Does not parse/validate arbitrary date strings —
 * backend dates only.
 */
export function formatDateVN(value: string | null | undefined): string {
  if (isNullish(value) || value === "") return EM_DASH;
  const date = new Date(`${value}T00:00:00`);
  if (Number.isNaN(date.getTime())) return EM_DASH;
  return new Intl.DateTimeFormat("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(date);
}

/**
 * Boolean indicator flag (`trend_alignment_flag`, `data_quality_flag`...) →
 * `đúng` / `sai`. Null/undefined → `—`.
 */
export function formatBool(value: boolean | null | undefined): string {
  if (isNullish(value)) return EM_DASH;
  return value ? "đúng" : "sai";
}

/** Shared null/missing placeholder, exported for non-numeric fields too. */
export { EM_DASH };
