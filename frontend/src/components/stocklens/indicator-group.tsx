import { ChevronRight } from "lucide-react";

import type { IndicatorGroupConfig } from "@/lib/stock/indicator-groups";
import { formatIndicatorValue } from "@/lib/stock/indicator-groups";
import { IndicatorCell } from "@/components/stocklens/indicator-cell";

/**
 * Collapsible indicator group, collapsed by default (front_end.md §4.2) —
 * plain `<details>/<summary>`, no client JS needed for the collapse itself.
 * Header shows the group's representative value so the collapsed state
 * still says something.
 */
export function IndicatorGroup({
  group,
  indicators,
  percentiles,
}: {
  group: IndicatorGroupConfig;
  indicators: Record<string, unknown>;
  percentiles: Record<string, number | null>;
}) {
  const repField = group.fields.find((f) => f.key === group.representativeKey);
  const repValue = repField
    ? formatIndicatorValue(repField.format, indicators[repField.key])
    : null;

  return (
    <details className="group rounded-lg border border-border">
      <summary className="flex cursor-pointer list-none items-center gap-2 px-3 py-2.5 text-sm [&::-webkit-details-marker]:hidden">
        <ChevronRight className="size-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-90" />
        <span>{group.title}</span>
        <span className="mono-num ml-auto text-xs text-muted-foreground">
          {group.fields.length} chỉ số
          {repField && repValue ? ` · ${repField.label.toLowerCase()} ${repValue}` : ""}
        </span>
      </summary>
      <div className="grid grid-cols-1 gap-x-6 border-t border-border p-3 sm:grid-cols-2">
        {group.fields.map((field) => (
          <IndicatorCell
            key={field.key}
            field={field}
            rawValue={indicators[field.key]}
            percentile={field.hasPercentile ? percentiles[field.key] : undefined}
          />
        ))}
      </div>
    </details>
  );
}
