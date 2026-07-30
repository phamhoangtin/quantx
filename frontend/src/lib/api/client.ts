import type { PortfolioResponse } from "./types";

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
