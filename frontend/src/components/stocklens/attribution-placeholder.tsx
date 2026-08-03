/**
 * Stands in for the attribution checklist (front_end.md §4.3) while the
 * scorer is redesigned (Phase D). Deliberately quiet — a single line, no
 * icon, no card treatment — so it doesn't look like a broken feature.
 * `score_components` exists in the API response but must not be read here
 * or anywhere else on this screen.
 */
export function AttributionPlaceholder() {
  return (
    <p className="px-1 py-2 text-xs text-muted-foreground">
      Attribution — chờ scorer v2
    </p>
  );
}
