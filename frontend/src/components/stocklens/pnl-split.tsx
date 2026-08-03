import type { PortfolioBucketSummary } from "@/lib/api/types";
import { formatInt, formatLargeValue } from "@/lib/format";
import { signClass } from "@/lib/sign-class";
import { BucketBadge } from "@/components/stocklens/bucket-badge";
import { Card } from "@/components/ui/card";

/**
 * Two separate P&L lines, core and sleeve — never merged into one account
 * total (front_end.md §5.1). `core`/`sleeve` can be absent from the
 * `buckets` map in principle (defensive; the backend currently always sends
 * both keys with zeroed counts).
 */
export function PnLSplit({
  core,
  sleeve,
}: {
  core: PortfolioBucketSummary | undefined;
  sleeve: PortfolioBucketSummary | undefined;
}) {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
      <BucketPnLCard bucket="core" summary={core} />
      <BucketPnLCard bucket="sleeve" summary={sleeve} />
    </div>
  );
}

function BucketPnLCard({
  bucket,
  summary,
}: {
  bucket: string;
  summary: PortfolioBucketSummary | undefined;
}) {
  return (
    <Card className="gap-3 px-4 py-4">
      <div className="flex items-center justify-between">
        <BucketBadge bucket={bucket} />
        {summary ? (
          <span className="mono-num text-xs text-muted-foreground">
            {formatInt(summary.open_count)}/{formatInt(summary.position_count)}{" "}
            vị thế đang mở
          </span>
        ) : null}
      </div>

      {!summary ? (
        <p className="text-sm text-muted-foreground">
          Chưa có dữ liệu cho bucket này.
        </p>
      ) : (
        <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
          <Metric label="Giá trị thị trường" value={formatLargeValue(summary.market_value)} />
          <Metric label="Vốn (cost basis)" value={formatLargeValue(summary.cost_basis)} />
          <Metric
            label="Lãi/lỗ chưa chốt"
            value={formatLargeValue(summary.unrealized_pnl)}
            valueClassName={signClass(summary.unrealized_pnl)}
          />
          <Metric
            label="Lãi/lỗ đã chốt"
            value={formatLargeValue(summary.realized_pnl)}
            valueClassName={signClass(summary.realized_pnl)}
          />
        </dl>
      )}
    </Card>
  );
}

function Metric({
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
      <dd className={`mono-num text-base font-medium ${valueClassName ?? ""}`}>
        {value}
      </dd>
    </div>
  );
}
