import type {
  BacktestRunsResponse,
  MarketsResponse,
  PortfolioResponse,
  PositionCreateInput,
  StockIndicatorsResponse,
  StockPricesResponse,
  StockSignalResponse,
  StockSummary,
  SymbolSearchResponse,
  TodaySignalsResponse,
  WatchlistAddInput,
  WatchlistResponse,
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
    throw new ApiError(await errorMessage(res, path), res.status, path);
  }

  return (await res.json()) as T;
}

/**
 * Pull FastAPI's `detail` out of an error response so forms can show the
 * backend's own Vietnamese message ("Stop loss phải thấp hơn giá vốn") instead
 * of a bare "422 Unprocessable Entity". Pydantic validation errors put an array
 * of `{loc, msg}` there rather than a string, so both shapes are handled.
 */
async function errorMessage(res: Response, path: string): Promise<string> {
  const fallback = `${res.status} ${res.statusText} — ${path}`;
  try {
    const body = (await res.json()) as { detail?: unknown };
    const detail = body?.detail;
    if (typeof detail === "string" && detail) return detail;
    if (Array.isArray(detail)) {
      const msgs = detail
        .map((d) => (d as { msg?: string })?.msg)
        .filter((m): m is string => Boolean(m));
      if (msgs.length > 0) return msgs.join("; ");
    }
    return fallback;
  } catch {
    return fallback;
  }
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

/** GET /api/markets — per-market config (currency, benchmark, scoring variant). */
export function getMarkets(init?: RequestInit): Promise<MarketsResponse> {
  return apiFetch<MarketsResponse>("/markets", init);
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

/** GET /api/symbols — ticker/name search for the switcher. Metadata only, no prices. */
export function searchSymbols(
  params?: { q?: string; market?: string; limit?: number },
  init?: RequestInit
): Promise<SymbolSearchResponse> {
  const suffix = toQueryString({
    q: params?.q,
    market: params?.market,
    limit: params?.limit?.toString(),
  });
  return apiFetch<SymbolSearchResponse>(`/symbols${suffix}`, init);
}

/** GET /api/backtest/runs — A/B validation runs (heavy `tickers` list stripped server-side). */
export function getBacktestRuns(
  params?: { market?: string; strategy?: string; limit?: number },
  init?: RequestInit
): Promise<BacktestRunsResponse> {
  const suffix = toQueryString({
    market: params?.market,
    strategy: params?.strategy,
    limit: params?.limit?.toString(),
  });
  return apiFetch<BacktestRunsResponse>(`/backtest/runs${suffix}`, init);
}

/** GET /api/watchlist — the user's list + the scorer's BUY/WATCH suggestions (two separate arrays). */
export function getWatchlist(
  params?: { market?: string; suggestions?: number },
  init?: RequestInit
): Promise<WatchlistResponse> {
  const suffix = toQueryString({
    market: params?.market,
    suggestions: params?.suggestions?.toString(),
  });
  return apiFetch<WatchlistResponse>(`/watchlist${suffix}`, init);
}

/** POST /api/watchlist — add a ticker (idempotent server-side). Returns the whole refreshed view. */
export function addToWatchlist(
  payload: WatchlistAddInput,
  init?: RequestInit
): Promise<WatchlistResponse> {
  return apiFetch<WatchlistResponse>("/watchlist", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    ...init,
  });
}

/** DELETE /api/watchlist/{ticker} — stop watching. Returns the whole refreshed view. */
export function removeFromWatchlist(
  ticker: string,
  init?: RequestInit
): Promise<WatchlistResponse> {
  return apiFetch<WatchlistResponse>(
    `/watchlist/${encodeURIComponent(ticker)}`,
    { method: "DELETE", ...init }
  );
}

/**
 * POST /api/portfolio/positions — open a position. Money fields are REAL VND
 * (68000, not 68): the thousand-VND convention lives only in `price_daily`.
 * Returns the refreshed snapshot so a new sleeve position's cap breach shows
 * immediately.
 */
export function createPosition(
  payload: PositionCreateInput,
  init?: RequestInit
): Promise<PortfolioResponse> {
  return apiFetch<PortfolioResponse>("/portfolio/positions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    ...init,
  });
}
