"""Execute sources concurrently and write their output into the bundle."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from linux_diagnostics.model import (
    Category,
    Command,
    Context,
    Dynamic,
    FileSource,
    Result,
    Status,
)

Transform = Callable[[str], str]

_DENIED = re.compile(
    r"(?i)permission denied|operation not permitted|must be (?:run as )?root|"
    r"are you root|not permitted|requires? (?:root|superuser)|access denied|"
    r"no permission|superuser privileges",
)
_SBIN = ("/usr/local/sbin", "/usr/sbin", "/sbin", "/usr/local/bin", "/usr/bin", "/bin")


def command_env() -> dict[str, str]:
    """Environment that keeps tools non-interactive, uncoloured and in English."""
    env = dict(os.environ)
    path = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    for extra in _SBIN:
        if extra not in path:
            path.append(extra)
    env.update(
        {
            "PATH": os.pathsep.join(path),
            "LC_ALL": "C.UTF-8",
            "LANG": "C.UTF-8",
            "LANGUAGE": "C",
            "PAGER": "cat",
            "SYSTEMD_PAGER": "cat",
            "SYSTEMD_COLORS": "0",
            "SYSTEMD_URLIFY": "0",
            "NO_COLOR": "1",
            "TERM": "dumb",
            "COLUMNS": "500",
        }
    )
    return env


def truncate(text: str, max_bytes: int) -> tuple[str, bool]:
    """Keep the head and tail of oversized output, with a visible marker."""
    data = text.encode("utf-8", "replace")
    if len(data) <= max_bytes:
        return text, False
    head = int(max_bytes * 0.7)
    tail = max_bytes - head
    dropped = len(data) - max_bytes
    marker = f"\n\n# [... linux-diagnostics truncated {dropped} bytes here ...]\n\n"
    first = data[:head].decode("utf-8", "ignore")
    last = data[-tail:].decode("utf-8", "ignore")
    return first + marker + last, True


def _header(result: Result, when: datetime) -> str:
    return (
        f"# linux-diagnostics | {result.category}/{result.name} | {result.kind}: "
        f"{result.origin} | status: {result.status.value}"
        + (f" | exit: {result.returncode}" if result.returncode is not None else "")
        + f" | collected: {when.isoformat(timespec='seconds')}\n"
        f"# {result.description}\n# ---\n"
    )


def _write(result: Result, body: str, stderr: str, ctx: Context, transform: Transform) -> None:
    """Persist a result's output and fill in path/size/truncated."""
    body, truncated = truncate(body, ctx.max_bytes)
    rel = Path(result.category) / f"{result.name}.txt"
    target = ctx.output_dir / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    content = _header(result, datetime.now(timezone.utc).astimezone()) + body
    if stderr.strip():
        content += f"\n\n# --- stderr ---\n{stderr.rstrip()}\n"
    content = transform(content)
    target.write_text(content, encoding="utf-8")
    result.path = rel.as_posix()
    result.size = len(content.encode("utf-8"))
    result.truncated = truncated


def run_command(cmd: Command, category: str, ctx: Context, transform: Transform) -> Result:
    result = Result(
        category=category,
        name=cmd.name,
        description=cmd.description,
        kind="command",
        origin="",
        status=Status.SKIPPED,
        optional=cmd.optional,
    )
    argv = cmd.resolve(ctx)
    if not argv:
        result.note = "skipped: not applicable on this system"
        return result
    result.origin = " ".join(argv)
    exe = shutil.which(argv[0], path=command_env()["PATH"])
    if exe is None:
        result.status = Status.MISSING
        result.note = f"binary not found: {argv[0]}"
        return result
    if cmd.privileged and not ctx.is_root:
        if ctx.sudo:
            argv = [*ctx.sudo, *argv]
        else:
            result.note = "ran without root; output may be incomplete"
    started = time.monotonic()
    try:
        proc = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE if cmd.stdin is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=command_env(),
        )
    except OSError as exc:
        result.status = Status.ERROR
        result.note = f"failed to start: {exc}"
        return result
    timed_out = False
    try:
        out, err = proc.communicate(
            input=cmd.stdin.encode() if cmd.stdin is not None else None,
            timeout=cmd.timeout or ctx.timeout,
        )
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.kill()
        out, err = proc.communicate()
    result.duration = round(time.monotonic() - started, 3)
    result.returncode = proc.returncode
    stdout = out.decode("utf-8", "replace")
    stderr = err.decode("utf-8", "replace")
    result.stderr = stderr.strip()[:2000]
    if timed_out:
        result.status = Status.TIMEOUT
        result.note = f"killed after {cmd.timeout or ctx.timeout:.0f}s; partial output kept"
    elif proc.returncode != 0 and _DENIED.search(stdout):
        result.status = Status.DENIED
        result.note = "needs root: re-run as root or with --sudo"
    elif proc.returncode != 0 and _DENIED.search(stderr):
        if stdout.strip():
            result.status = Status.OK
            result.note = "partial: some entries need root (see stderr section)"
        else:
            result.status = Status.DENIED
            result.note = "needs root: re-run as root or with --sudo"
    elif proc.returncode != 0 and cmd.ok_codes is not None and proc.returncode not in cmd.ok_codes:
        result.status = Status.ERROR
        result.note = f"exit code {proc.returncode}"
    elif not stdout.strip() or stdout.strip() == "-- No entries --":
        result.status = Status.EMPTY
        result.note = "command produced no output"
    else:
        result.status = Status.OK
    if stdout or stderr:
        _write(result, stdout, stderr, ctx, transform)
    return result


