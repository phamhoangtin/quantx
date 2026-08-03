import type { PortfolioPosition } from "@/lib/api/types";
import {
  formatDateVN,
  formatInt,
  formatLargeValue,
  formatPercent,
  formatPriceVN,
} from "@/lib/format";
import { signClass } from "@/lib/sign-class";
import { BucketBadge } from "@/components/stocklens/bucket-badge";
import { HoldingPeriodAlarm } from "@/components/stocklens/holding-period-alarm";

const COLUMNS = [
  "Mã",
  "Thị trường",
  "Trạng thái",
  "Loại",
  "Ngày vào",
  "Giá vào",
  "SL",
  "Giá trị TT",
  "Vốn",
  "Lãi/lỗ chưa chốt",
  "Lãi/lỗ đã chốt",
  "Ngày nắm giữ",
] as const;

/**
 * Full position list. Real `<table>` at `md` and up (wrapped in
 * `overflow-x-auto` — it's a dense analysis table, not meant to be squeezed);
 * stacked cards below `md` (front_end.md §8 — no horizontal-scroll-of-tiny-text
 * on mobile).
 */
export function PositionsTable({ positions }: { positions: PortfolioPosition[] }) {
  return (
    <div>
      <div className="hidden overflow-x-auto rounded-lg border border-border md:block">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border bg-muted/40 text-left text-xs text-muted-foreground">
              {COLUMNS.map((col) => (
                <th key={col} className="px-3 py-2 font-medium whitespace-nowrap">
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {positions.map((p) => (
              <tr key={p.id} className="border-b border-border last:border-b-0">
                <td className="px-3 py-2.5 align-top">
                  <div className="font-medium">{p.ticker}</div>
                  <div className="mt-1">
                    <BucketBadge bucket={p.bucket} />
                  </div>
                </td>
                <td className="px-3 py-2.5 align-top whitespace-nowrap">
                  {p.market ?? "—"}
                </td>
                <td className="px-3 py-2.5 align-top whitespace-nowrap">
                  {p.status ?? "—"}
                </td>
                <td className="px-3 py-2.5 align-top whitespace-nowrap">
                  {p.strategy_type ?? "—"}
                </td>
                <td className="mono-num px-3 py-2.5 align-top whitespace-nowrap">
                  {formatDateVN(p.entry_date)}
                </td>
                <td className="mono-num px-3 py-2.5 align-top whitespace-nowrap">
                  {formatPriceVN(p.entry_price)}
                </td>
                <td className="mono-num px-3 py-2.5 align-top whitespace-nowrap">
                  {formatInt(p.quantity)}
                </td>
                <td className="mono-num px-3 py-2.5 align-top whitespace-nowrap">
                  {formatLargeValue(p.market_value)}
                </td>
                <td className="mono-num px-3 py-2.5 align-top whitespace-nowrap">
                  {formatLargeValue(p.cost_basis)}
                </td>
                <td className="mono-num px-3 py-2.5 align-top whitespace-nowrap">
                  <span className={signClass(p.unrealized_pnl)}>
                    {formatLargeValue(p.unrealized_pnl)}
                  </span>
                  {p.unrealized_pnl_pct !== null ? (
                    <span className={`ml-1 text-xs ${signClass(p.unrealized_pnl_pct)}`}>
                      ({formatPercent(p.unrealized_pnl_pct)})
                    </span>
                  ) : null}
                </td>
                <td className="mono-num px-3 py-2.5 align-top whitespace-nowrap">
                  <span className={signClass(p.realized_pnl)}>
                    {formatLargeValue(p.realized_pnl)}
                  </span>
                </td>
                <td className="mono-num px-3 py-2.5 align-top whitespace-nowrap">
                  <div>{formatInt(p.holding_days)}</div>
                  <HoldingPeriodAlarm alarm={p.holding_period_alarm} holdingDays={p.holding_days} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <ul className="space-y-3 md:hidden">
        {positions.map((p) => (
          <li key={p.id} className="rounded-lg border border-border p-4">
            <div className="flex items-center justify-between">
              <span className="font-medium">{p.ticker}</span>
              <BucketBadge bucket={p.bucket} />
            </div>
            <div className="mt-1 text-xs text-muted-foreground">
              {(p.market ?? "—") +
                " · " +
                (p.status ?? "—") +
                " · " +
                (p.strategy_type ?? "—")}
            </div>

            <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
              <MobileField label="Ngày vào" value={formatDateVN(p.entry_date)} />
              <MobileField label="Giá vào" value={formatPriceVN(p.entry_price)} />
              <MobileField label="Số lượng" value={formatInt(p.quantity)} />
              <MobileField label="Giá trị TT" value={formatLargeValue(p.market_value)} />
              <MobileField label="Vốn" value={formatLargeValue(p.cost_basis)} />
              <MobileField
                label="Lãi/lỗ chưa chốt"
                value={formatLargeValue(p.unrealized_pnl)}
                valueClassName={signClass(p.unrealized_pnl)}
              />
              <MobileField
                label="Lãi/lỗ đã chốt"
                value={formatLargeValue(p.realized_pnl)}
                valueClassName={signClass(p.realized_pnl)}
              />
              <MobileField label="Ngày nắm giữ" value={formatInt(p.holding_days)} />
            </dl>
            <HoldingPeriodAlarm alarm={p.holding_period_alarm} holdingDays={p.holding_days} />
          </li>
        ))}
      </ul>
    </div>
  );
}

function MobileField({
  label,
  value,
  valueClassName,
}: {
  label: string;
  value: string;
  valueClassName?: string;
}) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className={`mono-num ${valueClassName ?? ""}`}>{value}</dd>
    </div>
  );
}
