#!/usr/bin/env bash
# =============================================================================
# QuantX — commit helper dùng chung cho MỌI agent
# (Claude Code, Codex CLI, Gemini CLI, Cursor, Aider, …)
#
# Mục đích: chạy các guard bắt buộc TRƯỚC khi commit rồi tạo commit theo chuẩn
# conventional-commits. Guard fail = KHÔNG commit (exit != 0), không để lại state dở.
#
# Dùng:
#   tools/commit.sh "feat(scoring): thêm z-score DIST"
#   tools/commit.sh -a "fix(units): macd_hist là cột tiền"      # -a = git add -u (chỉ file đã track)
#   tools/commit.sh -m "fix(x): tiêu đề" -m "" -m "dòng thân 1"  # nhiều -m như git commit
#   QUANTX_COMMIT_COAUTHOR="Claude Sonnet 5 <noreply@anthropic.com>" tools/commit.sh "chore: ..."
#
# Guard (theo thứ tự, dừng ngay khi fail):
#   1. Message đúng chuẩn conventional-commits.
#   2. Guard đổi tên mù: tham chiếu tên dự án cũ (sự cố rename 2026-08-04) chỉ được
#      còn ở ĐÚNG 2 file đã track: AGENTS.md, docs/handoff_2026-08-04.md.
#      Xem section "Naming" trong AGENTS.md.
#   3. Nếu staged có file frontend/ : `npx tsc --noEmit` + `npm run lint` trong frontend/.
#   4. `pytest -q` toàn bộ tests/  (có timeout, không treo vô hạn).
#
# Cờ:
#   -a, --all         git add -u trước khi commit (KHÔNG add file mới untracked — cố ý)
#   -m MSG            (lặp lại) từng dòng message, ghép lại y như git commit -m
#   -n, --no-verify   bỏ HẾT guard (chỉ dùng khi thật sự cần, sẽ in cảnh báo)
#       --no-pytest   bỏ riêng guard pytest (guard 1-3 vẫn chạy)
#   -h, --help
#
# Biến môi trường:
#   QUANTX_COMMIT_COAUTHOR   "Tên <email>"  -> thêm trailer Co-Authored-By
#   QUANTX_SKIP_PYTEST=1     tương đương --no-pytest
#   QUANTX_PYTEST_TIMEOUT    giây, mặc định 420
#   QUANTX_PYTEST_CMD        override lệnh test (mặc định: <venv>/python -m pytest tests/ -q -p no:cacheprovider)
# =============================================================================
set -euo pipefail

# ---- màu (tắt nếu không phải tty) -------------------------------------------
if [ -t 1 ]; then
  C_RED=$'\033[31m'; C_GRN=$'\033[32m'; C_YEL=$'\033[33m'; C_DIM=$'\033[2m'; C_RST=$'\033[0m'
else
  C_RED=''; C_GRN=''; C_YEL=''; C_DIM=''; C_RST=''
fi
say()  { printf '%s\n' "$*" >&2; }
ok()   { printf '%s✓%s %s\n' "$C_GRN" "$C_RST" "$*" >&2; }
warn() { printf '%s!%s %s\n' "$C_YEL" "$C_RST" "$*" >&2; }
die()  { printf '%s✗ %s%s\n' "$C_RED" "$*" "$C_RST" >&2; exit 1; }
step() { printf '\n%s— %s%s\n' "$C_DIM" "$*" "$C_RST" >&2; }

# ---- luôn chạy từ gốc repo -------------------------------------------------
ROOT=$(git rev-parse --show-toplevel 2>/dev/null) || die "Không ở trong git repo."
cd "$ROOT"

# ---- parse args ----------------------------------------------------------
declare -a MSG_PARTS=()
DO_ADD=0
NO_VERIFY=0
RUN_PYTEST=1
[ "${QUANTX_SKIP_PYTEST:-0}" = "1" ] && RUN_PYTEST=0

usage() { sed -n '2,/^# =\{10,\}$/p' "$0" | sed 's/^# \{0,1\}//'; exit "${1:-0}"; }

