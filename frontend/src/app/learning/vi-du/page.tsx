import Link from "next/link";

import { PageHeader } from "@/components/shared/page-header";
import { LearningTabs } from "@/components/quantx/learning-tabs";
import { ExampleCard } from "@/components/quantx/example-card";
import { EXAMPLES, EXAMPLES_AS_OF, MARKET_CONTEXT } from "@/lib/learning/examples";
import { formatDateVN } from "@/lib/format";

/**
 * `/learning/vi-du` — worked examples on real tickers, numbers frozen at
 * `EXAMPLES_AS_OF` (static copy in `lib/learning/examples.ts`, no API call).
 */
export default function LearningExamplesPage() {
  return (
    <>
      <PageHeader
        title="Học chỉ số"
        subtitle="Đọc hiểu các chỉ số trên màn chi tiết mã, không cần biết trước gì"
      />
      <LearningTabs active="/learning/vi-du" />

      <div className="mx-auto max-w-4xl space-y-6 p-6">
        <section className="space-y-3 text-sm">
          <p>
            6 cổ phiếu thật, mỗi mã minh hoạ một tình huống hay gặp. Với mỗi mã, ta trả lời lần
            lượt 5 câu hỏi của phần{" "}
            <Link href="/learning" className="text-quantx-accent hover:underline">
              Lý thuyết
            </Link>
            , rồi xem hệ thống chấm điểm ra sao.
          </p>
          <div className="flex flex-wrap gap-2">
            {EXAMPLES.map((example) => (
              <Link
                key={example.ticker}
                href={`#${example.ticker}`}
                className="rounded-md border border-border px-2.5 py-1 text-xs transition-colors hover:bg-secondary/60"
              >
                <span className="mono-num font-medium">{example.ticker}</span>
                <span className="text-muted-foreground"> · {example.archetype}</span>
              </Link>
            ))}
          </div>
          <div className="rounded-lg border border-border p-3">
            <p>
              <span className="font-medium">Bối cảnh thị trường</span>{" "}
              <span className="text-muted-foreground">
                (chốt phiên {formatDateVN(EXAMPLES_AS_OF)})
              </span>
            </p>
            <p className="mono-num mt-1 text-muted-foreground">
              {MARKET_CONTEXT.index} {MARKET_CONTEXT.close} · 1 tháng {MARKET_CONTEXT.change1m} · 6
              tháng {MARKET_CONTEXT.change6m} · cách đỉnh 1 năm {MARKET_CONTEXT.fromHigh}
            </p>
            <p className="mt-2">
              Thị trường chung đang điều chỉnh, nên không mã nào trong 6 ví dụ ra BUY. Đây là kết
              quả đúng: khi cả thị trường đi xuống, rất ít mã đủ điều kiện, và đứng ngoài cũng là
              một quyết định.
            </p>
          </div>
          <p className="text-xs text-muted-foreground">
            Giá tính theo nghìn đồng, giống màn chi tiết mã. Số liệu được chốt cố định tại phiên
            trên để làm ví dụ, không tự cập nhật, và có thể lệch so với màn chi tiết mã nếu dữ
            liệu app chưa được đồng bộ. Đây là ví dụ để học cách đọc chỉ số, không phải khuyến nghị
            đầu tư.
          </p>
        </section>

        {EXAMPLES.map((example, i) => (
          <ExampleCard key={example.ticker} example={example} open={i === 0} />
        ))}
      </div>
    </>
  );
}
