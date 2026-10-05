"""Host identity, resources and running processes."""

from __future__ import annotations

from linux_diagnostics.model import Category
from linux_diagnostics.sources._helpers import cmd, files

CATEGORY = Category(
    "system",
    "Host identity, kernel version, CPU/memory/disk usage, load and processes.",
    [
        files("os-release", "Distribution identification", ["/etc/os-release"]),
        cmd("uname", "Kernel release, architecture and build", ["uname", "-a"]),
        cmd("hostnamectl", "Hostname, chassis, virtualization, firmware", ["hostnamectl"], optional=True),
        cmd("uptime", "Uptime and load average", ["uptime"]),
        cmd("timedatectl", "Clock, timezone and NTP sync state", ["timedatectl"], optional=True),
        cmd("lscpu", "CPU model, topology, flags and vulnerabilities", ["lscpu"]),
        files("meminfo", "Detailed memory accounting", ["/proc/meminfo"]),
        cmd("free", "Memory and swap usage", ["free", "-h"]),
        cmd("swapon", "Active swap devices", ["swapon", "--show"]),
        cmd("df", "Filesystem usage (space)", ["df", "-hT", "-x", "tmpfs", "-x", "devtmpfs"]),
        cmd("df-inodes", "Filesystem usage (inodes)", ["df", "-ihT", "-x", "tmpfs", "-x", "devtmpfs"]),
        cmd(
            "ps-cpu",
            "Processes sorted by CPU usage",
            ["ps", "axo", "pid,ppid,user,stat,%cpu,%mem,rss,etime,wchan:20,comm,args", "--sort=-%cpu"],
        ),
        cmd(
            "ps-mem",
            "Processes sorted by resident memory",
            ["ps", "axo", "pid,ppid,user,stat,%cpu,%mem,rss,etime,comm,args", "--sort=-rss"],
        ),
        cmd(
            "ps-blocked",
            "Processes in uninterruptible sleep (D state: stuck I/O, hung NFS, driver waits)",
            ["sh", "-c", "ps axo pid,ppid,user,stat,wchan:32,etime,comm,args | awk 'NR==1 || $4 ~ /D/'"],
        ),
        cmd("top", "Snapshot of top (batch mode)", ["top", "-b", "-n", "1", "-w", "300"]),
        cmd("vmstat", "Virtual memory, I/O and CPU statistics (3 samples)", ["vmstat", "1", "3"]),
        cmd("loginctl", "Login sessions and seats", ["loginctl", "list-sessions"], optional=True),
        cmd(
            "env-session",
            "Desktop session environment hints",
            [
                "sh",
                "-c",
                "env | grep -E '^(XDG_|DESKTOP_SESSION|WAYLAND_DISPLAY|DISPLAY|GDMSESSION|SHELL|LANG|LC_)' | sort",
            ],
        ),
        cmd("last-boots", "Recent boots, shutdowns and crashes (wtmp)", ["last", "-x", "-n", "40"], optional=True),
        files("cmdline", "Kernel command line", ["/proc/cmdline"]),
        cmd("virt-what", "Virtualization detection", ["systemd-detect-virt"], optional=True, ok_codes=(0, 1)),
    ],
)
