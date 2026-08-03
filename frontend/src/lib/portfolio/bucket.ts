import type { Bucket } from "@/lib/api/types";

const KNOWN_BUCKETS: readonly Bucket[] = ["core", "sleeve"];

/**
 * Runtime guard for `Bucket`. TS unions are erased at compile time — the
 * backend's DB CHECK constrains `portfolio_position.bucket` to
 * `"core"|"sleeve"`, but nothing enforces that on the JSON actually crossing
 * the wire (bad data, a future migration bug...). `PortfolioPosition.bucket`
 * is typed `Bucket` for honesty, but any code that needs to trust the value
 * — not just declare it — must go through this guard instead of assuming
 * the type is real.
 */
export function isKnownBucket(value: string): value is Bucket {
  return (KNOWN_BUCKETS as readonly string[]).includes(value);
}
