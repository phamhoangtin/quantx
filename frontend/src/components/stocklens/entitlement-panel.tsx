import { TriangleAlert } from "lucide-react";

import type { PortfolioSleeveSummary } from "@/lib/api/types";
import { formatLargeValue } from "@/lib/format";
import { signClass } from "@/lib/sign-class";
import { cn } from "@/lib/utils";
import { Card } from "@/components/ui/card";

const SOURCE_LABELS: Record<string, string> = {
  alloc: "Phân bổ ban đầu",
  external_deposit: "Nạp thêm từ ngoài",
  sleeve_realized_pnl: "Lãi/lỗ sleeve đã chốt",
};

/**
 * Entitlement check (front_end.md §5.3): `entitlement_breach` is
 * server-computed from `sleeve_cost_basis` (funding) vs `entitlement` — this
 * renders that boolean, it never recomputes it. `sleeve_mv` is shown
 * alongside `sleeve_cost_basis` so exposure (cap's denominator) and funding
 * (entitlement's denominator) both stay legible, per the two-measures note
 * in §5.3.
 */
export function EntitlementPanel({ sleeve }: { sleeve: PortfolioSleeveSummary }) {
  const sources = Object.entries(sleeve.entitlement_sources);
  const breach = sleeve.entitlement_breach;

  return (
    <Card
      className={cn(
        "gap-3 px-4 py-4",
        breach === true ? "border-negative bg-negative/5" : "border-border"
      )}
    >
      <h3 className="text-sm font-medium">Entitlement sleeve</h3>

      {breach === true ? (
        <p className="flex items-center gap-1.5 text-sm font-medium text-negative">
          <TriangleAlert className="size-4 shrink-0" />
          Sleeve đang dùng vốn vượt entitlement — đã bơm vốn core sang sleeve
        </p>
      ) : breach === false ? (
        <p className="text-sm text-muted-foreground">Trong hạn mức được cấp.</p>
      ) : (
        <p className="text-sm text-muted-foreground">
          Chưa tính được — xem banner migration ở trên.
        </p>
      )}

      <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-4">
        <div>
          <dt className="text-xs text-muted-foreground">Entitlement</dt>
          <dd className="mono-num text-base font-medium">
            {formatLargeValue(sleeve.entitlement)}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-muted-foreground">Dư địa còn lại</dt>
          <dd
            className={`mono-num text-base font-medium ${signClass(
              sleeve.entitlement_headroom
            )}`}
          >
            {formatLargeValue(sleeve.entitlement_headroom)}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-muted-foreground">Vốn đã dùng (cost basis)</dt>
          <dd className="mono-num text-base font-medium">
            {formatLargeValue(sleeve.sleeve_cost_basis)}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-muted-foreground">Giá trị thị trường (MV)</dt>
          <dd className="mono-num text-base font-medium">
            {formatLargeValue(sleeve.sleeve_mv)}
          </dd>
        </div>
      </dl>

      {sources.length > 0 ? (
        <div className="border-t border-border pt-3">
          <p className="mb-1.5 text-xs text-muted-foreground">Nguồn vốn entitlement</p>
          <ul className="space-y-1 text-sm">
            {sources.map(([source, amount]) => (
              <li key={source} className="flex items-center justify-between">
                <span className="text-muted-foreground">
                  {SOURCE_LABELS[source] ?? source}
                </span>
                <span className={`mono-num ${signClass(amount)}`}>
                  {formatLargeValue(amount)}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </Card>
  );
}
