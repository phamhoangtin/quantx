import Link from "next/link";

import { PageHeader } from "@/components/shared/page-header";
import { LessonCard, RoleBadge } from "@/components/quantx/lesson-card";
import { LearningTabs } from "@/components/quantx/learning-tabs";
import {
  CHAPTERS,
  HARD_FILTERS,
  POSITION_RULES_GLOBAL,
  POSITION_RULES_VN,
  SWING_RULES,
  type ScoreRule,
} from "@/lib/learning/lessons";

function RuleList({ rules, points }: { rules: ScoreRule[]; points?: string }) {
  return (
    <ul className="divide-y divide-border rounded-md border border-border text-sm">
      {rules.map((rule) => (
        <li key={rule.label} className="flex items-baseline gap-3 px-3 py-2">
          <div className="min-w-0 flex-1">
            <Link
              href={`#${rule.lessonId}`}
              className="font-medium hover:text-quantx-accent hover:underline"
            >
              {rule.label}
            </Link>
            <p className="text-muted-foreground">{rule.plain}</p>
          </div>
          {points ? <span className="mono-num shrink-0 text-muted-foreground">{points}</span> : null}
        </li>
      ))}
    </ul>
  );
}

/**
 * `/learning` — static beginner course on the indicators of the stock detail
 * screen. No API call: content lives in `lib/learning/lessons.ts`.
 */
