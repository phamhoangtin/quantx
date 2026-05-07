# Claude Code — Entry point

This file is auto-loaded by Claude Code. The actual project context lives in agent-neutral files
that are also read by Codex CLI / Gemini CLI / Cursor / Aider:

@AGENTS.md
@TASKS.md

> Above are `@`-imports — Claude Code will recursively include those files into context.
> If you change project context, edit `AGENTS.md` (steering) or `TASKS.md` (work tracking),
> not this file.

---

## Claude Code specific notes

- `/ultrareview` (user-triggered) launches a multi-agent cloud review of the current branch.
- For full architecture diagrams + data flow, see [docs/architecture.md](docs/architecture.md).
