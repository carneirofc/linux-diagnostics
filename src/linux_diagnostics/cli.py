"""Command line interface."""

from __future__ import annotations

import argparse
import getpass
import os
import pwd
import shutil
import socket
import subprocess
import sys
import tarfile
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from linux_diagnostics import __version__
from linux_diagnostics.model import Category, Context, Result, Status
from linux_diagnostics.redact import Redactor
from linux_diagnostics.report import write_index, write_manifest
from linux_diagnostics.runner import collect
from linux_diagnostics.search import format_hit, search
from linux_diagnostics.sources import CATEGORIES, by_name
from linux_diagnostics.triage import render_summary

SUBCOMMANDS = ("collect", "list", "search", "summary")


def _invoking_user() -> tuple[int, Path, str]:
    """uid, home and name of the real user, even under sudo."""
    sudo_uid = os.environ.get("SUDO_UID")
    uid = int(sudo_uid) if sudo_uid and sudo_uid.isdigit() else os.getuid()
    try:
        entry = pwd.getpwuid(uid)
        return uid, Path(entry.pw_dir), entry.pw_name
    except KeyError:
        return uid, Path.home(), getpass.getuser()


def _sudo_prefix(mode: str, quiet: bool) -> tuple[str, ...]:
    """Decide whether privileged commands get a sudo prefix."""
    if os.geteuid() == 0 or mode == "never":
        return ()
    if shutil.which("sudo") is None:
        if mode == "always" and not quiet:
            print("warning: --sudo requested but sudo is not installed", file=sys.stderr)
        return ()
    if mode == "always":
        # Interactive credential refresh once, then non-interactive for every command.
        rc = subprocess.run(["sudo", "-v"], check=False).returncode
        if rc != 0:
            print("warning: sudo authentication failed; continuing unprivileged", file=sys.stderr)
            return ()
        return ("sudo", "-n")
    probe = subprocess.run(["sudo", "-n", "true"], capture_output=True, check=False)
    if probe.returncode == 0:
        return ("sudo", "-n")
    if not quiet:
        print(
            "note: not root and sudo needs a password; run with --sudo (or as root) for firewall rules, "
            "SMART data and complete journals",
            file=sys.stderr,
        )
    return ()


def _select_categories(include: str | None, exclude: str | None) -> list[Category]:
    known = by_name()
    chosen = list(CATEGORIES)
    if include:
        names = [n.strip() for n in include.split(",") if n.strip()]
        unknown = [n for n in names if n not in known]
        if unknown:
            raise SystemExit(f"unknown category: {', '.join(unknown)}; see `linux-diagnostics list`")
        chosen = [known[n] for n in names]
    if exclude:
        drop = {n.strip() for n in exclude.split(",")}
        chosen = [c for c in chosen if c.name not in drop]
    return chosen


def _default_output() -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return Path.cwd() / f"linux-diagnostics-{socket.gethostname()}-{stamp}"


def _progress(result: Result) -> None:
    marks = {
        Status.OK: "ok  ",
        Status.EMPTY: "none",
        Status.ERROR: "ERR ",
        Status.DENIED: "DENY",
        Status.MISSING: "miss",
        Status.TIMEOUT: "TIME",
        Status.SKIPPED: "skip",
    }
    if result.status == Status.MISSING and result.optional:
        return
    size = f"{result.size / 1024:7.1f} KB" if result.path else " " * 10
    note = f"  ({result.note})" if result.note and result.status not in (Status.OK, Status.EMPTY) else ""
    print(f"[{marks[result.status]}] {size}  {result.category}/{result.name}{note}", file=sys.stderr)