export default function LearningPage() {
  return (
    <>
      <PageHeader
        title="Học chỉ số"
        subtitle="Đọc hiểu các chỉ số trên màn chi tiết mã, không cần biết trước gì"
      />
      <LearningTabs active="/learning" />

      <div className="mx-auto max-w-4xl space-y-10 p-6">
        <section className="space-y-4">
          <h2 className="text-base font-medium">Bắt đầu ở đây</h2>
          <p className="text-sm text-muted-foreground">
            Màn chi tiết mã có gần 60 con số, nhưng bạn không cần nhớ hết. Mọi chỉ số đều chỉ
            để trả lời một trong các câu hỏi dưới đây. Đọc theo thứ tự — câu đầu quan trọng nhất.
          </p>
          <ol className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            {CHAPTERS.map((chapter, i) => (
              <li key={chapter.id}>
                <Link
                  href={`#${chapter.id}`}
                  className="flex h-full gap-3 rounded-lg border border-border p-3 text-sm transition-colors hover:bg-secondary/60"
                >
                  <span className="mono-num text-muted-foreground">{i + 1}</span>
                  <span>
                    <span className="font-medium">{chapter.title}</span>
                    <span className="block text-muted-foreground">{chapter.question}</span>
                  </span>
                </Link>
              </li>
            ))}
          </ol>
          <div className="space-y-2 rounded-lg border border-border p-3 text-sm">
            <p className="font-medium">Mỗi chỉ số có một nhãn cho biết QuantX dùng nó vào việc gì:</p>
            <ul className="space-y-1.5">
              <li className="flex flex-wrap items-center gap-2">
                <RoleBadge role="filter" />
                <span className="text-muted-foreground">vi phạm là bị loại, không cần xét tiếp</span>
              </li>
              <li className="flex flex-wrap items-center gap-2">
                <RoleBadge role="score" />
                <span className="text-muted-foreground">đạt điều kiện thì được cộng 25 điểm</span>
              </li>
              <li className="flex flex-wrap items-center gap-2">
                <RoleBadge role="reference" />
                <span className="text-muted-foreground">
                  không ảnh hưởng kết quả, có thể bỏ qua khi mới học
                </span>
              </li>
            </ul>
            <p className="pt-1 text-muted-foreground">
              Muốn hiểu vì sao một mã ra BUY / WATCH / AVOID? Xem{" "}
              <Link href="#cham-diem" className="text-quantx-accent hover:underline">
                QuantX chấm điểm thế nào
              </Link>{" "}
              ở cuối trang. Muốn xem cách áp dụng lên cổ phiếu thật? Mở tab{" "}
              <Link href="/learning/vi-du" className="text-quantx-accent hover:underline">
                Ví dụ thực tế
              </Link>
              .
            </p>
          </div>
        </section>

        {CHAPTERS.map((chapter, i) => (
          <section key={chapter.id} id={chapter.id} className="scroll-mt-6 space-y-4">
            <div>
              <p className="mono-num text-xs text-muted-foreground">Phần {i + 1}</p>
              <h2 className="text-base font-medium">
                {chapter.title} — {chapter.question}
              </h2>
              <p className="mt-1 text-sm text-muted-foreground">{chapter.intro}</p>
            </div>
            <div className="space-y-3">
              {chapter.lessons.map((lesson) => (
                <LessonCard key={lesson.id} lesson={lesson} />
              ))}
            </div>
          </section>
        ))}

        <section id="cham-diem" className="scroll-mt-6 space-y-5">
          <div>
            <h2 className="text-base font-medium">QuantX chấm điểm thế nào</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Ba bước, luôn theo cùng một quy tắc cố định — không có AI nào đoán ở đây, nên cùng
              dữ liệu thì luôn ra cùng kết quả.
            </p>
          </div>

          <div className="space-y-2">
            <h3 className="text-sm font-medium">Bước 1 — Lọc bỏ mã nguy hiểm</h3>
            <p className="text-sm text-muted-foreground">
              Dính bất kỳ điều nào dưới đây là AVOID ngay, điểm kỹ thuật đẹp đến đâu cũng vậy.
            </p>
            <RuleList rules={HARD_FILTERS} />
          </div>

          <div className="space-y-2">
            <h3 className="text-sm font-medium">Bước 2a — Điểm swing (lướt sóng 1–4 tuần)</h3>
            <p className="text-sm text-muted-foreground">
              4 điều kiện, mỗi điều kiện đạt được 25 điểm → tối đa 100.
            </p>
            <RuleList rules={SWING_RULES} points="+25" />
          </div>

          <div className="space-y-2">
            <h3 className="text-sm font-medium">Bước 2b — Điểm position (nắm giữ 1–3 tháng)</h3>
            <p className="text-sm text-muted-foreground">
              Cũng 4 × 25 điểm, nhưng điều kiện khác nhau giữa thị trường VN và quốc tế.
            </p>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              <div className="space-y-1.5">
                <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
                  Việt Nam — ưu tiên cổ tức
                </p>
                <RuleList rules={POSITION_RULES_VN} points="+25" />
              </div>
              <div className="space-y-1.5">
                <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
                  US / HK / SG / JP — ưu tiên tăng trưởng
                </p>
                <RuleList rules={POSITION_RULES_GLOBAL} points="+25" />
              </div>
            </div>
          </div>

          <div className="space-y-2">
            <h3 className="text-sm font-medium">Bước 3 — Gộp điểm và ra khuyến nghị</h3>
            <p className="mono-num rounded-md bg-secondary/60 px-3 py-2 text-sm">
              Tổng điểm = 40% × swing + 60% × position
            </p>
            <ul className="divide-y divide-border rounded-md border border-border text-sm">
              <li className="flex gap-3 px-3 py-2">
                <span className="mono-num w-16 shrink-0 font-medium text-positive">≥ 70</span>
                <span>
                  <span className="font-medium">BUY</span>{" "}
                  <span className="text-muted-foreground">— đa số điều kiện đều đạt</span>
                </span>
              </li>
              <li className="flex gap-3 px-3 py-2">
                <span className="mono-num w-16 shrink-0 font-medium text-warning">50 – 69</span>
                <span>
                  <span className="font-medium">WATCH</span>{" "}
                  <span className="text-muted-foreground">— đáng theo dõi, chưa đủ để mua</span>
                </span>
              </li>
              <li className="flex gap-3 px-3 py-2">
                <span className="mono-num w-16 shrink-0 font-medium text-muted-foreground">
                  &lt; 50
                </span>
                <span>
                  <span className="font-medium">AVOID</span>{" "}
                  <span className="text-muted-foreground">— chưa có lý do để mua</span>
                </span>
              </li>
            </ul>
            <p className="text-sm text-muted-foreground">
              Position nặng hơn swing (60/40) vì xu hướng dài hạn quan trọng hơn thời điểm vào
              lệnh. Ví dụ: swing 50 + position 75 → 0,4 × 50 + 0,6 × 75 = 65 → WATCH.
            </p>
          </div>
        </section>
      </div>
    </>
  );
}
