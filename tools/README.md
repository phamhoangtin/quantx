# tools/ — script tiện ích dùng chung cho mọi agent

Không phải production code, không nằm trong pipeline. Đây là chỗ để script mà
**Claude Code / Codex CLI / Gemini CLI / Cursor / Aider** đều gọi lại được, thay vì
mỗi agent tự chế một kiểu.

Quy ước:
- POSIX-ish `bash`, tương thích `/bin/bash` 3.2 của macOS (không `mapfile`, không `${x^^}`).
- Chạy được từ bất kỳ thư mục con nào (tự `cd` về gốc repo).
- Fail = exit code khác 0, in lý do ra **stderr**, không để lại state dở.

---

## commit.sh — commit helper có guard

```bash
tools/commit.sh "feat(scoring): thêm z-score DIST"
tools/commit.sh -a "fix(units): macd_hist là cột tiền"          # -a = git add -u (chỉ file đã track)
tools/commit.sh -m "fix(x): tiêu đề" -m "" -m "dòng thân"       # nhiều -m như git commit
```

Trước khi tạo commit, chạy lần lượt (dừng ngay khi có cái fail):

| # | Guard | Fail khi |
|---|---|---|
| 1 | Conventional-commit | subject không khớp `type(scope): mô tả` |
| 2 | Blind-rename | `git grep` tên dự án cũ ra khác 2 file mốc (`AGENTS.md`, `docs/handoff_2026-08-04.md`) — xem section *Naming* trong AGENTS.md |
| 3 | Frontend | staged có `frontend/**` → `npx tsc --noEmit` hoặc `npm run lint` fail |
| 4 | pytest | `pytest -q tests/` fail hoặc treo quá timeout (mặc định 420s) |

### Cờ

| Cờ | Ý nghĩa |
|---|---|
| `-a`, `--all` | `git add -u` trước (KHÔNG add file untracked mới — cố ý) |
| `-m MSG` | lặp lại được, mỗi cái là một dòng message |
| `-n`, `--no-verify` | bỏ HẾT guard 1-4 + `git commit --no-verify` |
| `--no-pytest` | chỉ bỏ guard 4 |
| `-h`, `--help` | in help |

### Biến môi trường

| Biến | Tác dụng |
|---|---|
| `QUANTX_COMMIT_COAUTHOR` | `"Tên <email>"` → thêm trailer `Co-Authored-By:` |
| `QUANTX_SKIP_PYTEST=1` | như `--no-pytest` |
| `QUANTX_PYTEST_TIMEOUT` | giây, mặc định `420` |
| `QUANTX_PYTEST_CMD` | override lệnh test |

### Ví dụ theo từng agent

```bash
# Claude Code (bắt buộc trailer theo hướng dẫn session)
QUANTX_COMMIT_COAUTHOR="Claude Sonnet 5 <noreply@anthropic.com>" \
  tools/commit.sh -a "fix(pipeline): warmup đếm theo phiên"

# Agent khác / commit tay
tools/commit.sh -a "docs(agents): cập nhật DB snapshot"

# Chỉ sửa doc, không muốn chờ pytest 50s
tools/commit.sh --no-pytest -a "docs: sửa typo"
```

> Guard pytest chạy `.venv_quantx/bin/python -m pytest` (~50s cold). Nếu treo,
> script tự kill sau timeout và **không commit** — điều tra bằng
> `.venv_quantx/bin/python -m pytest tests/ -q -x`.

---

## run_global_pipeline.sh — chạy full pipeline Phase 3 (US/HK/SG/JP)

Với mỗi market: `backfill_history` (kèm benchmark index riêng) → `calc_indicators` →
`run_scoring` (`--date` tự lấy `max(calc_date)` của market đó) → verify nhanh (price rows,
benchmark có đủ history, `variant=growth`, breakdown recommendation). Log riêng mỗi market
`logs/global_pipeline_<M>_<ts>.log`. Idempotent — các script con tự resume.

```bash
tools/run_global_pipeline.sh                              # US HK SG JP, 10 năm
tools/run_global_pipeline.sh --markets "US" --limit 3 --years 2   # smoke
tools/run_global_pipeline.sh HK SG --date 2026-09-09      # ép ngày scoring
tools/run_global_pipeline.sh --skip-backfill JP           # chỉ indicators + scoring
tools/run_global_pipeline.sh --force US                   # fetch lại từ đầu
```

| Cờ | Ý nghĩa |
|---|---|
| `--markets "A B"` / positional | market cần chạy (mặc định `US HK SG JP`); `VN` bị chặn |
| `--years N` | số năm backfill (mặc định 10) |
| `--date YYYY-MM-DD` | ngày cho `run_scoring`; mặc định auto theo từng market |
| `--limit N` | giới hạn ticker mỗi bước (smoke) — benchmark vẫn được nạp riêng |
| `--force` | `--force` cho backfill + calc_indicators |
| `--skip-backfill` / `--skip-indicators` / `--skip-scoring` | bỏ bước tương ứng |

Exit `0` nếu mọi market qua hết các bước đã chọn; `1` nếu có bước fail hoặc verify phát hiện
vấn đề chặn (benchmark thiếu, 0 signal). Chỉ dùng khi setup global lần đầu; sync hằng ngày
về sau dùng `scripts/sync_prices_global.py`.
