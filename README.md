# StockLens (QuantX)

Personal stock-analysis app for a solo investor. Generates daily buy signals across the Vietnamese
market (HOSE/HNX/UPCOM) and selected global markets (US/HK/SG/JP) using deterministic
rule-based technical scoring, with LLM-generated Vietnamese explanations on top.

Pipeline: `vnstock` / `moomoo` / `yfinance` → DuckDB → `pandas-ta` indicators → swing + position
scoring → composite score → Telegram morning report + Streamlit dashboard.

## Quick start

```bash
cp .env.example .env       # fill in ANTHROPIC_API_KEY, VNSTOCK_API_KEY, TELEGRAM_*
.venv_quantx/bin/pip install -r requirements.txt
python scripts/init_db.py
python scripts/backfill_history.py --market VN --years 10
```

## Documentation

| File | Purpose |
|---|---|
| [AGENTS.md](AGENTS.md) | Source of truth for AI agents (Claude / Codex / Gemini / Cursor). Tech stack, schema, scoring logic, conventions, decisions, gotchas. |
| [TASKS.md](TASKS.md) | Current phase, completed checklist, next tasks, DB snapshot. |
| [docs/architecture.md](docs/architecture.md) | System design — 6-layer overview, data flow diagrams, agent contracts, strategic roadmap. |
| [CLAUDE.md](CLAUDE.md) | Claude Code entry point — imports `AGENTS.md` + `TASKS.md`. |
