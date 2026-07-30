/**
 * Types for `GET /api/portfolio` — front_end.md §7 / task spec. Mirrors the
 * exact response shape from the backend. Do not add fields the backend
 * doesn't send, and do not compute derived fields here (e.g.
 * `entitlement_breach` is server-computed — render it, never recompute it).
 */

export type Bucket = "core" | "sleeve";

export type CapStatus = "ok" | "warn" | "breach" | "unknown";

export interface PortfolioPosition {
  id: number;
  ticker: string;
  market: string;
  bucket: Bucket;
  strategy_type: string;
  status: string;
  entry_date: string;
  entry_price: number | null;
  quantity: number;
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
}

/** Shared shape for both `totals` (bucket: "all") and each entry in `buckets`. */
export interface PortfolioBucketSummary {
  bucket: string;
  position_count: number;
  open_count: number;
  market_value: number | null;
  cost_basis: number | null;
  unrealized_pnl: number | null;
  realized_pnl: number | null;
}

export interface SleeveEntitlementSources {
  alloc?: number;
  external_deposit?: number;
  sleeve_realized_pnl?: number;
  [source: string]: number | undefined;
}

export interface PortfolioSleeveSummary {
  sleeve_mv: number | null;
  sleeve_cost_basis: number | null;
  total_mv: number | null;
  cap_pct: number | null;
  cap_status: CapStatus;
  entitlement: number | null;
  /** Server-computed (cost basis vs entitlement). Render, never recompute. */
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
