import Link from "next/link";

import type { SignalToday } from "@/lib/api/types";
import { formatDateVN, formatMoney, formatPercent, formatScore } from "@/lib/format";
import { signClass } from "@/lib/sign-class";
import { RecommendationPill } from "@/components/quantx/recommendation-pill";

/**
 * Whole card links to the stock detail. `close`/`change_pct` are the price
 * AT `signal_date` (not live) — labeled explicitly so it can't be misread as
 * a real-time quote (front_end.md §7).
 */
export function SignalCard({ signal }: { signal: SignalToday }) {
  return (
    <Link
      href={`/stock/${encodeURIComponent(signal.ticker)}`}
      className="flex flex-col gap-3 rounded-xl border border-border p-4 outline-none transition-colors hover:bg-muted/40 focus-visible:ring-2 focus-visible:ring-quantx-accent"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="mono-num text-base font-semibold">{signal.ticker}</div>
          <div className="text-xs text-muted-foreground">{signal.name ?? "—"}</div>
        </div>
        <RecommendationPill recommendation={signal.recommendation} />
      </div>

      <div>
        <div className="flex items-baseline gap-2">
          <span className="mono-num text-lg font-medium">
            {formatMoney(signal.close, signal.market)}
          </span>
          <span className={`mono-num text-sm ${signClass(signal.change_pct)}`}>
            {formatPercent(signal.change_pct)}
          </span>
        </div>
        <p className="mt-0.5 text-[11px] text-muted-foreground">
          Giá phiên {formatDateVN(signal.price_date)} — không phải giá hiện tại
        </p>
      </div>

      <div className="mt-auto flex items-center justify-between border-t border-border pt-3">
        <span className="text-xs text-muted-foreground">Composite</span>
        <span className="mono-num text-sm font-medium">
          {formatScore(signal.composite_score)}
        </span>
      </div>
    </Link>
  );
}
