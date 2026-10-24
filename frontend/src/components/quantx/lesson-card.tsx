import { Lightbulb, TriangleAlert, Target } from "lucide-react";

import type { Lesson, LessonRole, ScaleTone } from "@/lib/learning/lessons";
import { ROLE_LABEL } from "@/lib/learning/lessons";
import { INDICATOR_GROUPS } from "@/lib/stock/indicator-groups";
import { cn } from "@/lib/utils";

const ROLE_CLASS: Record<LessonRole, string> = {
  score: "border-quantx-accent/40 bg-quantx-accent/10 text-quantx-accent",
  filter: "border-warning/40 bg-warning/10 text-warning",
  reference: "border-border text-muted-foreground",
};

const TONE_DOT: Record<ScaleTone, string> = {
  good: "bg-positive",
  neutral: "bg-muted-foreground/50",
  bad: "bg-negative",
};

/** Indicator key → the exact label shown on the stock detail screen. */
const LABEL_BY_KEY: Record<string, string> = Object.fromEntries(
  INDICATOR_GROUPS.flatMap((group) => group.fields.map((f) => [f.key, f.label] as const))
);

export function RoleBadge({ role }: { role: LessonRole }) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center rounded-full border px-2 py-0.5 text-[11px] font-medium",
        ROLE_CLASS[role]
      )}
    >
      {ROLE_LABEL[role]}
    </span>
  );
}

/**
 * One lesson on `/learning`. Pure presentation of static copy from
 * `lib/learning/lessons.ts` — no data fetch, stays a Server Component.
 */
export function LessonCard({ lesson }: { lesson: Lesson }) {
  return (
    <article
      id={lesson.id}
      className="scroll-mt-6 rounded-lg border border-border p-4 target:ring-2 target:ring-quantx-accent"
    >
      <header className="flex flex-wrap items-start justify-between gap-2">
        <h3 className="font-medium">{lesson.name}</h3>
        <RoleBadge role={lesson.role} />
      </header>

      <p className="mt-2 text-sm">{lesson.simple}</p>
      {lesson.analogy ? (
        <p className="mt-2 flex gap-2 text-sm text-muted-foreground">
          <Lightbulb className="mt-0.5 size-4 shrink-0" />
          <span>{lesson.analogy}</span>
        </p>
      ) : null}

      <div className="mt-3">
        <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
          Cách đọc
        </p>
        <ul className="mt-1.5 divide-y divide-border rounded-md border border-border text-sm">
          {lesson.reading.map((band) => (
            <li
              key={band.range}
              className="grid grid-cols-1 gap-x-4 gap-y-0.5 px-3 py-2 sm:grid-cols-[minmax(0,14rem)_1fr]"
            >
              <span className="flex items-center gap-2 font-medium">
                <span className={cn("size-2 shrink-0 rounded-full", TONE_DOT[band.tone])} />
                {band.range}
              </span>
              <span className="text-muted-foreground">{band.meaning}</span>
            </li>
          ))}
        </ul>
      </div>

      {lesson.inQuantX ? (
        <p className="mt-3 flex gap-2 rounded-md bg-secondary/60 px-3 py-2 text-sm">
          <Target className="mt-0.5 size-4 shrink-0 text-quantx-accent" />
          <span>
            <span className="font-medium">QuantX dùng thế nào: </span>
            {lesson.inQuantX}
          </span>
        </p>
      ) : null}

      {lesson.pitfall ? (
        <p className="mt-2 flex gap-2 rounded-md border border-warning/30 bg-warning/5 px-3 py-2 text-sm">
          <TriangleAlert className="mt-0.5 size-4 shrink-0 text-warning" />
          <span>
            <span className="font-medium">Dễ đọc nhầm: </span>
            {lesson.pitfall}
          </span>
        </p>
      ) : null}

      <p className="mt-3 text-xs text-muted-foreground">
        Trên màn chi tiết mã:{" "}
        {lesson.keys.map((key, i) => (
          <span key={key}>
            {i > 0 ? " · " : null}
            <span className="mono-num">{LABEL_BY_KEY[key] ?? key}</span>
          </span>
        ))}
      </p>
    </article>
  );
}
