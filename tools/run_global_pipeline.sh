#!/usr/bin/env bash
#
# run_global_pipeline.sh — chạy full pipeline Phase 3 cho các sàn global.
#
# Với mỗi market: backfill_history → calc_indicators → run_scoring, rồi verify
# nhanh (price rows, benchmark index có mặt, RS non-degraded, breakdown scoring).
#
# KHÔNG phải production, không nằm trong cron. Idempotent: các script con tự
# resume, chạy lại an toàn. Xem tools/README.md.
#
# Usage:
#   tools/run_global_pipeline.sh                      # US HK SG JP, 10 năm
#   tools/run_global_pipeline.sh US HK                # chỉ US + HK
#   tools/run_global_pipeline.sh --markets "US" --limit 5 --years 2   # smoke
#   tools/run_global_pipeline.sh --date 2026-09-09    # ép ngày scoring
#   tools/run_global_pipeline.sh --skip-backfill JP   # chỉ tính lại indicators+scoring
#   tools/run_global_pipeline.sh --force US           # backfill+indicators fetch lại từ đầu
#
# Flags:
#   --markets "A B"   danh sách market (hoặc truyền positional). Mặc định: US HK SG JP
#   --years N         số năm backfill (mặc định 10)
#   --end YYYY-MM-DD   cap dữ liệu backfill tại mốc này (mặc định: hôm nay)
#   --date YYYY-MM-DD  ngày cho run_scoring. Mặc định: tự lấy max(calc_date) của
#                      indicator_daily cho từng market SAU bước indicators
#   --limit N         giới hạn số ticker mỗi bước (smoke test)
#   --force           truyền --force cho backfill + calc_indicators
#   --skip-backfill   bỏ bước backfill
#   --skip-indicators bỏ bước calc_indicators
#   --skip-scoring    bỏ bước run_scoring
#   -h, --help        in help này
#
# Exit code: 0 nếu mọi market qua hết các bước đã chọn; 1 nếu bất kỳ bước nào
# fail hoặc verify phát hiện vấn đề chặn (benchmark thiếu, 0 signal).

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PY="$ROOT/.venv_quantx/bin/python"
TS="$(date +%Y%m%d-%H%M%S)"
LOG_DIR="$ROOT/logs"

die() { printf '\033[31m[lỗi]\033[0m %s\n' "$*" >&2; exit 1; }
log() { printf '\033[36m[global-pipeline]\033[0m %s\n' "$*"; }
warn() { printf '\033[33m[cảnh báo]\033[0m %s\n' "$*" >&2; }

usage() {
    awk 'NR>=3 && /^#/ {sub(/^# ?/,""); print; next} NR>=3 {exit}' "$0"
    exit "${1:-0}"
}

[ -x "$PY" ] || die "không thấy venv python tại $PY — tạo .venv_quantx trước"

# ── Parse args ───────────────────────────────────────────────────────────────
MARKETS=""
YEARS=10
SCORING_DATE=""
END_DATE=""
LIMIT=""
FORCE=0
DO_BACKFILL=1
DO_INDICATORS=1
DO_SCORING=1

while [ $# -gt 0 ]; do
    case "$1" in
        --markets)   MARKETS="$MARKETS $2"; shift 2 ;;
        --years)     YEARS="$2"; shift 2 ;;
        --date)      SCORING_DATE="$2"; shift 2 ;;
        --end)       END_DATE="$2"; shift 2 ;;
        --limit)     LIMIT="$2"; shift 2 ;;
        --force)     FORCE=1; shift ;;
        --skip-backfill)   DO_BACKFILL=0; shift ;;
        --skip-indicators) DO_INDICATORS=0; shift ;;
        --skip-scoring)    DO_SCORING=0; shift ;;
        -h|--help)   usage 0 ;;
        -*)          die "cờ lạ: $1 (xem --help)" ;;
        *)           MARKETS="$MARKETS $1"; shift ;;
    esac
done

MARKETS="$(echo "$MARKETS" | xargs)"
[ -n "$MARKETS" ] || MARKETS="US HK SG JP"

for M in $MARKETS; do
    case "$M" in
        US|HK|SG|JP) : ;;
        VN) die "VN không thuộc pipeline global — dùng scripts/sync_prices_vn.py" ;;
        *)  die "market không hợp lệ: $M (chỉ US HK SG JP)" ;;
    esac
done

