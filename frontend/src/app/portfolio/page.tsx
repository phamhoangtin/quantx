import { ServerCrash, Wallet } from "lucide-react";

import { API_BASE_URL, getPortfolio } from "@/lib/api/client";
import { formatDateVN, formatInt, formatLargeValue } from "@/lib/format";
import { isKnownBucket } from "@/lib/portfolio/bucket";
import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";
import { WarningsBanner } from "@/components/shared/warnings-banner";
import { MigrationBanner } from "@/components/stocklens/migration-banner";
import { PnLSplit } from "@/components/stocklens/pnl-split";
import { CapMeter } from "@/components/stocklens/cap-meter";
import { EntitlementPanel } from "@/components/stocklens/entitlement-panel";
import { PositionsTable } from "@/components/stocklens/positions-table";
import { AddPositionForm } from "@/components/stocklens/add-position-form";
import type { PortfolioResponse } from "@/lib/api/types";

export default async function PortfolioPage() {
  let data: PortfolioResponse;
  try {
    data = await getPortfolio();
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    return (
      <>
        <PageHeader title="Danh mục" subtitle="Core / sleeve" />
        <EmptyState
          icon={ServerCrash}
          title="Không lấy được dữ liệu danh mục"
          description={`GET ${API_BASE_URL}/portfolio không phản hồi. Kiểm tra backend FastAPI đang chạy (uvicorn app.main:app --port 8000) rồi tải lại trang. Chi tiết: ${message}`}
        />
      </>
    );
  }

  const { positions, buckets, totals, sleeve, schema_status, warnings, as_of } = data;

  // Runtime check (front_end.md §6 / fix b): `bucket` is typed as the
  // `Bucket` union, but that's erased at runtime — a bad row can still ship
  // something else through JSON. Name the offending ticker(s) and value(s)
  // instead of silently swallowing them.
  const unknownBucketWarnings = positions
    .filter((p) => !isKnownBucket(p.bucket))
    .map(
      (p) =>
        `Bucket không hợp lệ: '${p.bucket}' (mã ${p.ticker}) — kiểm tra dữ liệu portfolio_position.`
    );
  const allWarnings = [...warnings, ...unknownBucketWarnings];

  return (
    <>
      <PageHeader
        title="Danh mục"
        subtitle={`Core / sleeve · dữ liệu tính đến ${formatDateVN(as_of)}`}
      />

      <div className="space-y-4 p-6">
        {schema_status.migration_pending ? (
          <MigrationBanner notes={schema_status.notes} />
        ) : null}

        <WarningsBanner warnings={allWarnings} />

        <AddPositionForm />

        {positions.length === 0 ? (
          <EmptyState
            icon={Wallet}
            title="Chưa có vị thế nào"
            description="Bảng portfolio_position chưa có dòng nào. Bấm “Thêm vị thế” ở trên để mở vị thế đầu tiên — P&L, trần sleeve và entitlement sẽ hiện ngay sau đó."
          />
        ) : (
          <>
            <PnLSplit core={buckets.core} sleeve={buckets.sleeve} />
            <p className="mono-num text-xs text-muted-foreground">
              Tổng danh mục: {formatLargeValue(totals.market_value)} ·{" "}
              {formatInt(totals.position_count)} vị thế
            </p>

            <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
              <CapMeter capPct={sleeve.cap_pct} capStatus={sleeve.cap_status} />
              <EntitlementPanel sleeve={sleeve} />
            </div>

            <PositionsTable positions={positions} />
          </>
        )}
      </div>
    </>
  );
}
