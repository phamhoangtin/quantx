import { ServerCrash } from "lucide-react";

import { API_BASE_URL, getWatchlist } from "@/lib/api/client";
import type { WatchlistResponse } from "@/lib/api/types";
import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/empty-state";
import { WatchlistManager } from "@/components/stocklens/watchlist-manager";

export default async function WatchlistPage() {
  let data: WatchlistResponse;
  try {
    data = await getWatchlist({ suggestions: 12 });
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    return (
      <>
        <PageHeader title="Theo dõi" subtitle="Danh sách mã đang theo dõi" />
        <EmptyState
          icon={ServerCrash}
          title="Không lấy được danh sách theo dõi"
          description={`GET ${API_BASE_URL}/watchlist không phản hồi. Kiểm tra backend FastAPI đang chạy (uvicorn app.main:app --port 8000) rồi tải lại trang. Chi tiết: ${message}`}
        />
      </>
    );
  }

  return (
    <>
      <PageHeader
        title="Theo dõi"
        subtitle="Danh sách bạn tự chọn — tách khỏi cohort WATCH của scorer"
      />
      <div className="p-6">
        <WatchlistManager initial={data} />
      </div>
    </>
  );
}
