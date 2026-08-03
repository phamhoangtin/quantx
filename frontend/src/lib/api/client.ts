import type {
  PortfolioResponse,
  StockIndicatorsResponse,
  StockPricesResponse,
  StockSignalResponse,
  StockSummary,
  TodaySignalsResponse,
} from "./types";

/**
 * Base URL for the FastAPI backend — front_end.md §1 ("Backend: FastAPI tại
 * http://localhost:8000, base path /api"). Override via `NEXT_PUBLIC_API_BASE_URL`.
 */
export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api";

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly path: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/**
 * Typed fetch wrapper. Works from Server Components (default) and Client
 * Components (via react-query). Financial data is user-specific and always
 * changing — default `cache: "no-store"`, override per-call if needed.
 */
export async function apiFetch<T>(
  path: string,
  init?: RequestInit
): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  const res = await fetch(url, {
    cache: "no-store",
    ...init,
    headers: {
      Accept: "application/json",
      ...init?.headers,
    },
  });

  if (!res.ok) {
    throw new ApiError(
      `${res.status} ${res.statusText} — ${path}`,
      res.status,
      path
    );
  }

  return (await res.json()) as T;
}

/** GET /api/portfolio — positions + bucket + P&L split + cap + entitlement. */
export function getPortfolio(init?: RequestInit): Promise<PortfolioResponse> {
  return apiFetch<PortfolioResponse>("/portfolio", init);
}

function toQueryString(params: Record<string, string | undefined>): string {
  const qs = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") qs.set(key, value);
  }
  const s = qs.toString();
  return s ? `?${s}` : "";
}

/** GET /api/signals/today — today's (or `date`'s) BUY/WATCH cohort with price-at-signal-date. */
export function getTodaySignals(
  params?: { market?: string; rec?: string; date?: string },
  init?: RequestInit
): Promise<TodaySignalsResponse> {
  const suffix = toQueryString({
    market: params?.market,
    rec: params?.rec,
    date: params?.date,
  });
  return apiFetch<TodaySignalsResponse>(`/signals/today${suffix}`, init);
}

/** GET /api/stock/{ticker} — metadata + latest price. 404 if the ticker doesn't exist. */
export function getStock(ticker: string, init?: RequestInit): Promise<StockSummary> {
  return apiFetch<StockSummary>(`/stock/${encodeURIComponent(ticker)}`, init);
}

/** GET /api/stock/{ticker}/prices — OHLCV for the chart (raw `close`, not `adj_close`). */
export function getStockPrices(
  ticker: string,
  params?: { from?: string; to?: string },
  init?: RequestInit
): Promise<StockPricesResponse> {
  const suffix = toQueryString({ from: params?.from, to: params?.to });
  return apiFetch<StockPricesResponse>(
    `/stock/${encodeURIComponent(ticker)}/prices${suffix}`,
    init
  );
}

/** GET /api/stock/{ticker}/indicators — 1 row from `indicator_daily` + cross-sectional percentiles. */
export function getStockIndicators(
  ticker: string,
  params?: { date?: string },
  init?: RequestInit
): Promise<StockIndicatorsResponse> {
  const suffix = toQueryString({ date: params?.date });
  return apiFetch<StockIndicatorsResponse>(
    `/stock/${encodeURIComponent(ticker)}/indicators${suffix}`,
    init
  );
}

/** GET /api/stock/{ticker}/signal — signal_daily pass-through (composite/recommendation only used here). */
export function getStockSignal(
  ticker: string,
  params?: { date?: string },
  init?: RequestInit
): Promise<StockSignalResponse> {
  const suffix = toQueryString({ date: params?.date });
  return apiFetch<StockSignalResponse>(
    `/stock/${encodeURIComponent(ticker)}/signal${suffix}`,
    init
  );
}
