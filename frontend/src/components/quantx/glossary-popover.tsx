"use client";

import Link from "next/link";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import type { GlossaryEntry } from "@/lib/glossary";

/**
 * Indicator name as a clickable button that opens a static glossary popover
 * (front_end.md §4.1 tầng 1). `entry` is resolved server-side (reads
 * `docs/indicators/*.md` from disk) and passed in as a prop — this component
 * itself never touches the filesystem or calls an LLM. Missing entry
 * degrades to a fixed Vietnamese fallback string, never crashes.
 *
 * Esc-to-close and outside-click come from Radix's Popover primitive for
 * free (front_end.md §8). `learnHref` points at the matching lesson on
 * `/learning` when one exists.
 */
export function GlossaryPopover({
  label,
  entry,
  learnHref,
}: {
  label: string;
  entry: GlossaryEntry | null;
  learnHref?: string;
}) {
  return (
    <Popover>
      <PopoverTrigger asChild>
        <button
          type="button"
          className="cursor-help border-b border-dashed border-border text-left text-muted-foreground outline-none hover:border-foreground hover:text-foreground focus-visible:ring-2 focus-visible:ring-quantx-accent"
        >
          {label}
        </button>
      </PopoverTrigger>
      <PopoverContent className="w-80 text-sm">
        <div className="flex items-center justify-between gap-2">
          <p className="font-medium">{entry?.title ?? label}</p>
          <span className="text-xs text-muted-foreground">glossary tĩnh</span>
        </div>
        <p className="mt-1.5 text-muted-foreground whitespace-pre-line">
          {entry?.body || "Chưa có giải thích cho chỉ báo này."}
        </p>
        {entry ? (
          <p className="mono-num mt-2 border-t border-border pt-2 text-xs text-muted-foreground">
            {entry.source}
          </p>
        ) : null}
        {learnHref ? (
          <Link
            href={learnHref}
            className="mt-2 block text-xs text-quantx-accent hover:underline"
          >
            Học kỹ hơn về chỉ số này →
          </Link>
        ) : null}
      </PopoverContent>
    </Popover>
  );
}
