import { LineChart } from "lucide-react";

import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";

export default async function StockDetailPage({
  params,
}: {
  params: Promise<{ ticker: string }>;
}) {
  const { ticker } = await params;
  const symbol = ticker.toUpperCase();

  return (
    <>
      <PageHeader
        title={symbol}
        subtitle="Overview · Chart · Indicators · News"
      />
      <EmptyState
        icon={LineChart}
        title={`Chưa có dữ liệu cho ${symbol}`}
        description={`Màn này đọc GET /api/stock/${symbol}, /signal, /indicators và /prices (front_end.md §4/§7). Chưa gọi endpoint nào ở bước scaffold này.`}
      />
    </>
  );
}
