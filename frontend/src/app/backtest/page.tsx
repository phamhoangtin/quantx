import { FlaskConical } from "lucide-react";

import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";

export default function BacktestPage() {
  return (
    <>
      <PageHeader
        title="Backtest"
        subtitle="Kết quả validation — vectorbt, A/B theo arm/horizon/phí"
      />
      <EmptyState
        icon={FlaskConical}
        title="Chưa có kết quả backtest"
        description="Màn này đọc GET /api/backtest/runs (front_end.md §7) để hiển thị equity curve và bảng A/B. Chưa gọi endpoint ở bước scaffold này."
      />
    </>
  );
}
