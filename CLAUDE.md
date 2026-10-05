# linux-diagnostics

Python 3.10+ CLI, stdlib only, managed with uv (`uv_build` backend, `src/` layout). Entry point:
`uv run linux-diagnostics`. Verify changes with `uv run pytest`, `uv run mypy`, `uv run ruff check .`.

- Sources live in `src/linux_diagnostics/sources/<category>.py` as `Category` tables built from the helpers in
  `_helpers.py` (`cmd`, `files`, `journal`, `journal_grep`, `user_journal`, `unit_status`, `Dynamic`).
- Execution and output format: `runner.py`. Bundle index/manifest: `report.py`. Triage heuristics: `triage.py`.
- To diagnose this machine or read a bundle, use the `linux-diagnostics` skill and the `linux-diagnostician`
  / `bundle-investigator` agents in `.claude/`.
- Collection never changes system state; keep it that way. Privileged sources must degrade gracefully.
