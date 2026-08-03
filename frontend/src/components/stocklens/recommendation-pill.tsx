import { EM_DASH } from "@/lib/format";
import { cn } from "@/lib/utils";

const KNOWN: Record<string, { label: string; className: string }> = {
  BUY: { label: "Buy", className: "border-positive/40 bg-positive/10 text-positive" },
  WATCH: { label: "Watch", className: "border-warning/40 bg-warning/10 text-warning" },
};

/**
 * BUY → positive, WATCH → warning. Deliberately no AVOID style: the default
 * feed filter is `rec=BUY,WATCH`, so AVOID shouldn't appear here, and if some
 * other value ever does, it falls back to a neutral pill rather than us
 * inventing a new semantic color for it.
 */
export function RecommendationPill({
  recommendation,
}: {
  recommendation: string | null;
}) {
  const known = recommendation ? KNOWN[recommendation] : undefined;

  if (!known) {
    return (
      <span className="inline-flex items-center rounded-full border border-border px-2 py-0.5 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">
        {recommendation ?? EM_DASH}
      </span>
    );
  }

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-medium tracking-wide uppercase",
        known.className
      )}
    >
      {known.label}
    </span>
  );
}
