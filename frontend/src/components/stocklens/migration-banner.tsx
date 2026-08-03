import { DatabaseZap } from "lucide-react";

/**
 * Shown when `schema_status.migration_pending === true`: the core/sleeve
 * migration hasn't been applied to the real DB, so every position is being
 * reported as `core` and `entitlement` is null. Renders the backend's own
 * `schema_status.notes` — no invented explanation.
 */
export function MigrationBanner({ notes }: { notes: string[] }) {
  return (
    <div className="flex items-start gap-3 rounded-lg border border-warning/40 bg-warning/10 px-4 py-3">
      <DatabaseZap className="mt-0.5 size-4 shrink-0 text-warning" />
      <div className="space-y-1.5 text-sm">
        <p className="font-medium text-warning">
          Migration core/sleeve chưa áp dụng lên DB thật
        </p>
        {notes.length > 0 ? (
          <ul className="list-inside list-disc space-y-1 text-muted-foreground">
            {notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        ) : null}
        <p className="text-muted-foreground">
          Chạy migration core/sleeve rồi tải lại màn này để xem bucket, ledger
          entitlement và log đổi bucket thật.
        </p>
      </div>
    </div>
  );
}
