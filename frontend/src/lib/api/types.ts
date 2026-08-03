/**
 * Types for `GET /api/portfolio` — mirrors `app/api/routes/portfolio.py`
 * (`PortfolioOut` and friends) field-for-field, including nullability. Do not
 * add fields the backend doesn't send, and do not compute derived fields here
 * (e.g. `entitlement_breach` is server-computed — render it, never recompute
 * it — front_end.md §5.3).
 *
 * `bucket` is typed as the `Bucket` union — the DB CHECK on
 * `portfolio_position.bucket` genuinely restricts it to `"core"|"sleeve"`, so
 * the union is the honest type. But a TS union is erased at runtime: nothing
 * stops bad data from putting something else there and shipping it through
 * JSON. `lib/portfolio/bucket.ts`'s `isKnownBucket` is the real runtime check
 * — components and pages must use it instead of trusting this type alone.
 */

export type Bucket = "core" | "sleeve";

export type CapStatus = "ok" | "warn" | "breach" | "unknown";

export interface PortfolioPosition {
  id: number;
  ticker: string;
  market: string | null;
  bucket: Bucket;
  strategy_type: string | null;
  status: string | null;
  entry_date: string | null;
  entry_price: number | null;
  quantity: number | null;
  stop_loss: number | null;
  target_price: number | null;
  exit_date: string | null;
  exit_price: number | null;
  notes: string | null;
  last_close: number | null;
  last_price_date: string | null;
  market_value: number | null;
  cost_basis: number | null;
  unrealized_pnl: number | null;
  unrealized_pnl_pct: number | null;
  realized_pnl: number | null;
  holding_days: number | null;
  /**
   * Server-computed: sleeve + open + held past the backend's
   * `SLEEVE_HOLDING_ALARM_DAYS`. Render it, never re-derive the threshold here.
   */
  holding_period_alarm: boolean;
}

/**
 * Shared shape for both `totals` (bucket: "all") and each entry in `buckets`
 * — `BucketTotalsOut` in the backend. The four money/count fields are always
 * a number (sums default to 0.0 server-side), never null.
 */
export interface PortfolioBucketSummary {
  bucket: string;
  position_count: number;
  open_count: number;
  market_value: number;
  cost_basis: number;
  unrealized_pnl: number;
  realized_pnl: number;
}

/** `entitlement_sources` — event_type breakdown from `sleeve_capital_ledger`, plus derived `sleeve_realized_pnl`. */
export type SleeveEntitlementSources = Record<string, number>;

export interface PortfolioSleeveSummary {
  /** Exposure — market value of open sleeve positions. Denominator for cap_pct. */
  sleeve_mv: number;
  /** Funding — cost basis of open sleeve positions. Denominator for entitlement_breach. */
  sleeve_cost_basis: number;
  total_mv: number;
  /** null when total_mv is 0 (division by zero) — render "—", cap_status will be "unknown". */
  cap_pct: number | null;
  cap_status: CapStatus;
  /** null when sleeve_capital_ledger doesn't exist yet (migration pending). */
  entitlement: number | null;
  /** Server-computed: sleeve_cost_basis > entitlement. Render, never recompute. */
  entitlement_breach: boolean | null;
  entitlement_headroom: number | null;
  entitlement_sources: SleeveEntitlementSources;
}

export interface PortfolioSchemaStatus {
  bucket_column: boolean;
  sleeve_ledger: boolean;
  reclassification_log: boolean;
  migration_pending: boolean;
  notes: string[];
}

export interface PortfolioResponse {
  as_of: string | null;
  markets: string[];
  positions: PortfolioPosition[];
  totals: PortfolioBucketSummary;
  buckets: Record<string, PortfolioBucketSummary>;
  sleeve: PortfolioSleeveSummary;
  schema_status: PortfolioSchemaStatus;
  warnings: string[];
}

/**
 * Types for `GET /api/signals/today` — mirrors `app/api/routes/signals.py`
 * (`TodaySignalsOut`/`SignalOut`). `score_components` and `llm_explanation`
 * are declared (pass-through, present in the payload) but front_end.md's
 * current instructions say NOT to render them on the Today screen — the
 * scorer is being redesigned (Phase D). Don't read them in any component.
 */
export interface SignalToday {
  ticker: string;
  name: string | null;
  market: string | null;
  signal_date: string;
  swing_score: number | null;
  position_score: number | null;
  composite_score: number | null;
  recommendation: string | null;
  score_components: Record<string, unknown>;
  llm_explanation: string | null;
  /** Price AT `signal_date` (raw), NOT the latest price. Null if that session has no price. */
  close: number | null;
  prev_close: number | null;
  change_pct: number | null;
  price_date: string | null;
}

export interface TodaySignalsResponse {
  as_of: string | null;
  requested_date: string | null;
  market: string | null;
  recommendations: string[];
  count: number;
  signals: SignalToday[];
  warnings: string[];
}

/**
 * Types for `GET /api/stock/{ticker}` and friends — mirrors
 * `app/api/routes/stock.py`.
 */
export interface PriceBar {
  trade_date: string;
  open: number | null;
  high: number | null;
  low: number | null;
  /** RAW close — use this for the chart, never `adj_close` (AGENTS.md). */
  close: number | null;
  /** Adjusted — for indicators only, do not chart it. */
  adj_close: number | null;
  volume: number | null;
}

export interface LatestPrice extends PriceBar {
  prev_close: number | null;
  change_pct: number | null;
}

export interface StockSummary {
  ticker: string;
  market: string | null;
  name: string | null;
  sector: string | null;
  benchmark: string | null;
  active: boolean;
  /** Date of `price` below — the PRICE as-of, distinct from the indicators as_of. */
  as_of: string | null;
  price: LatestPrice | null;
}

export interface StockPricesResponse {
  ticker: string;
  count: number;
  start: string | null;
  end: string | null;
  truncated: boolean;
  prices: PriceBar[];
}

export interface StockIndicatorsResponse {
  ticker: string;
  /** Date the indicator row is actually from — distinct from the price as_of (§7). */
  as_of: string | null;
  requested_date: string | null;
  /** Raw `indicator_daily` row (~59 columns), pass-through. */
  indicators: Record<string, unknown>;
  /** Cross-sectional percentile for a subset of columns (0-100), e.g. { volatility_60d: 22 }. */
  percentiles: Record<string, number | null>;
  warnings: string[];
}

/**
 * `signal` pass-through shape — mirrors `SignalRepository.get_asof`'s dict.
 * `score_components` and `llm_explanation` are declared for type honesty but
 * MUST NOT be rendered this run (attribution/LLM tiers are out of scope
 * while the scorer is redesigned — front_end.md §4.1).
 */
export interface StockSignalData {
  ticker: string;
  signal_date: string;
  market: string | null;
  swing_score: number | null;
  position_score: number | null;
  composite_score: number | null;
  recommendation: string | null;
  score_components: Record<string, unknown>;
  llm_explanation: string | null;
}

export interface StockSignalResponse {
  ticker: string;
  as_of: string | null;
  requested_date: string | null;
  signal: StockSignalData | null;
  warnings: string[];
}
