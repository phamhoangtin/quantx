import {
  FILTER_FAILURE_LABELS,
  metricKind,
  parseAttribution,
  type ScoreBlock,
  type ScoreComponent,
} from "@/lib/stock/attribution";
import {
  formatLargeMoney,
  formatLargeValue,
  formatMoney,
  formatPercent,
  formatScore,
  moneyUnitLabel,
  VN_PRICE_UNIT,
} from "@/lib/format";

const EM_DASH = "—";

/**
 * Hiển thị một số liệu trong `score_components` đúng đơn vị của nó.
 * Xem khối chú thích đầu `lib/stock/attribution.ts` — số trong đây KHÔNG đi
 * qua `units.py`.
 *
 * VN: cột tiền vẫn ở **nghìn-VND** (giá in thẳng, tiền gộp ×1000 rồi rút gọn).
 * Sàn khác: PRICE_SCALE = 1 nên số đã là tiền bản địa → format thẳng theo sàn.
 */
function formatMetric(name: string, value: number, market: string | null | undefined): string {
  const isVN = (market ?? "VN").toUpperCase() === "VN";
  switch (metricKind(name)) {
    case "price":
      return isVN
        ? new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 }).format(value)
        : formatMoney(value, market);
    case "big-money":
      return isVN
        ? formatLargeValue(value * VN_PRICE_UNIT)
        : formatLargeMoney(value, market);
    case "fraction":
      return formatPercent(value, { decimals: 1 });
    default:
      return new Intl.NumberFormat(isVN ? "vi-VN" : "en-US", {
        maximumFractionDigits: 2,
      }).format(value);
  }
}

function ComponentRow({ c, market }: { c: ScoreComponent; market: string | null | undefined }) {
  const earned = c.passed ? c.weight : 0;
  return (
    <li className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5 border-b border-border/60 py-1.5 last:border-0">
      <span
        aria-hidden
        className={`w-3 shrink-0 text-center text-xs ${
          c.passed ? "text-positive" : "text-muted-foreground"
        }`}
      >
        {c.passed ? "✓" : "✗"}
      </span>
      <span className="min-w-[11rem] flex-1 text-sm">
        {c.label}
        <span className="sr-only">{c.passed ? " — đạt" : " — không đạt"}</span>
      </span>
      <span className="mono-num text-xs text-muted-foreground">{c.rule}</span>
      <span className="mono-num text-xs">
        {c.metrics.length === 0
          ? EM_DASH
          : c.metrics
              .map((m) => `${m.name} = ${formatMetric(m.name, m.value, market)}`)
              .join(" · ")}
      </span>
      <span
        className={`mono-num ml-auto w-14 shrink-0 text-right text-sm ${
          c.passed ? "font-medium" : "text-muted-foreground"
        }`}
      >
        {formatScore(earned)}/{formatScore(c.weight)}
      </span>
    </li>
  );
}

function Block({
  title,
  block,
  weight,
  market,
}: {
  title: string;
  block: ScoreBlock;
  weight: number | null;
  market: string | null | undefined;
}) {
  return (
    <div>
      <div className="mb-1 flex items-baseline justify-between gap-2">
        <h3 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
          {title}
          {block.variant ? (
            <span className="ml-1.5 normal-case opacity-70">
              (biến thể {block.variant})
            </span>
          ) : null}
        </h3>
        <span className="mono-num text-xs text-muted-foreground">
          {formatScore(block.total)}/100
          {weight !== null ? ` × ${formatPercent(weight, { decimals: 0 })}` : ""}
        </span>
      </div>
      <ul className="rounded-lg border border-border px-3 py-1">
        {block.components.map((c) => (
          <ComponentRow key={c.key} c={c} market={market} />
        ))}
      </ul>
    </div>
  );
}

/**
 * Bảng "tại sao mã này được chấm điểm như vậy" — đọc `score_components` mà
 * backend đã ghi sẵn.
 *
 * KHÔNG tự tính lại pass/fail hay điểm số (front_end.md §0.1): mọi `✓`/`✗` và
 * con số điểm đều lấy nguyên từ payload. Cột "luật" chỉ là text mô tả để người
 * đọc tự đối chiếu với số liệu bên cạnh — nếu luật ở backend đổi mà chỗ này
 * quên sửa thì đó là lệch tài liệu, không phải lệch kết quả.
 */
export function ScoreAttribution({
  scoreComponents,
  compositeScore,
  market,
}: {
  scoreComponents: Record<string, unknown>;
  compositeScore: number | string | null;
  market?: string | null;
}) {
  const { swing, position, weights, filters } =
    parseAttribution(scoreComponents);

  if (!swing && !position && !filters) {
    return (
      <p className="px-1 py-2 text-xs text-muted-foreground">
        Chưa có dữ liệu chấm điểm cho mã này.
      </p>
    );
  }

  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
          Phân tích điểm
        </h2>
        <span className="mono-num text-xs text-muted-foreground">
          composite = {formatScore(compositeScore)}
        </span>
      </div>

      {swing ? (
        <Block
          title="Swing"
          block={swing}
          weight={weights?.swing ?? null}
          market={market}
        />
      ) : null}
      {position ? (
        <Block
          title="Position"
          block={position}
          weight={weights?.position ?? null}
          market={market}
        />
      ) : null}

      {filters ? (
        <div>
          <div className="mb-1 flex items-baseline justify-between gap-2">
            <h3 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
              Hard filters
            </h3>
            <span
              className={`mono-num text-xs ${
                filters.passed ? "text-positive" : "text-negative"
              }`}
            >
              {filters.passed ? "✓ qua" : "✗ bị loại"}
            </span>
          </div>
          <div className="rounded-lg border border-border px-3 py-2">
            {filters.failures.length > 0 ? (
              <ul className="mb-1.5 space-y-0.5">
                {filters.failures.map((f) => (
                  <li key={f} className="text-sm text-negative">
                    ✗ {FILTER_FAILURE_LABELS[f] ?? f}
                  </li>
                ))}
              </ul>
            ) : null}
            {filters.details.length > 0 ? (
              <p className="mono-num text-xs text-muted-foreground">
                {filters.details
                  .map((d) => `${d.name} = ${formatMetric(d.name, d.value, market)}`)
                  .join(" · ")}
              </p>
            ) : null}
          </div>
        </div>
      ) : null}

      <p className="text-xs text-muted-foreground">
        Giá trong bảng theo đơn vị {moneyUnitLabel(market)}. Điểm và kết luận
        đạt/không đạt lấy nguyên từ backend, màn này không tính lại.
      </p>
    </section>
  );
}
