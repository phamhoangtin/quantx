import { MessageCircleQuestion } from "lucide-react";

import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";

export default function AskPage() {
  return (
    <>
      <PageHeader title="Hỏi đáp" subtitle="Đặt câu hỏi bằng ngôn ngữ tự nhiên" />
      <EmptyState
        icon={MessageCircleQuestion}
        title="Chưa có endpoint Q&A"
        description="Backend có qa_agent.py (câu hỏi → SQL → trả lời) nhưng front_end.md §7 chưa liệt kê REST endpoint cho nó. Cần backend bổ sung trước khi màn này có dữ liệu thật."
      />
    </>
  );
}
