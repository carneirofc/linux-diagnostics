"""Small constructors shared by the source modules."""

from __future__ import annotations

import shutil
from collections.abc import Sequence
from pathlib import Path

from linux_diagnostics.model import Command, Context, FileSource


def cmd(
    name: str,
    description: str,
    argv: Sequence[str],
    *,
    privileged: bool = False,
    optional: bool = False,
    timeout: float | None = None,
    stdin: str | None = None,
    ok_codes: tuple[int, ...] | None = (0,),
) -> Command:
    """Static command. Ad-hoc ``sh -c`` scripts accept any exit code by default."""
    if ok_codes == (0,) and list(argv[:2]) == ["sh", "-c"]:
        ok_codes = None
    return Command(name, description, tuple(argv), privileged, optional, timeout, stdin, ok_codes)


def unit_status(name: str, description: str, *units: str, optional: bool = False) -> Command:
    """``systemctl status`` for units; exit 3 (inactive) and 4 (unknown unit) are informative, not errors."""
    return Command(
        name,
        description,
        ("systemctl", "--no-pager", "-l", "status", *units),
        optional=optional,
        ok_codes=(0, 3, 4),
    )


def user_unit_status(name: str, description: str, *units: str) -> Command:
    return Command(
        name,
        description,
        ("systemctl", "--user", "--no-pager", "-l", "status", *units),
        optional=True,
        ok_codes=(0, 3, 4),
    )


def files(
    name: str,
    description: str,
    patterns: Sequence[str],
    *,
    privileged: bool = False,
    optional: bool = False,
    tail_lines: int | None = None,
) -> FileSource:
    return FileSource(name, description, tuple(patterns), privileged, optional, tail_lines)


def journal(
    name: str,
    description: str,
    *args: str,
    lines: int | None = None,
    privileged: bool = True,
    whole_boot: bool = False,
) -> Command:
    """journalctl restricted to the run's time window (``--since`` or current boot)."""

    def argv(ctx: Context) -> list[str]:
        window = ["-b", "0"] if whole_boot else ctx.journal_range()
        return [
            "journalctl",
            "--no-pager",
            "-o",
            "short-iso",
            *window,
            "-n",
            str(lines or ctx.journal_lines),
            *args,
        ]

    return Command(name, description, argv, privileged=privileged, ok_codes=(0, 1))


def journal_grep(name: str, description: str, pattern: str, *extra: str, kernel: bool = False) -> Command:
    """Case-insensitive journal grep for a PCRE pattern."""
    args = ["--case-sensitive=false", "-g", pattern, *extra]
    if kernel:
        args.insert(0, "-k")
    return journal(name, description, *args)


def user_journal(name: str, description: str, *args: str) -> Command:
    """Journal of the invoking (non-root) user, even when running under sudo."""

    def argv(ctx: Context) -> list[str]:
        return [
            "journalctl",
            "--no-pager",
            "-o",
            "short-iso",
            *ctx.journal_range(),
            "-n",
            str(ctx.journal_lines),
            f"_UID={ctx.user_uid}",
            *args,
        ]

    return Command(name, description, argv, privileged=True, ok_codes=(0, 1))


def has(binary: str) -> bool:
    return shutil.which(binary) is not None


def sys_entries(path: str) -> list[str]:
    """Names inside a /sys or /proc directory, empty when absent."""
    try:
        return sorted(p.name for p in Path(path).iterdir())
    except OSError:
        return []


def exists(path: str) -> bool:
    return Path(path).exists()