def cmd_collect(args: argparse.Namespace) -> int:
    categories = _select_categories(args.categories, args.exclude)
    output = Path(args.output) if args.output else _default_output()
    if output.exists() and any(output.iterdir()):
        raise SystemExit(f"output directory is not empty: {output}")
    output.mkdir(parents=True, exist_ok=True)
    uid, home, username = _invoking_user()
    ctx = Context(
        output_dir=output,
        since=args.since,
        journal_lines=args.journal_lines,
        timeout=args.timeout,
        max_bytes=args.max_bytes,
        is_root=os.geteuid() == 0,
        sudo=_sudo_prefix(args.sudo, args.quiet),
        user_uid=uid,
        user_home=home,
        redact=args.redact,
    )
    transform = Redactor(socket.gethostname(), username) if args.redact else None
    if not args.quiet:
        print(f"collecting {len(categories)} categories into {output}", file=sys.stderr)
    results = collect(
        categories,
        ctx,
        workers=args.workers,
        transform=transform,
        on_result=None if args.quiet else _progress,
    )
    options = {k: v for k, v in vars(args).items() if k not in ("func", "command")}
    write_manifest(ctx, categories, results, options)
    write_index(ctx, categories, results)
    summary = render_summary(output)
    if transform:
        summary = transform(summary)
    (output / "summary.md").write_text(summary, encoding="utf-8")

    counts: dict[str, int] = {}
    for r in results:
        counts[r.status.value] = counts.get(r.status.value, 0) + 1
    if not args.quiet:
        print("", file=sys.stderr)
        print("status: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())), file=sys.stderr)
    if args.archive:
        archive = output.with_suffix(".tar.gz")
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(output, arcname=output.name)
        if not args.quiet:
            print(f"archive: {archive}", file=sys.stderr)
    print(output)
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    for cat in _select_categories(args.categories, None):
        print(f"{cat.name}: {cat.description}")
        if args.verbose:
            for src in cat.sources:
                print(f"  - {src.name}: {src.description}")
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    bundle = Path(args.bundle)
    if not bundle.is_dir():
        raise SystemExit(f"not a bundle directory: {bundle}")
    hits = 0
    for hit in search(
        bundle,
        args.pattern,
        ignore_case=not args.case_sensitive,
        context=args.context,
        category=args.category,
        max_hits=args.max_hits,
    ):
        print(format_hit(hit))
        hits += 1
    return 0 if hits else 1


def cmd_summary(args: argparse.Namespace) -> int:
    bundle = Path(args.bundle)
    if not bundle.is_dir():
        raise SystemExit(f"not a bundle directory: {bundle}")
    text = render_summary(bundle)
    if args.write:
        (bundle / "summary.md").write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="linux-diagnostics",
        description="Collect Linux diagnostics into a directory that an LLM (or a human) can read and query.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    c = sub.add_parser("collect", help="collect diagnostics into a bundle directory (default)")
    c.add_argument("-o", "--output", help="bundle directory (default: ./linux-diagnostics-<host>-<timestamp>)")
    c.add_argument("-c", "--categories", help="comma-separated categories to collect (default: all)")
    c.add_argument("-x", "--exclude", help="comma-separated categories to skip")
    c.add_argument("--since", help="journal window, e.g. '-2h', '2024-01-31', 'yesterday' (default: current boot)")
    c.add_argument("--journal-lines", type=int, default=20000, help="max lines per journal query (default: 20000)")
    c.add_argument("--timeout", type=float, default=45.0, help="per-command timeout in seconds (default: 45)")
    c.add_argument(
        "--max-bytes", type=int, default=8 * 1024 * 1024, help="truncate outputs larger than this (default: 8 MiB)"
    )
    c.add_argument("-j", "--workers", type=int, default=8, help="parallel collectors (default: 8)")
    c.add_argument(
        "--sudo",
        nargs="?",
        const="always",
        default="auto",
        choices=("auto", "always", "never"),
        help="use sudo for privileged sources: auto (only if passwordless), always (prompt once), never",
    )
    c.add_argument(
        "--redact", action="store_true", help="mask MACs, public IPs, serials, SSIDs, hostname and home path"
    )
    c.add_argument("--archive", action="store_true", help="also write <bundle>.tar.gz")
    c.add_argument("-q", "--quiet", action="store_true", help="no progress output")
    c.set_defaults(func=cmd_collect)

    ls = sub.add_parser("list", help="list categories and sources")
    ls.add_argument("-c", "--categories", help="comma-separated categories to show")
    ls.add_argument("-v", "--verbose", action="store_true", help="also list every source")
    ls.set_defaults(func=cmd_list)

    s = sub.add_parser("search", help="regex search across a bundle (grep-like output)")
    s.add_argument("bundle", help="bundle directory")
    s.add_argument("pattern", help="Python regular expression")
    s.add_argument("-c", "--category", help="restrict to one category directory")
    s.add_argument("-C", "--context", type=int, default=0, help="lines of context")
    s.add_argument("--case-sensitive", action="store_true")
    s.add_argument("--max-hits", type=int, default=500)
    s.set_defaults(func=cmd_search)

    sm = sub.add_parser("summary", help="(re)generate the triage summary of an existing bundle")
    sm.add_argument("bundle", help="bundle directory")
    sm.add_argument("-w", "--write", action="store_true", help="overwrite summary.md in the bundle")
    sm.set_defaults(func=cmd_summary)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if not raw or (raw[0] not in SUBCOMMANDS and raw[0] not in ("-h", "--help", "--version")):
        raw.insert(0, "collect")
    parser = build_parser()
    args = parser.parse_args(raw)
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
