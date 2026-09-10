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
  /**
   * Điểm ở endpoint này là **chuỗi** (`"25.00"`), không phải số: route
   * pass-through nguyên trạng dict của `SignalRepository.get_asof`, mà DuckDB
   * DECIMAL → `Decimal` → JSON string. Khác với `/api/signals/today` (trả số).
   * Dùng `formatScore()` — nó nhận cả hai kiểu.
   */
  swing_score: number | string | null;
  position_score: number | string | null;
  composite_score: number | string | null;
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

/**
 * Types for `GET /api/symbols` — mirrors `app/api/routes/symbols.py`.
 * Metadata only: the search endpoint deliberately carries no price or score,
 * so a keystroke never costs a scan of `price_daily`.
 */
export interface SymbolSearchItem {
  ticker: string;
  market: string | null;
  name: string | null;
  sector: string | null;
}

export interface SymbolSearchResponse {
  query: string | null;
  count: number;
  symbols: SymbolSearchItem[];
}

/**
 * Types for `GET /api/backtest/runs` — mirrors `app/api/routes/backtest.py`.
 *
 * `params` is the run's JSON pass-through with the heavy `tickers` list
 * stripped server-side. It is `Record<string, unknown>` on purpose: the keys
 * differ per arm (arm c has `decile_table`, arm d has `variant_weights`), and
 * pretending otherwise would be a lie the type system can't defend.
 *
 * `excess_vs_benchmark` is server-computed (`total_return - benchmark_ret`).
 * Render it; do not recompute it here (front_end.md §0.1).
 */
export interface BacktestForwardStats {
  count: number;
  mean: number;
  median: number;
  std: number;
  pct_positive: number;
  hit_rate_vs_bench: number;
  p25: number;
  p75: number;
}

export interface BacktestRun {
  id: number;
  run_at: string | null;
  strategy_name: string | null;
  market: string | null;
  start_date: string | null;
  end_date: string | null;
  /** Percent already (e.g. -2.6966 = −2.70%), NOT a fraction. */
  total_return: number | null;
  cagr: number | null;
  sharpe_ratio: number | null;
  sortino_ratio: number | null;
  max_drawdown: number | null;
  win_rate: number | null;
  total_trades: number | null;
  excess_vs_benchmark: number | null;
  params: Record<string, unknown>;
}

export interface BacktestRunsResponse {
  count: number;
  latest_run_at: string | null;
  runs: BacktestRun[];
  warnings: string[];
}

/**
 * Types for `GET /api/watchlist` — mirrors `app/api/routes/watchlist.py`.
 *
 * `items` (the user's own list) and `suggestions` (the scorer's BUY/WATCH
 * cohort) are two separate arrays by design — see `watchlist_service`'s
 * docstring. Never merge them into one list in a component.
 *
 * Money fields are VND already normalised by the serving layer; `target_price`
 * is what the user typed (real VND). `change_pct` / `distance_to_target_pct`
 * are fractions (0.0172 = 1.72%), matching `formatPercent`.
 */
export interface WatchlistItem {
  id: number;
  ticker: string;
  name: string | null;
  market: string | null;
  added_date: string | null;
  note: string | null;
  target_price: number | null;
  close: number | null;
  prev_close: number | null;
  change_pct: number | null;
  price_date: string | null;
  signal_date: string | null;
  composite_score: number | null;
  recommendation: string | null;
  distance_to_target_pct: number | null;
}

export interface WatchlistSuggestion {
  ticker: string;
  name: string | null;
  market: string | null;
  composite_score: number | null;
  recommendation: string | null;
  signal_date: string | null;
  close: number | null;
  change_pct: number | null;
}

export interface WatchlistResponse {
  /** Price as-of and signal as-of differ (signals freeze @2026-05-07) — show both. */
  as_of_price: string | null;
  as_of_signal: string | null;
  count: number;
  items: WatchlistItem[];
  suggestions: WatchlistSuggestion[];
  warnings: string[];
}

/**
 * Types for `GET /api/markets` — mirrors `app/api/routes/markets.py`.
 * Dùng `currency` để FE format tiền theo đúng sàn (không quy đổi tỷ giá).
 */
export interface MarketConfigItem {
  market: string;
  currency: string | null;
  benchmark: string | null;
  scoring_variant: string | null;
  liquidity_threshold: number | null;
  risk_free_rate: number;
}

export interface MarketsResponse {
  count: number;
  markets: MarketConfigItem[];
}

export interface WatchlistAddInput {
  ticker: string;
  /** Real VND — the number shown at the broker (68000), never thousand-VND (68). */
  target_price?: number | null;
  note?: string | null;
}

/**
 * Body for `POST /api/portfolio/positions` — mirrors `PositionCreateIn`.
 * All money fields are real VND, same convention as `portfolio_position`.
 */
export interface PositionCreateInput {
  ticker: string;
  quantity: number;
  entry_price: number;
  bucket: Bucket;
  entry_date?: string | null;
  strategy_type?: string | null;
  stop_loss?: number | null;
  target_price?: number | null;
  notes?: string | null;
}
