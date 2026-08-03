/**
 * Chart range presets for the stock detail screen.
 *
 * Why this exists: `/api/stock/{ticker}/prices` with no `from` returns the
 * whole history — 2.687 bars / ~337 KB for FPT — and every one of those bars
 * has to be serialised into the RSC payload and re-parsed in the browser
 * before the chart draws. The backend answers in ~50ms; the wait was on the
 * wire and in hydration. A 1-year default cuts that ~10×.
 *
 * The window is anchored on the last trading day in the data (`as_of`), NOT on
 * `new Date()`: prices can be days behind, and anchoring on the wall clock
 * would silently shrink the window whenever the sync lags.
 */

export const CHART_RANGES = ["3M", "6M", "1Y", "3Y", "ALL"] as const;

export type ChartRange = (typeof CHART_RANGES)[number];

export const DEFAULT_CHART_RANGE: ChartRange = "1Y";

/** Calendar days back per preset. `ALL` means "no `from` param at all". */
const RANGE_DAYS: Record<Exclude<ChartRange, "ALL">, number> = {
  "3M": 92,
  "6M": 183,
  "1Y": 366,
  "3Y": 1096,
};

export function isChartRange(value: unknown): value is ChartRange {
  return (
    typeof value === "string" && CHART_RANGES.includes(value as ChartRange)
  );
}

/** Unknown/missing values fall back to the default instead of throwing. */
export function parseChartRange(value: string | string[] | undefined): ChartRange {
  const raw = Array.isArray(value) ? value[0] : value;
  return isChartRange(raw) ? raw : DEFAULT_CHART_RANGE;
}

/**
 * `from` date (YYYY-MM-DD) for a range, anchored on `anchorIso` (the latest
 * price date). Returns `undefined` for `ALL` and when there is no anchor —
 * both mean "let the backend decide", i.e. send no `from`.
 */
export function chartRangeFrom(
  range: ChartRange,
  anchorIso: string | null | undefined
): string | undefined {
  if (range === "ALL" || !anchorIso) return undefined;

  const anchor = new Date(`${anchorIso}T00:00:00Z`);
  if (Number.isNaN(anchor.getTime())) return undefined;

  anchor.setUTCDate(anchor.getUTCDate() - RANGE_DAYS[range]);
  return anchor.toISOString().slice(0, 10);
}

export const RANGE_LABELS: Record<ChartRange, string> = {
  "3M": "3 tháng",
  "6M": "6 tháng",
  "1Y": "1 năm",
  "3Y": "3 năm",
  ALL: "Toàn bộ",
};
