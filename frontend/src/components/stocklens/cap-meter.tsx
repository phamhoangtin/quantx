import { TriangleAlert } from "lucide-react";

import type { CapStatus } from "@/lib/api/types";
import { formatPercentPlain } from "@/lib/format";
import { cn } from "@/lib/utils";

/** Fixed visual scale for the bar — gives headroom past the 15% hard cap. */
const SCALE_MAX = 0.2;
const WARN_THRESHOLD = 0.1;
const HARD_THRESHOLD = 0.15;

const STATUS_COPY: Record<CapStatus, { label: string; className: string }> = {
  ok: { label: "Trong ngưỡng cho phép", className: "text-positive" },
  warn: { label: "Vượt ngưỡng cảnh báo 10%", className: "text-warning" },
  breach: {
    label: "Vượt trần cứng 15% — cần cắt giảm sleeve",
    className: "text-negative",
  },
  unknown: {
    label: "Chưa xác định — chưa có market value",
    className: "text-muted-foreground",
  },
};

/**
 * `sleeve.cap_pct` (= sleeve_MV / total_MV) against the 10% warn / 15% hard
 * thresholds. `cap_status` is server-computed — this renders it, it does not
 * re-derive ok/warn/breach from `cap_pct` itself (front_end.md §5.2/§0.1).
 */
export function CapMeter({
  capPct,
  capStatus,
}: {
  capPct: number | null;
  capStatus: CapStatus;
}) {
  // Defensive: the backend field is typed `str` (not an enum) server-side.
  // Anything outside the four known values falls back to the "unknown" look
  // rather than crashing.
  const copy = STATUS_COPY[capStatus] ?? STATUS_COPY.unknown;
  const fillPct =
    capPct === null ? 0 : Math.min(Math.max(capPct, 0), SCALE_MAX) / SCALE_MAX;
  const barTone =
    capStatus === "breach"
      ? "bg-negative"
      : capStatus === "warn"
        ? "bg-warning"
        : capStatus === "ok"
          ? "bg-positive"
          : "bg-muted-foreground/40";

  const isBreach = capStatus === "breach";

  return (
    <div
      className={cn(
        "rounded-lg border p-4",
        isBreach ? "border-negative bg-negative/5" : "border-border"
      )}
    >
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-xs text-muted-foreground">Tỷ trọng sleeve / tổng danh mục</span>
        <span className="mono-num text-xl font-semibold">
          {capPct === null ? "—" : formatPercentPlain(capPct)}
        </span>
      </div>

      <div className="relative mt-3 h-2 rounded-full bg-muted">
        <div
          className={cn("h-full rounded-full", barTone)}
          style={{ width: `${fillPct * 100}%` }}
        />
        <div
          className="absolute top-0 h-2 w-px bg-border"
          style={{ left: `${(WARN_THRESHOLD / SCALE_MAX) * 100}%` }}
        />
        <div
          className="absolute top-0 h-2 w-px bg-border"
          style={{ left: `${(HARD_THRESHOLD / SCALE_MAX) * 100}%` }}
        />
      </div>
      <div className="mono-num relative mt-1 h-4 text-[11px] text-muted-foreground">
        <span
          className="absolute -translate-x-1/2"
          style={{ left: `${(WARN_THRESHOLD / SCALE_MAX) * 100}%` }}
        >
          10%
        </span>
        <span
          className="absolute -translate-x-1/2"
          style={{ left: `${(HARD_THRESHOLD / SCALE_MAX) * 100}%` }}
        >
          15%
        </span>
      </div>

      <p className={cn("mt-2 flex items-center gap-1.5 text-sm font-medium", copy.className)}>
        {isBreach ? <TriangleAlert className="size-4 shrink-0" /> : null}
        {copy.label}
      </p>
    </div>
  );
}
