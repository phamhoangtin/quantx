import type { StockSignalData, StockSummary } from "@/lib/api/types";
import {
  formatDateVN,
  formatMoney,
  formatPercent,
  formatScore,
  moneyUnitLabel,
} from "@/lib/format";
import { signClass } from "@/lib/sign-class";
import { RecommendationPill } from "@/components/quantx/recommendation-pill";

/**
 * Price `as_of` and indicator `as_of` are currently ~2 months apart
 * (`price_daily` runs to 2026-07-16, `indicator_daily` is frozen at
 * 2026-05-07 — front_end.md §7). Shown as two separately labeled chips on
 * purpose — collapsing them into one date would tell the user the
 * indicators were computed on today's price, which is false.
 */
export function StockHeader({
  stock,
  signal,
  indicatorsAsOf,
}: {
  stock: StockSummary;
  signal: StockSignalData | null;
  indicatorsAsOf: string | null;
}) {
  const subtitle = [stock.name, stock.market, stock.sector]
    .filter((v) => v !== null && v !== "")
    .join(" · ");

  const datesDiffer =
    stock.as_of !== null && indicatorsAsOf !== null && stock.as_of !== indicatorsAsOf;

  return (
    <div className="border-b border-border p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="mono-num text-2xl font-semibold tracking-tight">
            {stock.ticker}
          </div>
          <div className="mt-0.5 text-sm text-muted-foreground">
            {subtitle || "—"}
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="mono-num text-lg font-medium">
              {formatMoney(stock.price?.close ?? null, stock.market)}
            </span>
            <span className="text-xs text-muted-foreground">
              {moneyUnitLabel(stock.market)}
            </span>
            <span className={`mono-num text-sm ${signClass(stock.price?.change_pct ?? null)}`}>
              {formatPercent(stock.price?.change_pct ?? null)}
            </span>
          </div>
        </div>

        <div className="text-right">
          <RecommendationPill recommendation={signal?.recommendation ?? null} />
          <div className="mono-num mt-2 text-2xl font-semibold">
            {formatScore(signal?.composite_score ?? null)}
            <span className="text-xs font-normal text-muted-foreground"> /100</span>
          </div>
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <span className="mono-num inline-flex items-center gap-1.5 rounded-md border border-border px-2 py-1 text-xs text-muted-foreground">
          Giá: tới {formatDateVN(stock.as_of)}
        </span>
        <span className="mono-num inline-flex items-center gap-1.5 rounded-md border border-border px-2 py-1 text-xs text-muted-foreground">
          Chỉ báo: tới {formatDateVN(indicatorsAsOf)}
        </span>
        {datesDiffer ? (
          <span className="text-xs text-muted-foreground">
            Hai mốc khác nhau — chỉ báo đang tính trên phiên cũ hơn giá
          </span>
        ) : null}
      </div>
    </div>
  );
}
