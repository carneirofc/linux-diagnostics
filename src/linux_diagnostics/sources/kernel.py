"""Kernel ring buffer, kernel journal, modules and taint."""

from __future__ import annotations

from linux_diagnostics.model import Category, Command, Context
from linux_diagnostics.sources._helpers import cmd, files, journal, journal_grep


def _journal_prev_boot(ctx: Context) -> list[str]:
    return ["journalctl", "--no-pager", "-o", "short-iso", "-b", "-1", "-p", "warning", "-n", str(ctx.journal_lines)]


CATEGORY = Category(
    "kernel",
    "dmesg, kernel journal, loaded modules, taint state and sysctl.",
    [
        cmd(
            "dmesg", "Full kernel ring buffer with human timestamps", ["dmesg", "-T", "--color=never"], privileged=True
        ),
        cmd(
            "dmesg-errors",
            "Kernel messages at warning level or worse",
            ["dmesg", "-T", "--color=never", "--level=emerg,alert,crit,err,warn"],
            privileged=True,
        ),
        journal("journal-kernel", "Kernel journal for the selected window", "-k"),
        journal("journal-kernel-errors", "Kernel journal, priority err and above", "-k", "-p", "err"),
        Command(
            "journal-prev-boot-warnings",
            "Warnings and errors from the previous boot",
            _journal_prev_boot,
            privileged=True,
        ),
        cmd("journal-boots", "List of recorded boots", ["journalctl", "--no-pager", "--list-boots"], privileged=True),
        journal_grep(
            "journal-hung-tasks",
            "Hung tasks, soft/hard lockups, RCU stalls",
            r"hung_task|blocked for more than|soft lockup|hard lockup|rcu_(sched|preempt).*stall|watchdog",
            kernel=True,
        ),
        journal_grep(
            "journal-oom",
            "Out-of-memory killer activity",
            r"out of memory|oom-killer|oom_reaper|killed process",
            kernel=True,
        ),
        journal_grep(
            "journal-segfaults",
            "User-space crashes reported by the kernel",
            r"segfault at|general protection|traps:|trap divide",
            kernel=True,
        ),
        cmd("lsmod", "Loaded kernel modules and users", ["lsmod"]),
        files("tainted", "Kernel taint bitmask (0 = clean); decoded in summary.md", ["/proc/sys/kernel/tainted"]),
        files(
            "modprobe-conf",
            "modprobe options and blacklists",
            ["/etc/modprobe.d/*.conf", "/usr/lib/modprobe.d/*.conf"],
            optional=True,
        ),
        files("modules-load", "Modules loaded at boot", ["/etc/modules-load.d/*.conf", "/etc/modules"], optional=True),
        cmd(
            "modules-load-status",
            "systemd-modules-load unit state",
            ["systemctl", "--no-pager", "status", "systemd-modules-load.service"],
            ok_codes=(0, 3, 4),
        ),
        cmd("sysctl", "All kernel tunables", ["sysctl", "-a"], privileged=True),
        files("version", "Exact kernel build string", ["/proc/version"]),
        cmd(
            "kernel-config-flags",
            "Interesting kernel config options",
            [
                "sh",
                "-c",
                "f=/proc/config.gz; [ -r $f ] && zcat $f | grep -E 'CONFIG_(NFS|BT|SUNRPC|NETFILTER|NFT|MODULE_SIG|DEBUG_INFO|PREEMPT|HZ_)' || "
                "{ f=/boot/config-$(uname -r); [ -r $f ] && grep -E 'CONFIG_(NFS|BT|SUNRPC|NETFILTER|NFT|MODULE_SIG|PREEMPT|HZ_)' $f; }",
            ],
            optional=True,
        ),
        cmd("interrupts", "Interrupt counters per CPU", ["cat", "/proc/interrupts"]),
        cmd("softirqs", "Softirq counters", ["cat", "/proc/softirqs"]),
    ],
)
