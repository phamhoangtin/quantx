"use client";

import * as React from "react";
import Link from "next/link";
import { Loader2, Plus, Trash2 } from "lucide-react";

import { addToWatchlist, removeFromWatchlist } from "@/lib/api/client";
import type { WatchlistResponse } from "@/lib/api/types";
import { formatDateVN, formatPercent, formatPriceVN, formatScore } from "@/lib/format";
import { signClass } from "@/lib/sign-class";
import { RecommendationPill } from "@/components/stocklens/recommendation-pill";
import { WarningsBanner } from "@/components/shared/warnings-banner";

/**
 * Watchlist screen body. Client component because everything here mutates.
 *
 * Every mutation endpoint returns the FULL refreshed view, so the new state
 * comes straight from the server response — no optimistic patching and no
 * second GET. That also means the derived numbers on screen (change %,
 * distance to target) always come from the backend, never recomputed here.
 *
 * `items` (what the user chose) and `suggestions` (what the scorer proposes)
 * stay two separate blocks, matching the API. Merging them would make a pinned
 * ticker look like a machine suggestion — or make it vanish when the scorer
 * changes its mind.
 */
export function WatchlistManager({ initial }: { initial: WatchlistResponse }) {
  const [data, setData] = React.useState(initial);
  const [ticker, setTicker] = React.useState("");
  const [targetPrice, setTargetPrice] = React.useState("");
  const [note, setNote] = React.useState("");
  const [pending, setPending] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);

  async function add(
    symbol: string,
    extra?: { target_price?: number | null; note?: string | null }
  ) {
    const clean = symbol.trim().toUpperCase();
    if (!clean) return;

    setPending(clean);
    setError(null);
    try {
      setData(await addToWatchlist({ ticker: clean, ...extra }));
      if (clean === ticker.trim().toUpperCase()) {
        setTicker("");
        setTargetPrice("");
        setNote("");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setPending(null);
    }
  }

  async function remove(symbol: string) {
    setPending(symbol);
    setError(null);
    try {
      setData(await removeFromWatchlist(symbol));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setPending(null);
    }
  }

  function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    const parsedTarget = targetPrice.trim() === "" ? null : Number(targetPrice);
    if (parsedTarget !== null && !Number.isFinite(parsedTarget)) {
      setError("Giá mục tiêu không phải là số.");
      return;
    }
    void add(ticker, {
      target_price: parsedTarget,
      note: note.trim() === "" ? null : note.trim(),
    });
  }

  const busy = pending !== null;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
        {/* Hai mốc ngày khác nhau — giá chạy tới hôm qua, signal đang freeze.
            Gộp làm một là nói rằng điểm được chấm trên giá hôm nay. */}
        <span className="mono-num rounded-md border border-border px-2 py-1">
          Giá: tới {formatDateVN(data.as_of_price)}
        </span>
        <span className="mono-num rounded-md border border-border px-2 py-1">
          Điểm: tới {formatDateVN(data.as_of_signal)}
        </span>
      </div>

      <WarningsBanner warnings={data.warnings} />

      <form
        onSubmit={onSubmit}
        className="flex flex-wrap items-end gap-2 rounded-lg border border-border p-3"
      >
        <label className="flex flex-col gap-1">
          <span className="text-xs text-muted-foreground">Mã</span>
          <input
            value={ticker}
            onChange={(e) => setTicker(e.target.value.toUpperCase())}
            placeholder="FPT"
            className="mono-num h-9 w-28 rounded-md border border-border bg-background px-2.5 text-sm outline-none focus:border-foreground/30 focus:ring-2 focus:ring-foreground/10"
          />
        </label>

        <label className="flex flex-col gap-1">
          <span className="text-xs text-muted-foreground">
            Giá mục tiêu (VND thật)
          </span>
          <input
            value={targetPrice}
            onChange={(e) => setTargetPrice(e.target.value)}
            inputMode="numeric"
            placeholder="80000"
            className="mono-num h-9 w-36 rounded-md border border-border bg-background px-2.5 text-sm outline-none focus:border-foreground/30 focus:ring-2 focus:ring-foreground/10"
          />
        </label>

        <label className="flex min-w-40 flex-1 flex-col gap-1">
          <span className="text-xs text-muted-foreground">Ghi chú</span>
          <input
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="chờ nhịp chỉnh về EMA20"
            className="h-9 w-full rounded-md border border-border bg-background px-2.5 text-sm outline-none focus:border-foreground/30 focus:ring-2 focus:ring-foreground/10"
          />
        </label>

        <button
          type="submit"
          disabled={busy || ticker.trim() === ""}
          className="inline-flex h-9 items-center gap-1.5 rounded-md bg-foreground px-3 text-sm font-medium text-background disabled:opacity-50"
        >
          {busy ? (
            <Loader2 className="size-3.5 animate-spin" />
          ) : (
            <Plus className="size-3.5" />
          )}
          Theo dõi
        </button>
      </form>

      {error ? (
        <p className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </p>
      ) : null}

      {data.items.length === 0 ? (
        <p className="rounded-lg border border-dashed border-border px-4 py-6 text-center text-sm text-muted-foreground">
          Chưa theo dõi mã nào. Thêm ở trên, hoặc lấy từ danh sách gợi ý bên dưới.
        </p>
      ) : (
        <div className="overflow-x-auto rounded-lg border border-border">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border bg-muted/40 text-left text-xs text-muted-foreground">
                {[
                  "Mã",
                  "Giá",
                  "Thay đổi",
                  "Điểm",
                  "Khuyến nghị",
                  "Giá mục tiêu",
                  "Còn cách",
                  "Theo dõi từ",
                  "Ghi chú",
                  "",
                ].map((col, i) => (
                  <th
                    key={`${col}-${i}`}
                    className="px-3 py-2 font-medium whitespace-nowrap"
                  >
                    {col}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.items.map((item) => (
                <tr key={item.id} className="border-b border-border last:border-b-0">
                  <td className="px-3 py-2.5 align-top">
                    <Link
                      href={`/stock/${encodeURIComponent(item.ticker)}`}
                      className="mono-num font-medium hover:underline"
                    >
                      {item.ticker}
                    </Link>
                    <div className="max-w-40 truncate text-xs text-muted-foreground">
                      {item.name ?? "—"}
                    </div>
                  </td>
                  <td className="mono-num px-3 py-2.5 align-top whitespace-nowrap">
                    {formatPriceVN(item.close)}
                  </td>
                  <td
                    className={`mono-num px-3 py-2.5 align-top whitespace-nowrap ${signClass(
                      item.change_pct
                    )}`}
                  >
                    {formatPercent(item.change_pct)}
                  </td>
                  <td className="mono-num px-3 py-2.5 align-top whitespace-nowrap">
                    {formatScore(item.composite_score)}
                  </td>
                  <td className="px-3 py-2.5 align-top whitespace-nowrap">
                    <RecommendationPill recommendation={item.recommendation} />
                  </td>
                  <td className="mono-num px-3 py-2.5 align-top whitespace-nowrap">
                    {formatPriceVN(item.target_price)}
                  </td>
                  <td
                    className={`mono-num px-3 py-2.5 align-top whitespace-nowrap ${signClass(
                      item.distance_to_target_pct
                    )}`}
                  >
                    {formatPercent(item.distance_to_target_pct)}
                  </td>
                  <td className="mono-num px-3 py-2.5 align-top whitespace-nowrap">
                    {formatDateVN(item.added_date)}
                  </td>
                  <td className="max-w-48 px-3 py-2.5 align-top text-xs text-muted-foreground">
                    {item.note ?? "—"}
                  </td>
                  <td className="px-3 py-2.5 align-top">
                    <button
                      type="button"
                      onClick={() => void remove(item.ticker)}
                      disabled={busy}
                      aria-label={`Bỏ theo dõi ${item.ticker}`}
                      className="inline-flex size-7 items-center justify-center rounded-md text-muted-foreground hover:bg-secondary hover:text-destructive disabled:opacity-50"
                    >
                      {pending === item.ticker ? (
                        <Loader2 className="size-3.5 animate-spin" />
                      ) : (
                        <Trash2 className="size-3.5" />
                      )}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <section>
        <h2 className="mb-1 text-xs font-medium tracking-wide text-muted-foreground uppercase">
          Gợi ý từ scorer
        </h2>
        <p className="mb-2 text-xs text-muted-foreground">
          Cohort BUY/WATCH phiên {formatDateVN(data.as_of_signal)} — máy chấm, tính lại
          mỗi phiên. Thêm vào danh sách trên thì mới được giữ lại.
        </p>

        {data.suggestions.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            Không có gợi ý nào (hoặc đã theo dõi hết).
          </p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {data.suggestions.map((s) => (
              <div
                key={s.ticker}
                className="flex items-center gap-2 rounded-md border border-border px-2.5 py-1.5"
              >
                <Link
                  href={`/stock/${encodeURIComponent(s.ticker)}`}
                  className="mono-num text-sm font-medium hover:underline"
                >
                  {s.ticker}
                </Link>
                <span className="mono-num text-xs text-muted-foreground">
                  {formatScore(s.composite_score)}
                </span>
                <RecommendationPill recommendation={s.recommendation} />
                <button
                  type="button"
                  onClick={() => void add(s.ticker)}
                  disabled={busy}
                  aria-label={`Theo dõi ${s.ticker}`}
                  className="inline-flex size-6 items-center justify-center rounded text-muted-foreground hover:bg-secondary hover:text-foreground disabled:opacity-50"
                >
                  {pending === s.ticker ? (
                    <Loader2 className="size-3.5 animate-spin" />
                  ) : (
                    <Plus className="size-3.5" />
                  )}
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
