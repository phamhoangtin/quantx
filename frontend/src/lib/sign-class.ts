/**
 * Text color for an already-computed signed number (P&L, % change...) —
 * pure presentation (sign → color), not a decision about anything. `null`
 * gets the muted class too; callers still render `—` via the formatter,
 * this only affects color.
 */
export function signClass(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "text-muted-foreground";
  }
  if (value > 0) return "text-positive";
  if (value < 0) return "text-negative";
  return "text-foreground";
}
