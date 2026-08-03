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
import type { StockPricesResponse, StockSummary } from "@/lib/api/types";
import { INDICATOR_GROUPS } from "@/lib/stock/indicator-groups";
import {
  chartRangeFrom,
  parseChartRange,
  RANGE_LABELS,
} from "@/lib/stock/range";
import { formatDateVN, formatInt } from "@/lib/format";
import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";
import { WarningsBanner } from "@/components/shared/warnings-banner";
import { StockHeader } from "@/components/stocklens/stock-header";
import { PriceChart } from "@/components/stocklens/price-chart";
import { ChartRangeTabs } from "@/components/stocklens/chart-range-tabs";
import { TickerSwitcher } from "@/components/stocklens/ticker-switcher";
import { AttributionPlaceholder } from "@/components/stocklens/attribution-placeholder";
import { IndicatorGroup } from "@/components/stocklens/indicator-group";

/** Today in ISO — the anchor for the requested price window. */
function todayIso(): string {
  return new Date().toISOString().slice(0, 10);
}

export default async function StockDetailPage({
  params,
  searchParams,
}: {
  params: Promise<{ ticker: string }>;
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  const [{ ticker: rawTicker }, query] = await Promise.all([params, searchParams]);
  const ticker = rawTicker.toUpperCase();
  const range = parseChartRange(query.range);

  // All four requests go out together. Previously `getStock()` was awaited
  // first and the other three only started after it — a round trip of pure
  // waiting, since none of them need its result.
  //
  // The price window is anchored on today rather than on the data's `as_of`
  // (which only arrives with `getStock`). That is right whenever prices are
  // current; when they are badly stale the first fetch comes back empty and
  // we retry below, anchored on the real last trading day.
  const [stockResult, indicatorsResult, pricesResult, signalResult] =
    await Promise.allSettled([
      getStock(ticker),
      getStockIndicators(ticker),
      getStockPrices(ticker, { from: chartRangeFrom(range, todayIso()) }),
      getStockSignal(ticker),
    ]);

  if (stockResult.status === "rejected") {
    const error = stockResult.reason;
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

  const stock: StockSummary = stockResult.value;
  const indicators =
    indicatorsResult.status === "fulfilled" ? indicatorsResult.value : null;
  const signalResponse =
    signalResult.status === "fulfilled" ? signalResult.value : null;

  let prices: StockPricesResponse | null =
    pricesResult.status === "fulfilled" ? pricesResult.value : null;

  // Data older than the requested window (sync lagging) → the today-anchored
  // window is empty. Retry once anchored on the last trading day we actually
  // have, so the chart shows the newest data instead of nothing.
  if (prices !== null && prices.count === 0 && stock.as_of) {
    try {
      prices = await getStockPrices(ticker, {
        from: chartRangeFrom(range, stock.as_of),
      });
    } catch {
      // Keep the empty result — the empty-chart branch below explains it.
    }
  }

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
        <TickerSwitcher current={ticker} />

        <WarningsBanner warnings={allWarnings} />

        <section>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
              Biểu đồ giá
            </h2>
            <ChartRangeTabs ticker={ticker} active={range} />
          </div>

          {prices && prices.count > 0 ? (
            <>
              <PriceChart bars={prices.prices} />
              <p className="mono-num mt-1.5 text-xs text-muted-foreground">
                {RANGE_LABELS[range]} · {formatInt(prices.count)} phiên ·{" "}
                {formatDateVN(prices.start)} → {formatDateVN(prices.end)}
                {prices.truncated ? " · đã cắt bớt phiên cũ nhất" : ""}
              </p>
            </>
          ) : (
            <div className="flex h-[360px] items-center justify-center rounded-lg border border-border text-sm text-muted-foreground">
              {prices
                ? "Không có phiên nào trong khoảng đã chọn"
                : "Không lấy được dữ liệu giá cho biểu đồ"}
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
