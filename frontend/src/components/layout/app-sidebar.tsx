"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChartCandlestick } from "lucide-react";

import { NAV_ITEMS, isNavItemActive } from "@/lib/nav";
import { cn } from "@/lib/utils";
import { ThemeToggle } from "@/components/layout/theme-toggle";

/**
 * Persistent desktop sidebar — front_end.md §3 (7 routes, in order) + §8
 * (responsive to 375px: hidden below `lg`, replaced by `MobileNav`).
 */
export function AppSidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden w-60 shrink-0 flex-col border-r border-border lg:flex">
      <div className="flex h-14 items-center gap-2 border-b border-border px-4">
        <ChartCandlestick className="size-[18px] text-muted-foreground" />
        <span className="text-sm font-medium tracking-tight">StockLens</span>
      </div>

      <nav className="flex flex-1 flex-col gap-0.5 p-2">
        {NAV_ITEMS.map((item) => {
          const active = isNavItemActive(pathname, item);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className={cn(
                "flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors",
                active
                  ? "bg-secondary font-medium text-foreground"
                  : "text-muted-foreground hover:bg-secondary/60 hover:text-foreground"
              )}
            >
              <Icon className="size-4 shrink-0" />
              {item.label}
            </Link>
          );
        })}
      </nav>

      <div className="flex items-center justify-between border-t border-border p-3">
        <span className="text-xs text-muted-foreground">Chế độ hiển thị</span>
        <ThemeToggle />
      </div>
    </aside>
  );
}
