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
 * VN price, e.g. `118.400` — dot thousands separator, no decimals.
 * Null/undefined → `—`.
 */
export function formatPriceVN(value: number | null | undefined): string {
  if (isNullish(value)) return EM_DASH;
  return new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 }).format(
    value
  );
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
export function formatScore(value: number | null | undefined): string {
  if (isNullish(value)) return EM_DASH;
  return new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 }).format(
    Math.round(value)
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
