import Link from "next/link";

import { cn } from "@/lib/utils";

const TABS = [
  { href: "/learning", label: "Lý thuyết" },
  { href: "/learning/vi-du", label: "Ví dụ thực tế" },
] as const;

/** Tab bar shared by `/learning` and `/learning/vi-du`. Active tab is passed in — no client JS. */
export function LearningTabs({ active }: { active: (typeof TABS)[number]["href"] }) {
  return (
    <nav className="flex gap-1 border-b border-border px-6" aria-label="Học chỉ số">
      {TABS.map((tab) => (
        <Link
          key={tab.href}
          href={tab.href}
          aria-current={tab.href === active ? "page" : undefined}
          className={cn(
            "-mb-px border-b-2 px-3 py-2.5 text-sm transition-colors",
            tab.href === active
              ? "border-foreground font-medium text-foreground"
              : "border-transparent text-muted-foreground hover:text-foreground"
          )}
        >
          {tab.label}
        </Link>
      ))}
    </nav>
  );
}