case "$YEARS" in ''|*[!0-9]*) die "--years phải là số nguyên: $YEARS" ;; esac
if [ -n "$LIMIT" ]; then
    case "$LIMIT" in ''|*[!0-9]*) die "--limit phải là số nguyên: $LIMIT" ;; esac
fi
if [ -n "$SCORING_DATE" ]; then
    echo "$SCORING_DATE" | grep -Eq '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' \
        || die "--date phải dạng YYYY-MM-DD: $SCORING_DATE"
fi
if [ -n "$END_DATE" ]; then
    echo "$END_DATE" | grep -Eq '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' \
        || die "--end phải dạng YYYY-MM-DD: $END_DATE"
fi

mkdir -p "$LOG_DIR"

log "markets   : $MARKETS"
log "years     : $YEARS   limit: ${LIMIT:-(all)}   force: $FORCE"
log "steps     : backfill=$DO_BACKFILL indicators=$DO_INDICATORS scoring=$DO_SCORING"
log "date      : ${SCORING_DATE:-(auto: max calc_date mỗi market)}"
log "log dir   : $LOG_DIR/global_pipeline_<M>_$TS.log"
echo

# ── Helpers ─────────────────────────────────────────────────────────────────

# run_step <logfile> <cmd...> — tee ra log, trả exit code của cmd (không phải tee)
run_step() {
    _log="$1"; shift
    log ">>> $*"
    "$@" 2>&1 | tee -a "$_log"
    return "${PIPESTATUS[0]}"
}

# verify_market <M> <phase>  (phase = data|scoring) — in tóm tắt, return 1 nếu có vấn đề chặn
verify_market() {
    "$PY" - "$1" "$2" <<'PYEOF'
import sys
import duckdb
from app.core.config import settings
from app.core.constants import MARKET_BENCHMARKS

market, phase = sys.argv[1], sys.argv[2]
con = duckdb.connect(settings.duckdb_path, read_only=True)
problems = []

def q1(sql, params=()):
    r = con.execute(sql, list(params)).fetchone()
    return r[0] if r else None

n_price = q1("""SELECT count(*) FROM price_daily p JOIN symbol s USING(ticker)
               WHERE s.market = ?""", [market]) or 0
n_tick = q1("""SELECT count(DISTINCT p.ticker) FROM price_daily p JOIN symbol s USING(ticker)
               WHERE s.market = ?""", [market]) or 0
bench = MARKET_BENCHMARKS.get(market, "")
n_bench = q1("SELECT count(*) FROM price_daily WHERE ticker = ?", [bench]) or 0
n_ind = q1("""SELECT count(*) FROM indicator_daily d JOIN symbol s USING(ticker)
              WHERE s.market = ?""", [market]) or 0
print(f"  price_daily   : {n_price:,} rows / {n_tick} tickers")
print(f"  benchmark {bench:<7}: {n_bench:,} rows", end="")
if n_bench < 200:
    print("   ⛔ THIẾU / quá ngắn → RS sẽ degraded")
    problems.append("benchmark")
else:
    print("   ✓")
print(f"  indicator_daily: {n_ind:,} rows")
if phase == "data" and n_ind == 0 and market:
    problems.append("no-indicators")

if phase == "scoring":
    rows = con.execute("""
        SELECT d.recommendation, count(*)
        FROM signal_daily d JOIN symbol s USING(ticker)
        WHERE s.market = ?
        GROUP BY 1 ORDER BY 1
    """, [market]).fetchall()
    total = sum(c for _, c in rows)
    print(f"  signal_daily  : {total:,} rows  " + " ".join(f"{r}={c}" for r, c in rows))
    if total == 0:
        problems.append("no-signals")
    variant = q1("""
        SELECT json_extract_string(d.score_components, '$.position.variant')
        FROM signal_daily d JOIN symbol s USING(ticker)
        WHERE s.market = ? AND d.score_components IS NOT NULL
        LIMIT 1
    """, [market])
    print(f"  position.variant: {variant}", end="")
    if variant not in ("growth", None):
        print(f"   ⚠️ kỳ vọng 'growth'")
    else:
        print("   ✓" if variant == "growth" else "")

sys.exit(1 if problems else 0)
PYEOF
}

# auto_scoring_date <M> — echo max(calc_date) của indicator_daily cho market
auto_scoring_date() {
    "$PY" - "$1" <<'PYEOF'
import sys, duckdb
from app.core.config import settings
market = sys.argv[1]
con = duckdb.connect(settings.duckdb_path, read_only=True)
r = con.execute("""
    SELECT max(d.calc_date) FROM indicator_daily d JOIN symbol s USING(ticker)
    WHERE s.market = ?
""", [market]).fetchone()
print(r[0].isoformat() if r and r[0] else "")
PYEOF
}

