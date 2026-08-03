"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Search, Loader2 } from "lucide-react";

import { searchSymbols } from "@/lib/api/client";
import type { SymbolSearchItem } from "@/lib/api/types";
import { cn } from "@/lib/utils";

const DEBOUNCE_MS = 200;
const RESULT_LIMIT = 8;

/**
 * Ticker switcher for the stock detail screen — type a code or a company name,
 * Enter to jump. Cmd/Ctrl+K focuses it.
 *
 * Client component on purpose: this is the one part of the screen that has to
 * react per keystroke. The data it hits (`/api/symbols`) is metadata only, so
 * a keystroke never triggers a scan of `price_daily`.
 *
 * Requests are debounced AND sequenced: an in-flight search is aborted when a
 * newer one starts, so a slow early response can't overwrite a fast later one
 * (the classic out-of-order autocomplete bug).
 */
export function TickerSwitcher({ current }: { current: string }) {
  const router = useRouter();
  const inputRef = React.useRef<HTMLInputElement>(null);
  const abortRef = React.useRef<AbortController | null>(null);

  const [query, setQuery] = React.useState("");
  const [results, setResults] = React.useState<SymbolSearchItem[]>([]);
  const [open, setOpen] = React.useState(false);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [highlight, setHighlight] = React.useState(0);

  // Cmd+K / Ctrl+K focuses the input from anywhere on the page.
  React.useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        inputRef.current?.focus();
        inputRef.current?.select();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  React.useEffect(() => {
    const term = query.trim();
    if (term === "") {
      setResults([]);
      setLoading(false);
      setError(null);
      return;
    }

    const timer = setTimeout(async () => {
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      setLoading(true);
      setError(null);
      try {
        const data = await searchSymbols(
          { q: term, limit: RESULT_LIMIT },
          { signal: controller.signal }
        );
        setResults(data.symbols);
        setHighlight(0);
      } catch (err) {
        if ((err as Error)?.name === "AbortError") return;
        setError("Không tìm được mã — kiểm tra backend đang chạy.");
        setResults([]);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, DEBOUNCE_MS);

    return () => clearTimeout(timer);
  }, [query]);

  function go(ticker: string) {
    setOpen(false);
    setQuery("");
    inputRef.current?.blur();
    router.push(`/stock/${encodeURIComponent(ticker.toUpperCase())}`);
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setHighlight((h) => Math.min(h + 1, results.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setHighlight((h) => Math.max(h - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      const picked = results[highlight];
      // No match list yet (still typing/debouncing) → try what was typed. The
      // detail page 404s honestly if the code doesn't exist.
      go(picked ? picked.ticker : query.trim());
    } else if (e.key === "Escape") {
      setOpen(false);
      inputRef.current?.blur();
    }
  }

  const showPanel = open && query.trim() !== "";

  return (
    <div className="relative w-full max-w-xs">
      <div className="relative">
        <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
        <input
          ref={inputRef}
          type="text"
          role="combobox"
          aria-expanded={showPanel}
          aria-controls="ticker-switcher-results"
          aria-label="Đổi mã chứng khoán"
          placeholder={`Đổi mã (đang xem ${current})`}
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 120)}
          onKeyDown={onKeyDown}
          className="h-9 w-full rounded-md border border-border bg-background pr-12 pl-8 text-sm outline-none placeholder:text-muted-foreground focus:border-foreground/30 focus:ring-2 focus:ring-foreground/10"
        />
        <kbd className="pointer-events-none absolute top-1/2 right-2 -translate-y-1/2 rounded border border-border px-1.5 py-0.5 text-[10px] text-muted-foreground">
          ⌘K
        </kbd>
      </div>

      {showPanel ? (
        <div
          id="ticker-switcher-results"
          role="listbox"
          className="absolute z-50 mt-1 w-full overflow-hidden rounded-md border border-border bg-background shadow-lg"
        >
          {loading && results.length === 0 ? (
            <div className="flex items-center gap-2 px-3 py-2.5 text-sm text-muted-foreground">
              <Loader2 className="size-3.5 animate-spin" />
              Đang tìm…
            </div>
          ) : null}

          {error ? (
            <div className="px-3 py-2.5 text-sm text-destructive">{error}</div>
          ) : null}

          {!loading && !error && results.length === 0 ? (
            <div className="px-3 py-2.5 text-sm text-muted-foreground">
              Không có mã nào khớp “{query.trim()}”
            </div>
          ) : null}

          {results.map((s, i) => (
            <button
              key={s.ticker}
              type="button"
              role="option"
              aria-selected={i === highlight}
              onMouseDown={(e) => e.preventDefault()}
              onMouseEnter={() => setHighlight(i)}
              onClick={() => go(s.ticker)}
              className={cn(
                "flex w-full items-baseline gap-2 px-3 py-2 text-left text-sm",
                i === highlight ? "bg-secondary" : "hover:bg-secondary/60"
              )}
            >
              <span className="mono-num font-medium">{s.ticker}</span>
              <span className="truncate text-xs text-muted-foreground">
                {s.name ?? "—"}
              </span>
              <span className="ml-auto text-[10px] text-muted-foreground">
                {s.market ?? ""}
              </span>
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}
