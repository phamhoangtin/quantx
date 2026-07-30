import { Wallet } from "lucide-react";

import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";

export default function PortfolioPage() {
  return (
    <>
      <PageHeader
        title="Danh mục"
        subtitle="Core / sleeve — hai dòng P&L tách rời, cap live, entitlement check"
      />
      <EmptyState
        icon={Wallet}
        title="Màn danh mục chưa build"
        description="GET /api/portfolio và type PortfolioResponse đã sẵn sàng ở lib/api. UI core/sleeve (front_end.md §5) là màn quan trọng nhất, sẽ build ở bước riêng sau khi review scaffold này."
      />
    </>
  );
}
