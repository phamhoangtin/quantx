#!/usr/bin/env bash
#
# QuantX — dev launcher.
#
#   ./run.sh          # chạy cả backend (FastAPI :8000) + frontend (Next.js :3000)
#   ./run.sh api      # chỉ backend
#   ./run.sh web      # chỉ frontend
#   ./run.sh ui       # Streamlit dashboard (:8501)
#
# Ctrl+C tắt sạch mọi tiến trình con.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

VENV="$ROOT/.venv_quantx"
PY="$VENV/bin/python"
API_PORT="${API_PORT:-8000}"
WEB_PORT="${WEB_PORT:-3000}"
UI_PORT="${UI_PORT:-8501}"

log() { printf '\033[36m[QuantX]\033[0m %s\n' "$*"; }
die() { printf '\033[31m[lỗi]\033[0m %s\n' "$*" >&2; exit 1; }

port_busy() { lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1; }

PIDS=()
cleanup() {
    trap - INT TERM EXIT
    log "Đang tắt..."
    # Kill cả tiến trình cháu: uvicorn --reload spawn worker riêng, npm spawn next dev.
    for pid in "${PIDS[@]:-}"; do
        [[ -n "$pid" ]] || continue
        pkill -TERM -P "$pid" 2>/dev/null || true
        kill -TERM "$pid" 2>/dev/null || true
    done
    wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

# ---------- pre-flight ----------
[[ -x "$PY" ]] || die "Không thấy virtualenv tại $VENV — chạy: python3.12 -m venv .venv_quantx && .venv_quantx/bin/pip install -r requirements.txt"
[[ -f "$ROOT/.env" ]] || die "Thiếu file .env ở root — chạy: cp .env.example .env"

DB_PATH="$(grep -E '^DUCKDB_PATH=' .env | cut -d= -f2- || true)"
DB_PATH="${DB_PATH:-data/duckdb/quantx.duckdb}"
[[ -f "$ROOT/$DB_PATH" ]] || log "⚠ Chưa thấy DB tại $DB_PATH — chạy: $PY scripts/init_db.py"

start_api() {
    "$PY" -c 'import uvicorn' 2>/dev/null || die "venv thiếu uvicorn — chạy: $VENV/bin/pip install -r requirements.txt"
    if port_busy "$API_PORT"; then
        die "Port $API_PORT đang bận (backend chạy rồi?) — đổi bằng: API_PORT=8001 ./run.sh"
    fi
    log "Backend  → http://localhost:$API_PORT/api  (docs: /docs)"
    # --reload-dir: chỉ soi app/ + scripts/, KHÔNG soi .venv_quantx/ (tránh reload loop
    # khi WatchFiles bắt được thay đổi trong site-packages lúc import lần đầu).
    "$PY" -m uvicorn app.main:app --reload \
        --reload-dir "$ROOT/app" --reload-dir "$ROOT/scripts" \
        --port "$API_PORT" &
    PIDS+=($!)
}

start_web() {
    command -v npm >/dev/null || die "Không tìm thấy npm — cài Node.js trước."
    [[ -d "$ROOT/frontend/node_modules" ]] || {
        log "frontend/node_modules chưa có — đang npm install..."
        (cd "$ROOT/frontend" && npm install)
    }
    if [[ ! -f "$ROOT/frontend/.env.local" ]]; then
        log "Tạo frontend/.env.local từ .env.local.example"
        cp "$ROOT/frontend/.env.local.example" "$ROOT/frontend/.env.local"
    fi
    if port_busy "$WEB_PORT"; then
        die "Port $WEB_PORT đang bận — đổi bằng: WEB_PORT=3001 ./run.sh"
    fi
    log "Frontend → http://localhost:$WEB_PORT"
    (cd "$ROOT/frontend" && npm run dev -- --port "$WEB_PORT") &
    PIDS+=($!)
}

start_ui() {
    log "Streamlit → http://localhost:$UI_PORT"
    "$VENV/bin/streamlit" run app/ui/streamlit_app.py --server.port "$UI_PORT" &
    PIDS+=($!)
}

case "${1:-all}" in
    api) start_api ;;
    web) start_web ;;
    ui)  start_ui ;;
    all) start_api; sleep 2; start_web ;;
    *)   die "Tham số không hợp lệ: $1 (dùng: api | web | ui | để trống = cả hai)" ;;
esac

log "Đang chạy. Ctrl+C để dừng."
wait
