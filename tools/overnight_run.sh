#!/usr/bin/env bash
#
# overnight_run.sh — batch chạy qua đêm 2026-09-10:
#   0. backup DB
#   1. backfill giá intl (US/HK/SG/JP), cap tại END
#   2. sync giá VN cho các mã đang tụt (max_date ∈ [VN_MIN, END))
#   3. tính indicator VN
#   4. tính indicator intl (market nào backfill OK)
#   5. run_scoring VN + intl (date = max calc_date ≤ END của từng market)
#   6. verify tổng kết
#
# Tuần tự (DuckDB single-writer). set -uo pipefail (KHÔNG -e) — 1 phase fail
# thì ghi lại rồi chạy tiếp. Toàn bộ output → logs/overnight_<ts>.log.
#
# Chỉ dùng 1 lần cho setup này. Sync hằng ngày về sau: scripts/sync_prices_*.py

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PY="$ROOT/.venv_quantx/bin/python"

END="${OVERNIGHT_END:-2026-09-08}"       # cap dữ liệu
VN_MIN="${OVERNIGHT_VN_MIN:-2026-08-03}" # chỉ sync mã VN có max_date >= mốc này
INTL_MARKETS="US HK SG JP"

TS="$(date +%Y%m%d-%H%M%S)"
LOG_DIR="$ROOT/logs"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/overnight_${TS}.log"
TARGETS="$LOG_DIR/overnight_${TS}_vn_targets.txt"
DB="$("$PY" -c 'from app.core.config import settings; print(settings.duckdb_path)')"

# mọi thứ từ đây ra cả màn hình lẫn file
exec > >(tee -a "$LOG") 2>&1

say()  { printf '\n\033[36m[overnight %s]\033[0m %s\n' "$(date +%H:%M:%S)" "$*"; }
banner() { printf '\n============================================================\n%s\n============================================================\n' "$*"; }

RESULTS=""
record() { RESULTS="$RESULTS\n  $1"; }

say "START — END=$END  VN_MIN=$VN_MIN  DB=$DB"
say "log: $LOG"
[ -x "$PY" ] || { echo "FATAL: no venv python $PY"; exit 1; }

# ── Phase 0: backup ────────────────────────────────────────────────────────
banner "PHASE 0 — backup DB"
BAK="${DB%.duckdb}.backup-${TS}-pre-overnight.duckdb"
if cp "$DB" "$BAK"; then
    say "backup → $BAK ($(du -h "$BAK" | cut -f1))"
    record "0 backup        : OK  ($BAK)"
else
    say "backup FAIL — DỪNG (không chạy tiếp khi chưa có backup)"
    record "0 backup        : FAIL → aborted"
    printf '%b\n' "$RESULTS"
    exit 1
fi

# ── Phase 1: intl backfill giá ────────────────────────────────────────────
banner "PHASE 1 — backfill giá intl (--end $END)"
INTL_BF_OK=""
for M in $INTL_MARKETS; do
    say ">>> backfill $M"
    if "$PY" scripts/backfill_history.py --market "$M" --years 10 --end "$END"; then
        INTL_BF_OK="$INTL_BF_OK $M"
        record "1 backfill $M    : OK"
    else
        record "1 backfill $M    : FAIL (xem log)"
    fi
done
say "intl backfill OK:${INTL_BF_OK:- (none)}"

# ── Phase 1.5: cap DB tại END ───────────────────────────────────────────
banner "PHASE 1.5 — xoá rows > $END (cap cứng)"
"$PY" - "$END" <<'PYEOF'
import sys, duckdb
from app.core.config import settings
end = sys.argv[1]
con = duckdb.connect(settings.duckdb_path)   # read-write
for tbl, col in [("price_daily", "trade_date"),
                 ("indicator_daily", "calc_date"),
                 ("signal_daily", "signal_date")]:
    n = con.execute(f"SELECT count(*) FROM {tbl} WHERE {col} > DATE {end!r}").fetchone()[0]
    if n:
        con.execute(f"DELETE FROM {tbl} WHERE {col} > DATE {end!r}")
    print(f"  {tbl:<16} xoá {n} rows > {end}")
con.close()
PYEOF
record "1.5 cap DB > $END : OK"

# ── Phase 2: VN sync targeted ────────────────────────────────────────────
banner "PHASE 2 — sync giá VN (mã tụt: max_date ∈ [$VN_MIN, $END))"
"$PY" - "$VN_MIN" "$END" "$TARGETS" <<'PYEOF'
import sys, duckdb
from app.core.config import settings
vn_min, end, out = sys.argv[1], sys.argv[2], sys.argv[3]
con = duckdb.connect(settings.duckdb_path, read_only=True)
rows = con.execute("""
    SELECT s.ticker
    FROM symbol s
    JOIN (SELECT ticker, max(trade_date) md FROM price_daily GROUP BY 1) p USING(ticker)
    WHERE s.market = 'VN' AND s.active
      AND p.md >= DATE %(a)s AND p.md < DATE %(b)s
    ORDER BY s.ticker
""" % {"a": repr(vn_min), "b": repr(end)}).fetchall()
with open(out, "w", encoding="utf-8") as fh:
    for (t,) in rows:
        fh.write(t + "\n")
