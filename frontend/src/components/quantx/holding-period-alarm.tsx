import { TriangleAlert } from "lucide-react";

import { formatInt } from "@/lib/format";

/**
 * Sleeve-only "bag, không phải swing nữa" alarm (front_end.md §5.4).
 *
 * The threshold (40 days) lives in the BACKEND — `SLEEVE_HOLDING_ALARM_DAYS` in
 * `app/core/constants.py` — and `GET /api/portfolio` returns the decision as
 * `holding_period_alarm` per position. This component only renders the flag it
 * is handed; it does not compare anything (front_end.md §0.1). Never re-derive
 * the threshold here: two copies of a business rule drift apart.
 *
 * Renders nothing when the alarm doesn't apply — "not applicable" is not a
 * missing value, so it gets no `—`.
 */
export function HoldingPeriodAlarm({
  alarm,
  holdingDays,
}: {
  alarm: boolean;
  holdingDays: number | null;
}) {
  if (!alarm) return null;

  return (
    <span className="mt-1 flex items-center gap-1 text-xs font-medium text-warning">
      <TriangleAlert className="size-3 shrink-0" />
      Đây là bag, không phải swing nữa
      {holdingDays === null ? "" : ` (${formatInt(holdingDays)} ngày)`}
    </span>
  );
}
