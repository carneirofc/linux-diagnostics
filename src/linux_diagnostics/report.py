"""Bundle metadata: manifest.json and the README index aimed at LLM readers."""

from __future__ import annotations

import json
import platform
import socket
from collections.abc import Sequence
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from linux_diagnostics import __version__
from linux_diagnostics.model import Category, Context, Result, Status


def _human(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


def write_manifest(
    ctx: Context, categories: Sequence[Category], results: Sequence[Result], args: dict[str, object]
) -> Path:
    manifest = {
        "tool": "linux-diagnostics",
        "version": __version__,
        "collected_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "hostname": "<host>" if ctx.redact else socket.gethostname(),
        "kernel": platform.release(),
        "privileged": ctx.privileged,
        "is_root": ctx.is_root,
        "window": "since " + ctx.since if ctx.since else "current boot",
        "options": args,
        "categories": [{"name": c.name, "description": c.description} for c in categories],
        "results": [
            {k: (v.value if isinstance(v, Status) else v) for k, v in asdict(r).items() if k != "stderr"}
            for r in results
        ],
    }
    path = ctx.output_dir / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def write_index(ctx: Context, categories: Sequence[Category], results: Sequence[Result]) -> Path:
    """README.md: how the bundle is laid out and what each file contains."""
    host = "<host>" if ctx.redact else socket.gethostname()
    now = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    by_cat: dict[str, list[Result]] = {}
    for r in results:
        by_cat.setdefault(r.category, []).append(r)
    gaps = [
        r
        for r in results
        if r.status in (Status.DENIED, Status.TIMEOUT) or (r.status == Status.MISSING and not r.optional)
    ]
    collected = sum(1 for r in results if r.path)
    total = sum(r.size for r in results)

    lines: list[str] = [
        f"# Linux diagnostics bundle for `{host}`",
        "",
        f"Collected {now} with linux-diagnostics {__version__} on kernel {platform.release()}.",
        f"Window: {'since ' + ctx.since if ctx.since else 'current boot'}. "
        f"Privileged: {'yes' if ctx.privileged else 'no (some sources incomplete)'}. "
        f"Redacted: {'yes' if ctx.redact else 'no'}.",
        "",
        f"{collected} files, {_human(total)} total.",
        "",
        "## How to use this bundle",
        "",
        "1. Read `summary.md` first: it lists failed units, kernel taint, stuck processes and pattern hits "
        "with file references.",
        "2. Each category is a directory; each file is one command output or copied file. "
        "The first lines of every file are a `# linux-diagnostics | category/name | command: ... | status: ...` "
        "header "
        "followed by `# ---`; everything after is raw output. Command stderr, when present, is appended "
        "after `# --- stderr ---`.",
        "3. `manifest.json` holds the same index as machine-readable JSON (status, exit code, duration, size, notes).",
        "4. Journal files use ISO timestamps (`short-iso`); dmesg uses `-T` human timestamps. "
        "Correlate events across files by time.",
        "5. Search across the bundle with `linux-diagnostics search <dir> '<regex>'` or plain `grep -rn`.",
        "",
        "Status values: `ok`, `empty` (ran fine, nothing to report), `error` (non-zero exit, output kept), "
        "`denied` (needs root), `missing` (tool not installed), `timeout` (killed, partial output kept), "
        "`skipped` (not applicable).",
        "",
    ]

    if gaps:
        lines += ["## Known gaps", ""]
        for r in gaps:
            lines.append(f"- `{r.category}/{r.name}` ({r.status.value}): {r.note or r.origin}")
        lines.append("")

    lines += ["## Categories", ""]
    for cat in categories:
        lines.append(f"- **{cat.name}/** - {cat.description}")
    lines.append("")

    lines += ["## Files", ""]
    for cat in categories:
        rows = by_cat.get(cat.name, [])
        if not rows:
            continue
        lines += [
            f"### {cat.name}/",
            "",
            f"{cat.description}",
            "",
            "| File | Status | Size | Description | Source |",
            "|---|---|---:|---|---|",
        ]
        for r in rows:
            file_cell = f"`{r.path}`" if r.path else f"({r.name})"
            status = r.status.value + (" (truncated)" if r.truncated else "")
            origin = r.origin.replace("|", "\\|")
            if len(origin) > 110:
                origin = origin[:107] + "..."
            desc = r.description.replace("|", "\\|")
            lines.append(f"| {file_cell} | {status} | {_human(r.size) if r.path else ''} | {desc} | `{origin}` |")
        lines.append("")

    path = ctx.output_dir / "README.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
