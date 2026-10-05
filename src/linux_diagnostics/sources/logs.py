"""Classic plain-text logs for systems without (or beside) journald."""

from __future__ import annotations

from linux_diagnostics.model import Category
from linux_diagnostics.sources._helpers import cmd, files

CATEGORY = Category(
    "logs",
    "Traditional /var/log files (syslog, messages, kern.log, boot.log, auth.log) and recent files in /var/log.",
    [
        files("syslog", "syslog (tail)", ["/var/log/syslog"], privileged=True, optional=True, tail_lines=3000),
        files("messages", "messages (tail)", ["/var/log/messages"], privileged=True, optional=True, tail_lines=3000),
        files("kern-log", "kern.log (tail)", ["/var/log/kern.log"], privileged=True, optional=True, tail_lines=3000),
        files(
            "auth-log",
            "auth.log / secure (tail)",
            ["/var/log/auth.log", "/var/log/secure"],
            privileged=True,
            optional=True,
            tail_lines=1000,
        ),
        files("boot-log", "boot.log", ["/var/log/boot.log"], privileged=True, optional=True, tail_lines=1000),
        files(
            "cups-error",
            "CUPS error log (tail)",
            ["/var/log/cups/error_log"],
            privileged=True,
            optional=True,
            tail_lines=500,
        ),
        cmd("var-log-listing", "Files in /var/log by modification time", ["sh", "-c", "ls -lat /var/log | head -80"]),
        cmd(
            "recent-logs",
            "Log files modified in the last day",
            [
                "sh",
                "-c",
                "find /var/log -type f -mtime -1 -printf '%TY-%Tm-%Td %TH:%TM %10s %p\\n' 2>/dev/null | sort -r | head -100",
            ],
            privileged=True,
        ),
    ],
)