def _read_file(path: Path, ctx: Context) -> tuple[str | None, str]:
    """Read a file, falling back to ``sudo cat`` when permission is denied."""
    try:
        return path.read_text(encoding="utf-8", errors="replace"), ""
    except PermissionError:
        if not ctx.sudo:
            return None, "permission denied"
        proc = subprocess.run(
            [*ctx.sudo, "cat", str(path)],
            capture_output=True,
            timeout=ctx.timeout,
            env=command_env(),
            check=False,
        )
        if proc.returncode != 0:
            return None, proc.stderr.decode("utf-8", "replace").strip() or "permission denied"
        return proc.stdout.decode("utf-8", "replace"), ""
    except OSError as exc:
        return None, str(exc)


def run_file(src: FileSource, category: str, ctx: Context, transform: Transform) -> Result:
    result = Result(
        category=category,
        name=src.name,
        description=src.description,
        kind="file",
        origin=", ".join(src.patterns),
        status=Status.MISSING,
        optional=src.optional,
    )
    started = time.monotonic()
    matches: list[Path] = []
    for pattern in src.patterns:
        expanded = Path(pattern.replace("~", str(ctx.user_home), 1) if pattern.startswith("~") else pattern)
        anchor = Path(expanded.anchor or ".")
        relative = expanded.relative_to(anchor).as_posix()
        matches.extend(p for p in sorted(anchor.glob(relative)) if p.is_file())
    if not matches:
        result.note = "no matching file"
        return result
    chunks: list[str] = []
    errors: list[str] = []
    for path in matches:
        text, error = _read_file(path, ctx)
        if text is None:
            errors.append(f"{path}: {error}")
            continue
        if src.tail_lines is not None:
            lines = text.splitlines(keepends=True)
            if len(lines) > src.tail_lines:
                skipped = len(lines) - src.tail_lines
                text = f"# [... first {skipped} lines omitted ...]\n" + "".join(lines[-src.tail_lines :])
        chunks.append(f"# === {path} ===\n{text.rstrip()}\n")
    result.duration = round(time.monotonic() - started, 3)
    result.origin = ", ".join(str(p) for p in matches)
    if not chunks:
        result.status = Status.DENIED if all("denied" in e for e in errors) else Status.ERROR
        result.note = "; ".join(errors)
        return result
    body = "\n".join(chunks)
    result.status = Status.OK if body.strip() else Status.EMPTY
    if errors:
        result.note = "partially read: " + "; ".join(errors)
    _write(result, body, "\n".join(errors), ctx, transform)
    return result


def expand(category: Category, ctx: Context) -> list[tuple[str, Command | FileSource]]:
    """Flatten dynamic sources into concrete commands/files."""
    flat: list[tuple[str, Command | FileSource]] = []
    for source in category.sources:
        if isinstance(source, Dynamic):
            try:
                flat.extend((category.name, s) for s in source.expand(ctx))
            except Exception as exc:  # a broken expander must not abort the run
                flat.append(
                    (
                        category.name,
                        Command(source.name, f"{source.description} (expansion failed: {exc})", ["false"]),
                    )
                )
        else:
            flat.append((category.name, source))
    return flat


def collect(
    categories: Iterable[Category],
    ctx: Context,
    *,
    workers: int = 8,
    transform: Transform | None = None,
    on_result: Callable[[Result], None] | None = None,
) -> list[Result]:
    """Collect every source of the given categories, concurrently."""
    transform = transform or (lambda s: s)
    jobs: list[tuple[str, Command | FileSource]] = []
    for category in categories:
        jobs.extend(expand(category, ctx))
    results: list[Result] = []
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = {}
        for cat, source in jobs:
            if isinstance(source, Command):
                fut = pool.submit(run_command, source, cat, ctx, transform)
            else:
                fut = pool.submit(run_file, source, cat, ctx, transform)
            futures[fut] = (cat, source)
        for fut in as_completed(futures):
            cat, source = futures[fut]
            try:
                result = fut.result()
            except Exception as exc:  # never lose the whole bundle to one source
                result = Result(cat, source.name, source.description, "internal", "", Status.ERROR)
                result.note = f"collector crashed: {exc!r}"
            results.append(result)
            if on_result:
                on_result(result)
    results.sort(key=lambda r: (r.category, r.name))
    return results
