import Link from "next/link";

import { cn } from "@/lib/utils";

/**
 * Chọn thị trường cho feed "Hôm nay". Link đặt `?market=` — trang là Server
 * Component nên đổi sàn chỉ fetch lại cohort của sàn đó, không ship toàn bộ.
 * Mặc định VN khi không có param. Đây là bộ lọc, không phải route (nav.ts giữ nguyên).
 */
export const FEED_MARKETS = ["VN", "US", "HK", "SG", "JP"] as const;

export function MarketSwitcher({ active }: { active: string }) {
  const current = active.toUpperCase();
  return (
    <div className="flex items-center gap-1" role="group" aria-label="Thị trường">
      {FEED_MARKETS.map((market) => {
        const isActive = market === current;
        return (
          <Link
            key={market}
            href={market === "VN" ? "/" : `/?market=${market}`}
            prefetch={false}
            aria-current={isActive ? "true" : undefined}
            className={cn(
              "mono-num rounded-md px-2 py-1 text-xs transition-colors",
              isActive
                ? "bg-secondary font-medium text-foreground"
                : "text-muted-foreground hover:bg-secondary/60 hover:text-foreground"
            )}
          >
            {market}
          </Link>
        );
      })}
    </div>
  );
}
