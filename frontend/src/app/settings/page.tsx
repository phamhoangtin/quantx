import { Settings } from "lucide-react";

import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";

export default function SettingsPage() {
  return (
    <>
      <PageHeader title="Cài đặt" subtitle="Cấu hình hiển thị và ứng dụng" />
      <EmptyState
        icon={Settings}
        title="Chưa có cấu hình nào"
        description="Chế độ sáng/tối đang bật ở sidebar. Các tuỳ chọn khác (thị trường theo dõi, ngưỡng cảnh báo) sẽ thêm khi có yêu cầu cụ thể."
      />
    </>
  );
}
