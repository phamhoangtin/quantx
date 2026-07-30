import { Sunrise } from "lucide-react";

import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";

export default function TodayPage() {
  return (
    <>
      <PageHeader
        title="Hôm nay"
        subtitle="Tín hiệu BUY / WATCH tính lúc 07:00 SGT, sau khi qua hard filter"
      />
      <EmptyState
        icon={Sunrise}
        title="Chưa có danh sách tín hiệu"
        description="Màn này đọc GET /api/signals/today?market=VN&rec=BUY,WATCH để hiển thị danh sách tín hiệu hôm nay. Endpoint chưa được gọi ở bước scaffold này."
      />
    </>
  );
}
