import { ServerCrash, Sunrise } from "lucide-react";

import { API_BASE_URL, getTodaySignals } from "@/lib/api/client";
import { formatDateVN, formatInt } from "@/lib/format";
import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";
import { WarningsBanner } from "@/components/shared/warnings-banner";
import { SignalCard } from "@/components/quantx/signal-card";
import { FEED_MARKETS, MarketSwitcher } from "@/components/quantx/market-switcher";
import type { TodaySignalsResponse } from "@/lib/api/types";

export default async function TodayPage({
  searchParams,
}: {
  searchParams: Promise<{ market?: string }>;
}) {
  const marketParam = (await searchParams).market?.toUpperCase();
  const selectedMarket = (FEED_MARKETS as readonly string[]).includes(
    marketParam ?? ""
  )
    ? (marketParam as string)
    : "VN";

  let data: TodaySignalsResponse;
  try {
    data = await getTodaySignals({ market: selectedMarket, rec: "BUY,WATCH" });
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    return (
      <>
        <PageHeader title="Hôm nay" subtitle="Tín hiệu BUY / WATCH" />
        <EmptyState
          icon={ServerCrash}
          title="Không lấy được danh sách tín hiệu"
          description={`GET ${API_BASE_URL}/signals/today không phản hồi. Kiểm tra backend FastAPI đang chạy (uvicorn app.main:app --port 8000) rồi tải lại trang. Chi tiết: ${message}`}
        />
      </>
    );
  }

  const { as_of, requested_date, market, recommendations, count, signals, warnings } =
    data;

  return (
    <>
      <PageHeader title="Hôm nay" subtitle="Tín hiệu BUY / WATCH sau hard filter" />

      <div className="space-y-4 p-6">
        <MarketSwitcher active={market ?? selectedMarket} />

        {/* as_of must be impossible to miss — data is currently ~3 months stale. */}
        <div className="rounded-lg border border-warning/40 bg-warning/10 px-4 py-3">
          <p className="text-sm font-medium text-warning">
            Dữ liệu tính đến{" "}
            <span className="mono-num">{formatDateVN(as_of)}</span>
          </p>
          <p className="mt-0.5 text-xs text-muted-foreground">
            Đây là ngày signal engine chấm điểm gần nhất, không phải hôm nay — giá và điểm
            dưới đây thuộc về phiên đó.
          </p>
        </div>

        <p className="mono-num text-xs text-muted-foreground">
          {formatInt(count)} mã · lọc {recommendations.join(", ") || "—"} · thị trường{" "}
          {market ?? "—"}
        </p>

        <WarningsBanner warnings={warnings} />

        {signals.length === 0 ? (
          <EmptyState
            icon={Sunrise}
            title="Không có tín hiệu BUY/WATCH nào"
            description={`Không có mã nào qua hard filter cho ngày ${formatDateVN(
              as_of ?? requested_date
            )}. Chạy python scripts/run_scoring.py để tính lại tín hiệu.`}
          />
        ) : (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {signals.map((s) => (
              <SignalCard key={s.ticker} signal={s} />
            ))}
          </div>
        )}
      </div>
    </>
  );
}
