import { notFound } from "next/navigation";
import { ServerCrash } from "lucide-react";

import {
  API_BASE_URL,
  ApiError,
  getStock,
  getStockIndicators,
  getStockPrices,
  getStockSignal,
} from "@/lib/api/client";
import type { StockSummary } from "@/lib/api/types";
import { INDICATOR_GROUPS } from "@/lib/stock/indicator-groups";
import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";
import { WarningsBanner } from "@/components/shared/warnings-banner";
import { StockHeader } from "@/components/stocklens/stock-header";
import { PriceChart } from "@/components/stocklens/price-chart";
import { AttributionPlaceholder } from "@/components/stocklens/attribution-placeholder";
import { IndicatorGroup } from "@/components/stocklens/indicator-group";

export default async function StockDetailPage({
  params,
}: {
  params: Promise<{ ticker: string }>;
}) {
  const { ticker: rawTicker } = await params;
  const ticker = rawTicker.toUpperCase();

  let stock: StockSummary;
  try {
    stock = await getStock(ticker);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      notFound();
    }
    const message = error instanceof Error ? error.message : String(error);
    return (
      <>
        <PageHeader title={ticker} />
        <EmptyState
          icon={ServerCrash}
          title="Không lấy được dữ liệu mã này"
          description={`GET ${API_BASE_URL}/stock/${ticker} không phản hồi. Kiểm tra backend FastAPI đang chạy (uvicorn app.main:app --port 8000) rồi tải lại trang. Chi tiết: ${message}`}
        />
      </>
    );
  }

  // Three parallel fetches — a failure in any one must not blank the page;
  // each section below degrades independently instead.
  const [indicatorsResult, pricesResult, signalResult] = await Promise.allSettled([
    getStockIndicators(ticker),
    getStockPrices(ticker),
    getStockSignal(ticker),
  ]);

  const indicators = indicatorsResult.status === "fulfilled" ? indicatorsResult.value : null;
  const prices = pricesResult.status === "fulfilled" ? pricesResult.value : null;
  const signalResponse = signalResult.status === "fulfilled" ? signalResult.value : null;

  const allWarnings = [
    ...(indicators?.warnings ?? []),
    ...(signalResponse?.warnings ?? []),
  ];

  return (
    <>
      <StockHeader
        stock={stock}
        signal={signalResponse?.signal ?? null}
        indicatorsAsOf={indicators?.as_of ?? null}
      />

      <div className="space-y-5 p-6">
        <WarningsBanner warnings={allWarnings} />

        <section>
          <h2 className="mb-2 text-xs font-medium tracking-wide text-muted-foreground uppercase">
            Biểu đồ giá
          </h2>
          {prices ? (
            <PriceChart bars={prices.prices} />
          ) : (
            <div className="flex h-[360px] items-center justify-center rounded-lg border border-border text-sm text-muted-foreground">
              Không lấy được dữ liệu giá cho biểu đồ
            </div>
          )}
        </section>

        <AttributionPlaceholder />

        <section>
          <h2 className="mb-2 text-xs font-medium tracking-wide text-muted-foreground uppercase">
            Chỉ số chi tiết
          </h2>
          {indicators && Object.keys(indicators.indicators).length > 0 ? (
            <div className="grid gap-2">
              {INDICATOR_GROUPS.map((group) => (
                <IndicatorGroup
                  key={group.key}
                  group={group}
                  indicators={indicators.indicators}
                  percentiles={indicators.percentiles}
                />
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">
              Chưa có dữ liệu chỉ báo cho mã này.
            </p>
          )}
        </section>
      </div>
    </>
  );
}
