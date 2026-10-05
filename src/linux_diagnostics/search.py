"""Grep-like search over a bundle, printing bundle-relative locations."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Hit:
    path: str
    line: int
    text: str
    context_before: tuple[str, ...]
    context_after: tuple[str, ...]


def search(
    bundle: Path,
    pattern: str,
    *,
    ignore_case: bool = True,
    context: int = 0,
    category: str | None = None,
    max_hits: int = 500,
) -> Iterator[Hit]:
    regex = re.compile(pattern, re.IGNORECASE if ignore_case else 0)
    root = bundle / category if category else bundle
    count = 0
    for path in sorted(root.rglob("*.txt")):
        if not path.is_file():
            continue
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        rel = path.relative_to(bundle).as_posix()
        for i, line in enumerate(lines):
            if regex.search(line):
                yield Hit(
                    rel,
                    i + 1,
                    line,
                    tuple(lines[max(0, i - context) : i]),
                    tuple(lines[i + 1 : i + 1 + context]),
                )
                count += 1
                if count >= max_hits:
                    return


def format_hit(hit: Hit) -> str:
    out: list[str] = []
    base = hit.line - len(hit.context_before)
    for offset, text in enumerate(hit.context_before):
        out.append(f"{hit.path}-{base + offset}- {text}")
    out.append(f"{hit.path}:{hit.line}: {hit.text}")
    for offset, text in enumerate(hit.context_after, 1):
        out.append(f"{hit.path}-{hit.line + offset}- {text}")
    if hit.context_before or hit.context_after:
        out.append("--")
    return "\n".join(out)