while [ $# -gt 0 ]; do
  case "$1" in
    -a|--all)        DO_ADD=1; shift ;;
    -m)              shift; [ $# -gt 0 ] || die "-m cần tham số"; MSG_PARTS+=("$1"); shift ;;
    -n|--no-verify)  NO_VERIFY=1; shift ;;
    --no-pytest)     RUN_PYTEST=0; shift ;;
    -h|--help)       usage 0 ;;
    --)              shift; while [ $# -gt 0 ]; do MSG_PARTS+=("$1"); shift; done ;;
    -*)              die "Cờ lạ: $1  (xem --help)" ;;
    *)               MSG_PARTS+=("$1"); shift ;;
  esac
done

[ "${#MSG_PARTS[@]}" -gt 0 ] || die "Thiếu commit message. Ví dụ: tools/commit.sh \"fix(x): ...\""

# ---- ghép message -------------------------------------------------------
MSG=$(printf '%s\n' "${MSG_PARTS[@]}")
MSG="${MSG%$'\n'}"                          # bỏ newline cuối
SUBJECT=$(printf '%s\n' "$MSG" | head -n1)

# ---- stage (tuỳ chọn) --------------------------------------------------
if [ "$DO_ADD" = "1" ]; then
  step "git add -u (chỉ file đã track)"
  git add -u
fi

# ---- phải có gì đó trong staging --------------------------------------
if git diff --cached --quiet; then
  die "Không có thay đổi nào được staged. Chạy 'git add <file>' hoặc dùng cờ -a."
fi

STAGED=()
while IFS= read -r _line; do STAGED+=("$_line"); done < <(git diff --cached --name-only)

if [ "$NO_VERIFY" = "1" ]; then
  warn "--no-verify: BỎ QUA toàn bộ guard 1-4 cho lần commit này."
else

# =============================================================================
# GUARD 1 — conventional commit
# =============================================================================
step "Guard 1/4 — định dạng commit message"
CC_RE='^(feat|fix|chore|docs|refactor|test|perf|build|ci|style|revert)(\([a-z0-9._/-]+\))?!?: .+'
if ! printf '%s' "$SUBJECT" | grep -Eq "$CC_RE"; then
  die "Subject không đúng chuẩn conventional-commits:
    \"$SUBJECT\"
  Định dạng: <type>(<scope>)?: <mô tả>
  type ∈ feat|fix|chore|docs|refactor|test|perf|build|ci|style|revert
  Ví dụ: feat(scoring): thêm z-score DIST"
fi
if [ "${#SUBJECT}" -gt 72 ]; then
  warn "Subject dài ${#SUBJECT} ký tự (khuyến nghị ≤ 72)."
fi
ok "message hợp lệ"

# =============================================================================
# GUARD 2 — chống đổi tên mù (sự cố rename 2026-08-04, xem section Naming)
# Dùng `git grep` (chỉ file đã track, tự bỏ qua .gitignore) để không dính
# .env.bak / .venv / data / logs. Needle nối chuỗi lúc chạy nên KHÔNG khớp
# chính file này.
# =============================================================================
step "Guard 2/4 — kiểm tra tên dự án (blind rename guard)"
NEEDLE=$(printf '%s' 'stock''lens')
SL_HITS=()
while IFS= read -r _line; do
  [ -n "$_line" ] && SL_HITS+=("$_line")
done < <(git grep -Iil -- "$NEEDLE" 2>/dev/null | sort)
if [ "${#SL_HITS[@]}" -gt 0 ]; then GOT=$(printf '%s\n' "${SL_HITS[@]}"); else GOT=""; fi
EXPECTED=$'AGENTS.md\ndocs/handoff_2026-08-04.md'
if [ "$GOT" != "$EXPECTED" ]; then
  die "Tham chiếu tên cũ KHÔNG khớp trạng thái đúng.
  Mong đợi đúng 2 file đã track:
$(printf '    %s\n' AGENTS.md docs/handoff_2026-08-04.md)
  Thực tế:
