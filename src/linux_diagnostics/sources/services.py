"""systemd units, boot performance and the general journal."""

from __future__ import annotations

from linux_diagnostics.model import Category
from linux_diagnostics.sources._helpers import cmd, journal, user_journal

CATEGORY = Category(
    "services",
    "Failed units, unit list, timers, boot timing, coredumps and the system/user journal.",
    [
        cmd("systemctl-failed", "Failed units", ["systemctl", "--no-pager", "--failed", "--all"]),
        cmd(
            "systemctl-failed-user",
            "Failed user units",
            ["systemctl", "--user", "--no-pager", "--failed"],
            optional=True,
        ),
        cmd("systemctl-units", "All units with state", ["systemctl", "--no-pager", "list-units", "--all"]),
        cmd("systemctl-unit-files", "Unit enablement state", ["systemctl", "--no-pager", "list-unit-files"]),
        cmd("systemctl-timers", "Timers", ["systemctl", "--no-pager", "list-timers", "--all"]),
        cmd("systemctl-sockets", "Sockets", ["systemctl", "--no-pager", "list-sockets", "--all"]),
        cmd("systemctl-jobs", "Pending or stuck jobs", ["systemctl", "--no-pager", "list-jobs"]),
        cmd("systemd-status", "systemd overall state and unit tree", ["systemctl", "--no-pager", "status"]),
        cmd("analyze-time", "Boot time breakdown", ["systemd-analyze", "time"], optional=True),
        cmd("analyze-blame", "Slowest units at boot", ["systemd-analyze", "blame"], optional=True),
        cmd("analyze-critical-chain", "Critical chain", ["systemd-analyze", "critical-chain"], optional=True),
        cmd(
            "analyze-verify",
            "Unit file problems",
            ["systemd-analyze", "verify", "--recursive-errors=no", "default.target"],
            optional=True,
            timeout=60,
            ok_codes=(0, 1),
        ),
        cmd(
            "coredumpctl", "Recorded core dumps", ["coredumpctl", "list", "--no-pager"], optional=True, ok_codes=(0, 1)
        ),
        cmd(
            "coredumpctl-last",
            "Backtrace of the last core dump",
            ["coredumpctl", "info", "--no-pager", "-1"],
            optional=True,
            ok_codes=(0, 1),
        ),
        cmd("journal-disk-usage", "Journal size", ["journalctl", "--disk-usage"], privileged=True),
        cmd(
            "journal-verify",
            "Journal file integrity",
            ["journalctl", "--verify"],
            privileged=True,
            timeout=120,
            ok_codes=(0, 1),
        ),
        journal("journal-errors", "System journal, priority err and above", "-p", "err"),
        journal("journal-warnings", "System journal, priority warning and above", "-p", "warning"),
        journal("journal-full", "Full system journal for the window (tail, capped by --journal-lines)", lines=None),
        user_journal("journal-user", "User journal (desktop session daemons)"),
        user_journal("journal-user-errors", "User journal, priority err and above", "-p", "err"),
        cmd(
            "tmpfiles-warnings",
            "systemd-tmpfiles issues",
            ["systemd-tmpfiles", "--create", "--dry-run"],
            privileged=True,
            optional=True,
            timeout=60,
        ),
        cmd("cgroups", "cgroup tree with process counts", ["systemd-cgls", "--no-pager", "--all"], optional=True),
    ],
)