# ── Chạy ────────────────────────────────────────────────────────────────────
FAILED=""
DONE=""

for M in $MARKETS; do
    echo "============================================================"
    log "MARKET $M"
    echo "============================================================"
    MLOG="$LOG_DIR/global_pipeline_${M}_${TS}.log"
    : > "$MLOG"
    market_ok=1

    case "$M" in
        US) BENCH="SPY.US" ;;
        HK) BENCH="^HSI" ;;
        SG) BENCH="^STI" ;;
        JP) BENCH="^N225" ;;
    esac

    BF_ARGS="--market $M --years $YEARS"
    CI_ARGS="--market $M"
    [ -n "$LIMIT" ] && BF_ARGS="$BF_ARGS --limit $LIMIT" && CI_ARGS="$CI_ARGS --limit $LIMIT"
    [ "$FORCE" -eq 1 ] && BF_ARGS="$BF_ARGS --force" && CI_ARGS="$CI_ARGS --force"
    [ -n "$END_DATE" ] && BF_ARGS="$BF_ARGS --end $END_DATE"

    if [ "$DO_BACKFILL" -eq 1 ]; then
        # Benchmark index luôn phải có trong price_daily (kể cả khi --limit) —
        # nếu không RS chạy degraded. Backfill riêng 1 ticker trước batch.
        BF_BENCH="--market $M --ticker $BENCH --years $YEARS"
        [ "$FORCE" -eq 1 ] && BF_BENCH="$BF_BENCH --force"
        [ -n "$END_DATE" ] && BF_BENCH="$BF_BENCH --end $END_DATE"
        if ! run_step "$MLOG" "$PY" scripts/backfill_history.py $BF_BENCH; then
            warn "$M: backfill benchmark $BENCH FAIL — xem $MLOG"
            FAILED="$FAILED $M/backfill-bench"; market_ok=0
        fi
        if [ "$market_ok" -eq 1 ] && ! run_step "$MLOG" "$PY" scripts/backfill_history.py $BF_ARGS; then
            warn "$M: backfill FAIL — xem $MLOG"; FAILED="$FAILED $M/backfill"; market_ok=0
        fi
    fi

    if [ "$market_ok" -eq 1 ] && [ "$DO_INDICATORS" -eq 1 ]; then
        if ! run_step "$MLOG" "$PY" scripts/calc_indicators.py $CI_ARGS; then
            warn "$M: calc_indicators FAIL — xem $MLOG"; FAILED="$FAILED $M/indicators"; market_ok=0
        fi
    fi

    if [ "$market_ok" -eq 1 ] && [ "$DO_SCORING" -eq 1 ]; then
        SDATE="$SCORING_DATE"
        if [ -z "$SDATE" ]; then
            SDATE="$(auto_scoring_date "$M" || true)"
            [ -n "$SDATE" ] && log "$M: auto scoring date = $SDATE" \
                || { warn "$M: không tìm được calc_date → bỏ scoring"; market_ok=0; }
        fi
        if [ "$market_ok" -eq 1 ]; then
            if ! run_step "$MLOG" "$PY" scripts/run_scoring.py --market "$M" --date "$SDATE" ${LIMIT:+--limit $LIMIT}; then
                warn "$M: run_scoring FAIL — xem $MLOG"; FAILED="$FAILED $M/scoring"; market_ok=0
            fi
        fi
    fi

    echo
    log "--- verify $M ---"
    VPHASE="data"; [ "$DO_SCORING" -eq 1 ] && [ "$market_ok" -eq 1 ] && VPHASE="scoring"
    if ! verify_market "$M" "$VPHASE"; then
        warn "$M: verify phát hiện vấn đề chặn (xem trên)"; FAILED="$FAILED $M/verify"; market_ok=0
    fi
    echo

    [ "$market_ok" -eq 1 ] && DONE="$DONE $M"
done

echo "============================================================"
log "XONG"
log "OK   :${DONE:- (không có)}"
if [ -n "$FAILED" ]; then
    warn "FAIL :$FAILED"
    die "pipeline có bước fail — kiểm tra log ở $LOG_DIR/global_pipeline_*_$TS.log"
fi
log "tất cả market qua hết các bước đã chọn."
