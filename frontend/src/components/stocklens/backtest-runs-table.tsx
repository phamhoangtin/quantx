import type { BacktestRun } from "@/lib/api/types";
import { formatDateVN, formatInt, formatPercent } from "@/lib/format";
import { signClass } from "@/lib/sign-class";

/**
 * A/B validation runs — one row per (arm × horizon × phí), the shape
 * `run_validation.py` writes.
 *
 * UNIT NOTE: `total_return` / `excess_vs_benchmark` / `win_rate` arrive as
 * PERCENT already (−2.6966 means −2.70%), while `formatPercent` takes a
 * fraction. Hence the `/ 100` at each call site. Getting this wrong would
 * print −0,03% for a −2,70% run — plausible enough to go unnoticed.
 */
const COLUMNS = [
  "Arm",
  "Horizon",
  "Phí (bps)",
  "Cohort",
  "Return TB",
  "Excess vs BM",
  "Win rate",
  "Sharpe",
  "Max DD",
  "Cửa sổ",
] as const;

/** `AB:cohort_vs_bench` → `cohort_vs_bench` — the `AB:` prefix is on every row. */
function armLabel(run: BacktestRun): string {
  const name = run.strategy_name ?? "—";
  const short = name.startsWith("AB:") ? name.slice(3) : name;
  const arm = run.params.arm;
  return typeof arm === "string" ? `(${arm}) ${short}` : short;
}

function numParam(run: BacktestRun, key: string): number | null {
  const value = run.params[key];
  return typeof value === "number" ? value : null;
}

export function BacktestRunsTable({ runs }: { runs: BacktestRun[] }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-border">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border bg-muted/40 text-left text-xs text-muted-foreground">
            {COLUMNS.map((col) => (
              <th key={col} className="px-3 py-2 font-medium whitespace-nowrap">
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {runs.map((run) => (
            <tr key={run.id} className="border-b border-border last:border-b-0">
              <td className="px-3 py-2.5 whitespace-nowrap">{armLabel(run)}</td>
              <td className="mono-num px-3 py-2.5 whitespace-nowrap">
                {formatInt(numParam(run, "horizon_days"))} phiên
              </td>
              <td className="mono-num px-3 py-2.5 whitespace-nowrap">
                {formatInt(numParam(run, "commission_bps"))}
              </td>
              <td className="mono-num px-3 py-2.5 whitespace-nowrap">
                {formatInt(numParam(run, "cohort_size"))} mã
              </td>
              <td
                className={`mono-num px-3 py-2.5 whitespace-nowrap ${signClass(
                  run.total_return
                )}`}
              >
                {formatPercent(
                  run.total_return === null ? null : run.total_return / 100
                )}
              </td>
              <td
                className={`mono-num px-3 py-2.5 whitespace-nowrap ${signClass(
                  run.excess_vs_benchmark
                )}`}
              >
                {formatPercent(
                  run.excess_vs_benchmark === null
                    ? null
                    : run.excess_vs_benchmark / 100
                )}
              </td>
              <td className="mono-num px-3 py-2.5 whitespace-nowrap">
                {formatPercent(run.win_rate === null ? null : run.win_rate / 100)}
              </td>
              <td className="mono-num px-3 py-2.5 whitespace-nowrap">
                {run.sharpe_ratio === null ? "—" : run.sharpe_ratio.toFixed(2)}
              </td>
              <td
                className={`mono-num px-3 py-2.5 whitespace-nowrap ${signClass(
                  run.max_drawdown
                )}`}
              >
                {formatPercent(
                  run.max_drawdown === null ? null : run.max_drawdown / 100
                )}
              </td>
              <td className="mono-num px-3 py-2.5 text-xs whitespace-nowrap text-muted-foreground">
                {formatDateVN(run.start_date)} → {formatDateVN(run.end_date)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
