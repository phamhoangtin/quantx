import { getGlossaryEntry } from "@/lib/glossary";
import type { IndicatorFieldConfig } from "@/lib/stock/indicator-groups";
import { formatIndicatorValue } from "@/lib/stock/indicator-groups";
import { GlossaryPopover } from "@/components/stocklens/glossary-popover";

/**
 * One indicator row: name (glossary popover trigger) + formatted value +
 * optional cross-sectional percentile (front_end.md §4.5). Stays a Server
 * Component — only the popover trigger itself is a client leaf.
 */
export function IndicatorCell({
  field,
  rawValue,
  percentile,
}: {
  field: IndicatorFieldConfig;
  rawValue: unknown;
  percentile?: number | null;
}) {
  const entry = getGlossaryEntry(field.key);
  const value = formatIndicatorValue(field.format, rawValue);

  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-border py-1.5 text-sm last:border-b-0">
      <GlossaryPopover label={field.label} entry={entry} />
      <span className="mono-num shrink-0">
        {value}
        {field.hasPercentile && percentile !== undefined && percentile !== null ? (
          <span className="ml-1.5 text-xs text-muted-foreground">p{percentile}</span>
        ) : null}
      </span>
    </div>
  );
}
