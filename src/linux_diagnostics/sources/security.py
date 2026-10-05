"""Mandatory access control and audit denials that silently break things."""

from __future__ import annotations

from linux_diagnostics.model import Category
from linux_diagnostics.sources._helpers import cmd, files, journal_grep

CATEGORY = Category(
    "security",
    "SELinux/AppArmor status and denials, audit log, polkit failures, users and groups relevant to devices.",
    [
        cmd("sestatus", "SELinux status", ["sestatus"], optional=True),
        cmd("apparmor", "AppArmor profiles", ["aa-status"], privileged=True, optional=True),
        journal_grep(
            "journal-mac-denials",
            "SELinux AVC and AppArmor denials",
            r"avc:  denied|apparmor=\"denied\"|apparmor=\"audit\"|selinux",
        ),
        journal_grep("journal-polkit", "polkit authorization failures", r"polkit|authorization|not authorized|pkexec"),
        files(
            "audit-log",
            "Audit log (tail)",
            ["/var/log/audit/audit.log"],
            privileged=True,
            optional=True,
            tail_lines=1500,
        ),
        cmd(
            "groups",
            "Invoking user's groups (lp/bluetooth, video, input, audio, wheel...)",
            ["sh", "-c", "id ${SUDO_USER:-$USER}"],
        ),
        cmd(
            "sudo-journal",
            "Recent sudo usage",
            ["sh", "-c", "journalctl --no-pager -b 0 -n 200 _COMM=sudo"],
            privileged=True,
        ),
        files(
            "sshd-config",
            "sshd configuration",
            ["/etc/ssh/sshd_config", "/etc/ssh/sshd_config.d/*.conf"],
            privileged=True,
            optional=True,
        ),
        cmd(
            "ssh-service",
            "sshd state",
            ["systemctl", "--no-pager", "status", "sshd.service", "ssh.service"],
            optional=True,
            ok_codes=(0, 3, 4),
        ),
    ],
)