print(f"[targets] {len(rows)} mã VN cần sync → {out}")
PYEOF
N_TARGETS=$(wc -l < "$TARGETS" | tr -d ' ')
say "VN targets: $N_TARGETS mã"
if [ "$N_TARGETS" -gt 0 ]; then
    if "$PY" scripts/sync_prices_vn.py --market VN --end "$END" --tickers-file "$TARGETS"; then
        record "2 vn sync ($N_TARGETS)  : OK"
    else
        record "2 vn sync ($N_TARGETS)  : FAIL (một số mã lỗi — xem log)"
    fi
else
    say "không có mã VN nào trong khoảng → bỏ qua sync"
    record "2 vn sync        : SKIP (0 mã trong [$VN_MIN, $END))"
fi

# ── Phase 3: VN indicators ──────────────────────────────────────────────
banner "PHASE 3 — calc_indicators VN"
if "$PY" scripts/calc_indicators.py --market VN; then
    record "3 vn indicators  : OK"
else
    record "3 vn indicators  : FAIL (xem log)"
fi

# ── Phase 4: intl indicators ────────────────────────────────────────────
banner "PHASE 4 — calc_indicators intl${INTL_BF_OK:+ (}${INTL_BF_OK}${INTL_BF_OK:+ )}"
for M in $INTL_BF_OK; do
    say ">>> indicators $M"
    if "$PY" scripts/calc_indicators.py --market "$M"; then
        record "4 indicators $M  : OK"
    else
        record "4 indicators $M  : FAIL (xem log)"
    fi
done
[ -n "$INTL_BF_OK" ] || record "4 indicators intl: SKIP (không market nào backfill OK)"

# ── Phase 5: scoring ────────────────────────────────────────────────────
banner "PHASE 5 — run_scoring (VN + intl), date ≤ $END"
score_market() {
    _m="$1"
    _d="$("$PY" - "$_m" "$END" <<'PYEOF'
import sys, duckdb
from app.core.config import settings
m, end = sys.argv[1], sys.argv[2]
con = duckdb.connect(settings.duckdb_path, read_only=True)
r = con.execute("""
    SELECT max(d.calc_date) FROM indicator_daily d JOIN symbol s USING(ticker)
    WHERE s.market = ? AND d.calc_date <= DATE %s
""" % repr(end), [m]).fetchone()
print(r[0].isoformat() if r and r[0] else "")
PYEOF
)"
    if [ -z "$_d" ]; then
        say "$_m: không có indicator ≤ $END → bỏ scoring"
        record "5 scoring $_m    : SKIP (no indicators ≤ $END)"
        return
    fi
    say ">>> scoring $_m --date $_d"
    if "$PY" scripts/run_scoring.py --market "$_m" --date "$_d"; then
        record "5 scoring $_m    : OK ($_d)"
    else
        record "5 scoring $_m    : FAIL ($_d — xem log)"
    fi
}
score_market VN
for M in $INTL_BF_OK; do score_market "$M"; done

# ── Phase 6: verify ────────────────────────────────────────────────────
banner "PHASE 6 — verify"
"$PY" - "$END" <<'PYEOF'
import sys, duckdb
from app.core.config import settings
from app.core.constants import MARKET_BENCHMARKS
end = sys.argv[1]
con = duckdb.connect(settings.duckdb_path, read_only=True)

def rows(sql, p=()):
    return con.execute(sql, list(p)).fetchall()

print(f"{'market':<6} {'px_tick':>8} {'px_max':>12} {'ind_max':>12} {'bench_rows':>10} {'sig@end':>8}  recs")
for m in ["VN", "US", "HK", "SG", "JP"]:
    px_tick = rows("SELECT count(DISTINCT p.ticker) FROM price_daily p JOIN symbol s USING(ticker) WHERE s.market=?", [m])[0][0]
    px_max  = rows("SELECT max(p.trade_date) FROM price_daily p JOIN symbol s USING(ticker) WHERE s.market=?", [m])[0][0]
    ind_max = rows("SELECT max(d.calc_date) FROM indicator_daily d JOIN symbol s USING(ticker) WHERE s.market=?", [m])[0][0]
    bench   = MARKET_BENCHMARKS.get(m, "")
    b_rows  = rows("SELECT count(*) FROM price_daily WHERE ticker=?", [bench])[0][0]
    rec = rows("""SELECT d.recommendation, count(*) FROM signal_daily d JOIN symbol s USING(ticker)
                  WHERE s.market=? AND d.signal_date <= DATE %s GROUP BY 1 ORDER BY 1""" % repr(end), [m])
    sig = sum(c for _, c in rec)
    rec_s = " ".join(f"{r}={c}" for r, c in rec) or "-"
    print(f"{m:<6} {px_tick:>8} {str(px_max):>12} {str(ind_max):>12} {b_rows:>10} {sig:>8}  {rec_s}")

# một mẫu score_components để xác nhận variant
for m in ["US", "HK", "SG", "JP"]:
    v = rows("""SELECT json_extract_string(d.score_components, '$.position.variant')
                FROM signal_daily d JOIN symbol s USING(ticker)
                WHERE s.market=? AND d.score_components IS NOT NULL LIMIT 1""", [m])
    print(f"  {m} position.variant = {v[0][0] if v else None}")
PYEOF

banner "TỔNG KẾT"
printf '%b\n' "$RESULTS"
say "DONE — full log: $LOG   (backup: $BAK)"
