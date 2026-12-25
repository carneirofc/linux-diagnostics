# linux-diagnostics

- Collection never changes system state. Privileged sources must degrade gracefully.
- Runtime is stdlib only.
- No code comments. Use names, structure and known patterns; the comment check enforces it.
- To diagnose this machine or read a bundle, use the `linux-diagnostics` skill or the agents in `.claude/agents/`.

Before you finish:

```sh
uv run pytest && uv run mypy && uv run ruff check . && uv run python scripts/check_comments.py
```
