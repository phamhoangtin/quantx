import { SearchX } from "lucide-react";

import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";

export default function StockNotFound() {
  return (
    <>
      <PageHeader title="Không tìm thấy mã" />
      <EmptyState
        icon={SearchX}
        title="Mã này không có trong bảng symbol"
        description="Kiểm tra lại ticker trên URL, hoặc mã chưa được backfill vào hệ thống."
      />
    </>
  );
}
