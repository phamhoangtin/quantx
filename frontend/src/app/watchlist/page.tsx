import { Eye } from "lucide-react";

import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";

export default function WatchlistPage() {
  return (
    <>
      <PageHeader title="Theo dõi" subtitle="Danh sách mã đang theo dõi" />
      <EmptyState
        icon={Eye}
        title="Chưa có endpoint cho watchlist"
        description="front_end.md §7 chưa liệt kê endpoint watchlist. Cần backend bổ sung (ví dụ GET /api/watchlist) trước khi màn này có dữ liệu thật."
      />
    </>
  );
}
