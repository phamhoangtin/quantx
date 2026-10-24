import Link from "next/link";
import { Check, GraduationCap, Eye, X } from "lucide-react";

import type { StockExample } from "@/lib/learning/examples";
import { POSITION_RULES_VN, SWING_RULES, type ScaleTone } from "@/lib/learning/lessons";
import { formatNumber } from "@/lib/format";
import { cn } from "@/lib/utils";
import { RecommendationPill } from "@/components/quantx/recommendation-pill";

const TONE_DOT: Record<ScaleTone, string> = {
  good: "bg-positive",
  neutral: "bg-muted-foreground/50",
  bad: "bg-negative",
};

/** 60-close sparkline — inline SVG, no chart lib; colour follows the period's direction. */
function Sparkline({ closes, label }: { closes: number[]; label: string }) {
  const min = Math.min(...closes);
  const max = Math.max(...closes);
  const span = max - min || 1;
  const points = closes
    .map((c, i) => `${(i / (closes.length - 1)) * 100},${36 - ((c - min) / span) * 32 - 2}`)
    .join(" ");
  const up = closes[closes.length - 1] >= closes[0];

  return (
    <svg
      viewBox="0 0 100 36"
      preserveAspectRatio="none"
      className={cn("h-12 w-full", up ? "text-positive" : "text-negative")}
      role="img"
      aria-label={label}
    >
      <polyline
        points={points}
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        vectorEffect="non-scaling-stroke"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function RuleRow({ label, passed }: { label: string; passed: boolean }) {
  return (
    <li className="flex items-center gap-2">
      {passed ? (
        <Check className="size-3.5 shrink-0 text-positive" aria-label="đạt" />
      ) : (
        <X className="size-3.5 shrink-0 text-muted-foreground" aria-label="không đạt" />
      )}
      <span className={passed ? "" : "text-muted-foreground"}>{label}</span>
    </li>
  );
}

function scoreLine(example: StockExample): string {
  const raw = 0.4 * example.swing + 0.6 * example.position;
  const formula = `0,4 × ${example.swing} + 0,6 × ${example.position} = ${formatNumber(raw, { decimals: 0 })}`;
  if (example.filterFailures.length > 0) {
    return `${formula}, nhưng bị loại ở bước lọc → 0 điểm → ${example.recommendation}`;
  }
  return `${formula} → ${example.recommendation}`;
}

/** One worked example on `/learning/vi-du`: 5-question walkthrough + score breakdown. */
export function ExampleCard({ example, open }: { example: StockExample; open?: boolean }) {
  const first = example.closes60[0];
  const last = example.closes60[example.closes60.length - 1];
  const change60 = ((last - first) / first) * 100;

  return (
    <article id={example.ticker} className="scroll-mt-6 rounded-lg border border-border">
      <header className="space-y-3 p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <p className="text-xs text-muted-foreground">{example.archetype}</p>
            <h3 className="mt-0.5 flex flex-wrap items-baseline gap-x-2">
              <span className="text-lg font-medium">{example.ticker}</span>
              <span className="text-sm text-muted-foreground">{example.name}</span>
            </h3>
          </div>
          <div className="flex items-center gap-2">
            <span className="mono-num text-sm">{example.close}</span>
            <RecommendationPill recommendation={example.recommendation} />
            <span className="mono-num text-sm text-muted-foreground">{example.composite}/100</span>
          </div>
        </div>
        <div>
          <Sparkline closes={example.closes60} label={`Giá ${example.ticker} 60 phiên gần nhất`} />
          <p className="mono-num mt-1 text-xs text-muted-foreground">
            60 phiên gần nhất: {formatNumber(first, { decimals: 2 })} →{" "}
            {formatNumber(last, { decimals: 2 })} ({change60 >= 0 ? "+" : "−"}
            {formatNumber(Math.abs(change60), { decimals: 1 })}%)
          </p>
        </div>
      </header>

      <details open={open} className="group border-t border-border">
        <summary className="cursor-pointer list-none px-4 py-2.5 text-sm font-medium text-quantx-accent [&::-webkit-details-marker]:hidden">
          <span className="group-open:hidden">Xem phân tích từng bước →</span>
          <span className="hidden group-open:inline">Thu gọn phân tích</span>
        </summary>

        <ol className="divide-y divide-border border-t border-border">
          {example.checks.map((check, i) => (
            <li key={check.question} className="flex gap-3 px-4 py-3 text-sm">
              <span className="mono-num w-4 shrink-0 text-muted-foreground">{i + 1}</span>
              <div className="min-w-0 flex-1 space-y-1">
                <p className="flex items-center gap-2 font-medium">
                  <span className={cn("size-2 shrink-0 rounded-full", TONE_DOT[check.tone])} />
                  {check.question}
                  <Link
                    href={`/learning#${check.lessonId}`}
                    className="ml-auto text-xs font-normal text-muted-foreground hover:text-quantx-accent hover:underline"
                  >
                    xem bài học
                  </Link>
                </p>
                <p>{check.answer}</p>
                <p className="mono-num text-xs text-muted-foreground">{check.evidence}</p>
              </div>
            </li>
          ))}
        </ol>

        <div className="space-y-3 border-t border-border px-4 py-3 text-sm">
          <p className="font-medium">Hệ thống chấm điểm</p>
          {example.filterFailures.length > 0 ? (
            <p className="rounded-md border border-negative/30 bg-negative/5 px-3 py-2">
              <span className="font-medium text-negative">Bị loại ở bước lọc: </span>
              {example.filterFailures.join(" · ")}
            </p>
          ) : (
            <p className="text-muted-foreground">Qua cả 6 bộ lọc → được chấm điểm.</p>
          )}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <p className="mb-1 text-xs text-muted-foreground">
                Swing: <span className="mono-num">{example.swing}</span>/100
              </p>
              <ul className="space-y-0.5">
                {SWING_RULES.map((rule, i) => (
                  <RuleRow key={rule.label} label={rule.label} passed={example.swingPassed[i]} />
                ))}
              </ul>
            </div>
            <div>
              <p className="mb-1 text-xs text-muted-foreground">
                Position: <span className="mono-num">{example.position}</span>/100
              </p>
              <ul className="space-y-0.5">
                {POSITION_RULES_VN.map((rule, i) => (
                  <RuleRow key={rule.label} label={rule.label} passed={example.positionPassed[i]} />
                ))}
              </ul>
            </div>
          </div>
          <p className="mono-num rounded-md bg-secondary/60 px-3 py-2 text-xs">{scoreLine(example)}</p>
        </div>

        <div className="space-y-2 border-t border-border px-4 py-3 text-sm">
          <p className="flex gap-2">
            <Eye className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
            <span>
              <span className="font-medium">Cần thấy gì để kết quả tốt lên: </span>
              {example.watchFor}
            </span>
          </p>
          <p className="flex gap-2 rounded-md bg-secondary/60 px-3 py-2">
            <GraduationCap className="mt-0.5 size-4 shrink-0 text-quantx-accent" />
            <span>
              <span className="font-medium">Bài học: </span>
              {example.lesson}
            </span>
          </p>
        </div>
      </details>
    </article>
  );
}
