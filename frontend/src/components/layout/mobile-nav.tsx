"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChartCandlestick, Menu } from "lucide-react";

import { NAV_ITEMS, isNavItemActive } from "@/lib/nav";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { ThemeToggle } from "@/components/layout/theme-toggle";

/**
 * Mobile top bar + slide-over nav — front_end.md §8 (responsive to 375px).
 * Below `lg` this replaces `AppSidebar` entirely.
 */
export function MobileNav() {
  const pathname = usePathname();
  const [open, setOpen] = React.useState(false);

  return (
    <header className="flex h-14 items-center justify-between gap-2 border-b border-border px-4 lg:hidden">
      <div className="flex items-center gap-2">
        <ChartCandlestick className="size-[18px] text-muted-foreground" />
        <span className="text-sm font-medium tracking-tight">StockLens</span>
      </div>

      <div className="flex items-center gap-2">
        <ThemeToggle />
        <Sheet open={open} onOpenChange={setOpen}>
          <SheetTrigger asChild>
            <Button variant="outline" size="icon" aria-label="Mở menu điều hướng">
              <Menu className="size-4" />
            </Button>
          </SheetTrigger>
          <SheetContent side="left" className="w-64 p-0">
            <SheetHeader className="border-b border-border">
              <SheetTitle className="flex items-center gap-2 text-sm font-medium">
                <ChartCandlestick className="size-[18px] text-muted-foreground" />
                StockLens
              </SheetTitle>
            </SheetHeader>
            <nav className="flex flex-col gap-0.5 p-2">
              {NAV_ITEMS.map((item) => {
                const active = isNavItemActive(pathname, item);
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setOpen(false)}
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
          </SheetContent>
        </Sheet>
      </div>
    </header>
  );
}