$(printf '    %s\n' "${SL_HITS[@]:-<không có file nào>}")
  → File thứ 3 = có chỗ chưa đổi tên. 0 file = ai đó vừa replace mù lại lần nữa.
  Xem section 'Naming' trong AGENTS.md trước khi tiếp tục."
fi
ok "tên dự án đúng trạng thái (2 file mốc)"

# =============================================================================
# GUARD 3 — frontend tsc + eslint (chỉ khi staged có frontend/)
# =============================================================================
step "Guard 3/4 — frontend (tsc + eslint)"
if printf '%s\n' "${STAGED[@]}" | grep -q '^frontend/'; then
  command -v npx >/dev/null 2>&1 || die "staged có frontend/ nhưng không tìm thấy 'npx'."
  [ -d frontend/node_modules ] || die "frontend/node_modules chưa cài. Chạy: (cd frontend && npm ci)"
  ( cd frontend && npx --no-install tsc --noEmit ) || die "tsc --noEmit FAIL — sửa lỗi type trước khi commit."
  ok "tsc --noEmit sạch"
  ( cd frontend && npm run --silent lint ) || die "eslint FAIL — sửa lint trước khi commit."
  ok "eslint sạch"
else
  say "  (bỏ qua — không có file frontend/ nào được staged)"
fi

# =============================================================================
# GUARD 4 — pytest
# =============================================================================
step "Guard 4/4 — pytest"
if [ "$RUN_PYTEST" = "1" ]; then
  PYBIN="$ROOT/.venv_quantx/bin/python"
  [ -x "$PYBIN" ] || PYBIN=$(command -v python3 || command -v python) || die "Không tìm thấy python."
  PYTEST_CMD=${QUANTX_PYTEST_CMD:-"$PYBIN -m pytest tests/ -q -p no:cacheprovider"}
  TIMEOUT=${QUANTX_PYTEST_TIMEOUT:-420}

  # timeout thủ công (macOS không có coreutils `timeout`)
  set +e
  eval "$PYTEST_CMD" &
  PT_PID=$!
  ( sleep "$TIMEOUT"; kill -0 "$PT_PID" 2>/dev/null && kill -9 "$PT_PID" 2>/dev/null ) &
  WATCH_PID=$!
  wait "$PT_PID"; PT_RC=$?
  kill "$WATCH_PID" 2>/dev/null; wait "$WATCH_PID" 2>/dev/null
  set -e

  if [ "$PT_RC" -eq 137 ] || [ "$PT_RC" -eq 143 ]; then
    die "pytest bị kill sau ${TIMEOUT}s (nghi treo). Điều tra bằng:
      $PYBIN -m pytest tests/ -q -p no:cacheprovider -x
    hoặc bỏ qua tạm: --no-pytest / QUANTX_SKIP_PYTEST=1"
  fi
  [ "$PT_RC" -eq 0 ] || die "pytest FAIL (rc=$PT_RC) — không commit."
  ok "pytest xanh"
else
  warn "pytest bị BỎ QUA (--no-pytest / QUANTX_SKIP_PYTEST=1)."
fi

fi   # end guard block (NO_VERIFY)

# =============================================================================
# COMMIT
# =============================================================================
step "Tạo commit"
BRANCH=$(git rev-parse --abbrev-ref HEAD)
[ "$BRANCH" = "main" ] && warn "Đang commit thẳng lên 'main'."

FINAL_MSG="$MSG"
if [ -n "${QUANTX_COMMIT_COAUTHOR:-}" ]; then
  FINAL_MSG="$FINAL_MSG"$'\n\n'"Co-Authored-By: ${QUANTX_COMMIT_COAUTHOR}"
fi

if [ "$NO_VERIFY" = "1" ]; then
  warn "--no-verify: guard đã bị tắt cho lần commit này."
  printf '%s\n' "$FINAL_MSG" | git commit --no-verify -F -
else
  printf '%s\n' "$FINAL_MSG" | git commit -F -
fi

echo >&2
ok "committed $(git rev-parse --short HEAD) trên $BRANCH"
git --no-pager show --stat --oneline HEAD >&2
