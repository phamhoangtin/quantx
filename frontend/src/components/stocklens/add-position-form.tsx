"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Loader2, Plus, X } from "lucide-react";

import { createPosition } from "@/lib/api/client";
import type { Bucket } from "@/lib/api/types";
import { cn } from "@/lib/utils";

/**
 * Open a position from the UI.
 *
 * MONEY UNIT: every price field here is REAL VND — the number shown at the
 * broker (68000), not the thousand-VND convention that `price_daily` inherits
 * from vnstock (68). That matches `portfolio_position` (AGENTS.md), and the
 * backend flags a suspected unit mix-up in `warnings[]` on the next read
 * rather than silently "fixing" it.
 *
 * No client-side validation beyond what the input types give: the rules
 * (stop below entry, bucket must be core|sleeve, ticker must exist) live in
 * `portfolio_service` so the API, a CLI script and this form can't drift apart.
 * The server's Vietnamese message is what gets shown on failure.
 */
export function AddPositionForm() {
  const router = useRouter();
  const [open, setOpen] = React.useState(false);
  const [submitting, setSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const [form, setForm] = React.useState({
    ticker: "",
    quantity: "",
    entry_price: "",
    bucket: "core" as Bucket,
    entry_date: "",
    strategy_type: "",
    stop_loss: "",
    target_price: "",
    notes: "",
  });

  function set<K extends keyof typeof form>(key: K, value: (typeof form)[K]) {
    setForm((f) => ({ ...f, [key]: value }));
  }

  function optionalNumber(raw: string): number | null {
    return raw.trim() === "" ? null : Number(raw);
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);

    const quantity = Number(form.quantity);
    const entryPrice = Number(form.entry_price);
    if (!Number.isFinite(quantity) || !Number.isFinite(entryPrice)) {
      setError("Số lượng và giá vốn phải là số.");
      return;
    }

    setSubmitting(true);
    try {
      await createPosition({
        ticker: form.ticker.trim().toUpperCase(),
        quantity,
        entry_price: entryPrice,
        bucket: form.bucket,
        entry_date: form.entry_date || null,
        strategy_type: form.strategy_type || null,
        stop_loss: optionalNumber(form.stop_loss),
        target_price: optionalNumber(form.target_price),
        notes: form.notes.trim() || null,
      });
      setForm({
        ticker: "",
        quantity: "",
        entry_price: "",
        bucket: "core",
        entry_date: "",
        strategy_type: "",
        stop_loss: "",
        target_price: "",
        notes: "",
      });
      setOpen(false);
      // Server Component re-render — the snapshot (P&L, cap %, entitlement)
      // is recomputed server-side rather than patched here.
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSubmitting(false);
    }
  }

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="inline-flex h-9 items-center gap-1.5 rounded-md border border-border px-3 text-sm font-medium hover:bg-secondary"
      >
        <Plus className="size-3.5" />
        Thêm vị thế
      </button>
    );
  }

  return (
    <form
      onSubmit={onSubmit}
      className="space-y-3 rounded-lg border border-border p-4"
    >
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-medium">Thêm vị thế</h3>
        <button
          type="button"
          onClick={() => setOpen(false)}
          aria-label="Đóng"
          className="inline-flex size-7 items-center justify-center rounded-md text-muted-foreground hover:bg-secondary"
        >
          <X className="size-4" />
        </button>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Field label="Mã" required>
          <input
            required
            value={form.ticker}
            onChange={(e) => set("ticker", e.target.value.toUpperCase())}
            placeholder="FPT"
            className={inputClass}
          />
        </Field>

        <Field label="Số lượng" required>
          <input
            required
            inputMode="numeric"
            value={form.quantity}
            onChange={(e) => set("quantity", e.target.value)}
            placeholder="1000"
            className={inputClass}
          />
        </Field>

        <Field label="Giá vốn (VND thật)" required>
          <input
            required
            inputMode="numeric"
            value={form.entry_price}
            onChange={(e) => set("entry_price", e.target.value)}
            placeholder="68000"
            className={inputClass}
          />
        </Field>

        <Field label="Bucket">
          <select
            value={form.bucket}
            onChange={(e) => set("bucket", e.target.value as Bucket)}
            className={inputClass}
          >
            <option value="core">core</option>
            <option value="sleeve">sleeve</option>
          </select>
        </Field>

        <Field label="Ngày vào">
          <input
            type="date"
            value={form.entry_date}
            onChange={(e) => set("entry_date", e.target.value)}
            className={inputClass}
          />
        </Field>

        <Field label="Loại">
          <select
            value={form.strategy_type}
            onChange={(e) => set("strategy_type", e.target.value)}
            className={inputClass}
          >
            <option value="">—</option>
            <option value="swing">swing</option>
            <option value="position">position</option>
          </select>
        </Field>

        <Field label="Stop loss (VND)">
          <input
            inputMode="numeric"
            value={form.stop_loss}
            onChange={(e) => set("stop_loss", e.target.value)}
            placeholder="62000"
            className={inputClass}
          />
        </Field>

        <Field label="Giá mục tiêu (VND)">
          <input
            inputMode="numeric"
            value={form.target_price}
            onChange={(e) => set("target_price", e.target.value)}
            placeholder="85000"
            className={inputClass}
          />
        </Field>
      </div>

      <Field label="Ghi chú">
        <input
          value={form.notes}
          onChange={(e) => set("notes", e.target.value)}
          placeholder="mua theo tín hiệu 2026-08-01"
          className={cn(inputClass, "w-full")}
        />
      </Field>

      <p className="text-xs text-muted-foreground">
        Giá nhập theo <strong>VND thật</strong> — đúng con số ở broker (68.000), không
        phải nghìn-VND (68). Vị thế <code className="mono-num">sleeve</code> tính vào
        trần 10% (cứng 15%) và bị cảnh báo nếu giữ quá 40 ngày.
      </p>

      {error ? (
        <p className="rounded-md border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {error}
        </p>
      ) : null}

      <button
        type="submit"
        disabled={submitting}
        className="inline-flex h-9 items-center gap-1.5 rounded-md bg-foreground px-3 text-sm font-medium text-background disabled:opacity-50"
      >
        {submitting ? (
          <Loader2 className="size-3.5 animate-spin" />
        ) : (
          <Plus className="size-3.5" />
        )}
        Lưu vị thế
      </button>
    </form>
  );
}

const inputClass =
  "h-9 w-full rounded-md border border-border bg-background px-2.5 text-sm outline-none focus:border-foreground/30 focus:ring-2 focus:ring-foreground/10";

function Field({
  label,
  required,
  children,
}: {
  label: string;
  required?: boolean;
  children: React.ReactNode;
}) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-xs text-muted-foreground">
        {label}
        {required ? <span className="text-destructive"> *</span> : null}
      </span>
      {children}
    </label>
  );
}
