import { FlaskConical, ServerCrash } from "lucide-react";

import { API_BASE_URL, getBacktestRuns } from "@/lib/api/client";
import type { BacktestRun, BacktestRunsResponse } from "@/lib/api/types";
import { formatDateVN } from "@/lib/format";
import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";
import { WarningsBanner } from "@/components/shared/warnings-banner";
import { BacktestRunsTable } from "@/components/stocklens/backtest-runs-table";

/**
 * Sort by arm, then horizon, then commission — the order the A/B table is read
 * in, not the order rows happen to sit in the DB.
 */
function sortRuns(runs: BacktestRun[]): BacktestRun[] {
  const num = (run: BacktestRun, key: string) =>
    typeof run.params[key] === "number" ? (run.params[key] as number) : 0;
  return [...runs].sort(
    (a, b) =>
      String(a.params.arm ?? "").localeCompare(String(b.params.arm ?? "")) ||
      num(a, "horizon_days") - num(b, "horizon_days") ||
      num(a, "commission_bps") - num(b, "commission_bps")
  );
}

function firstString(runs: BacktestRun[], key: string): string | null {
  for (const run of runs) {
    const value = run.params[key];
    if (typeof value === "string") return value;
  }
  return null;
}

export default async function BacktestPage() {
  let data: BacktestRunsResponse;
  try {
    data = await getBacktestRuns({ limit: 200 });
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    return (
      <>
        <PageHeader title="Backtest" subtitle="Kết quả validation" />
        <EmptyState
          icon={ServerCrash}
          title="Không lấy được kết quả backtest"
          description={`GET ${API_BASE_URL}/backtest/runs không phản hồi. Kiểm tra backend FastAPI đang chạy (uvicorn app.main:app --port 8000) rồi tải lại trang. Chi tiết: ${message}`}
        />
      </>
    );
  }

  const runs = sortRuns(data.runs);
  const asOf = firstString(runs, "as_of");
  const benchmark = firstString(runs, "benchmark");
  const engine = firstString(runs, "engine");

  return (
    <>
      <PageHeader
        title="Backtest"
        subtitle="Kết quả validation — vectorbt, A/B theo arm/horizon/phí"
      />

      <div className="space-y-4 p-6">
        <WarningsBanner warnings={data.warnings} />

        {runs.length === 0 ? (
          <EmptyState
            icon={FlaskConical}
            title="Chưa có kết quả backtest"
            description="Bảng backtest_run chưa có dòng nào. Chạy scripts/run_validation.py để sinh kết quả A/B rồi tải lại trang."
          />
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <span className="mono-num rounded-md border border-border px-2 py-1">
                Signal as-of: {formatDateVN(asOf)}
              </span>
              <span className="mono-num rounded-md border border-border px-2 py-1">
                Benchmark: {benchmark ?? "—"}
              </span>
              <span className="mono-num rounded-md border border-border px-2 py-1">
                Engine: {engine ?? "—"}
              </span>
              <span className="mono-num rounded-md border border-border px-2 py-1">
                {runs.length} run · chạy lần cuối {formatDateVN(data.latest_run_at)}
              </span>
            </div>

            {/* Đọc bảng này cẩn thận: mọi arm đều là MỘT as-of date duy nhất.
                Excess dương không có nghĩa scorer có alpha — n=1 thì chưa kết
                luận được gì. Diễn giải đầy đủ nằm ở docs/ab_testing_context.md. */}
            <p className="text-xs text-muted-foreground">
              Toàn bộ run dưới đây chấm trên <strong>một as-of date duy nhất</strong> —
              chưa đủ mẫu để kết luận scorer có alpha hay không. Xem{" "}
              <code className="mono-num">docs/ab_testing_context.md</code> để biết cách đọc.
            </p>

            <BacktestRunsTable runs={runs} />
          </>
        )}
      </div>
    </>
  );
}
