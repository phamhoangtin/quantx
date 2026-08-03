import Link from "next/link";

import {
  CHART_RANGES,
  RANGE_LABELS,
  type ChartRange,
} from "@/lib/stock/range";
import { cn } from "@/lib/utils";

/**
 * Range picker for the price chart. Plain links that set `?range=` — the page
 * is a Server Component, so switching range re-fetches only the bars that
 * range needs instead of shipping the full history and filtering in the
 * browser. `scroll={false}` keeps the viewport where it was.
 */
export function ChartRangeTabs({
  ticker,
  active,
}: {
  ticker: string;
  active: ChartRange;
}) {
  return (
    <div className="flex items-center gap-1" role="group" aria-label="Khoảng thời gian">
      {CHART_RANGES.map((range) => {
        const isActive = range === active;
        return (
          <Link
            key={range}
            href={`/stock/${encodeURIComponent(ticker)}?range=${range}`}
            scroll={false}
            prefetch={false}
            aria-current={isActive ? "true" : undefined}
            title={RANGE_LABELS[range]}
            className={cn(
              "mono-num rounded-md px-2 py-1 text-xs transition-colors",
              isActive
                ? "bg-secondary font-medium text-foreground"
                : "text-muted-foreground hover:bg-secondary/60 hover:text-foreground"
            )}
          >
            {range}
          </Link>
        );
      })}
    </div>
  );
}
