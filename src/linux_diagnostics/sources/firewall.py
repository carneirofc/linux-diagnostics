"""Packet filtering rules and daemons."""

from __future__ import annotations

from linux_diagnostics.model import Category
from linux_diagnostics.sources._helpers import cmd, files, journal, journal_grep

CATEGORY = Category(
    "firewall",
    "nftables/iptables rulesets, ufw/firewalld state, drops logged by the kernel, conntrack.",
    [
        cmd("nft-ruleset", "Full nftables ruleset", ["nft", "list", "ruleset"], privileged=True, optional=True),
        cmd("iptables-save", "iptables (IPv4) rules", ["iptables-save", "-c"], privileged=True, optional=True),
        cmd("ip6tables-save", "ip6tables (IPv6) rules", ["ip6tables-save", "-c"], privileged=True, optional=True),
        cmd(
            "ufw-status",
            "ufw status and numbered rules",
            ["ufw", "status", "verbose"],
            privileged=True,
            optional=True,
            ok_codes=(0, 1),
        ),
        cmd(
            "firewalld-zones",
            "firewalld active configuration",
            ["firewall-cmd", "--list-all-zones"],
            privileged=True,
            optional=True,
        ),
        cmd(
            "firewalld-state",
            "firewalld state and default zone",
            ["sh", "-c", "firewall-cmd --state; firewall-cmd --get-default-zone; firewall-cmd --get-active-zones"],
            privileged=True,
            optional=True,
        ),
        cmd(
            "firewall-services",
            "Firewall unit states",
            [
                "systemctl",
                "--no-pager",
                "-l",
                "status",
                "nftables.service",
                "iptables.service",
                "ip6tables.service",
                "ufw.service",
                "firewalld.service",
                "fail2ban.service",
            ],
            ok_codes=(0, 3, 4),
        ),
        journal(
            "journal-firewall-units",
            "Firewall daemon logs",
            "-u",
            "firewalld.service",
            "-u",
            "ufw.service",
            "-u",
            "nftables.service",
            "-u",
            "fail2ban.service",
        ),
        journal_grep(
            "journal-firewall-kernel",
            "Kernel-logged packet drops/rejects (UFW BLOCK, nft log, firewalld)",
            r"ufw (block|audit|allow)|_DROP|_REJECT|FINAL_REJECT|filter_IN|nft|iptables|netfilter|conntrack|xt_",
            kernel=True,
        ),
        cmd(
            "conntrack-count",
            "Conntrack table usage",
            [
                "sh",
                "-c",
                "cat /proc/sys/net/netfilter/nf_conntrack_count /proc/sys/net/netfilter/nf_conntrack_max 2>/dev/null",
            ],
            optional=True,
        ),
        cmd(
            "conntrack-list",
            "Tracked connections (first 500)",
            ["sh", "-c", "conntrack -L 2>/dev/null | head -500"],
            privileged=True,
            optional=True,
        ),
        files(
            "nftables-conf",
            "nftables configuration files",
            ["/etc/nftables.conf", "/etc/nftables.d/*", "/etc/sysconfig/nftables.conf"],
            optional=True,
        ),
        files(
            "ufw-rules",
            "ufw rule files",
            ["/etc/ufw/user.rules", "/etc/ufw/user6.rules", "/etc/ufw/ufw.conf"],
            privileged=True,
            optional=True,
        ),
        files(
            "firewalld-conf",
            "firewalld configuration",
            ["/etc/firewalld/firewalld.conf", "/etc/firewalld/zones/*.xml"],
            privileged=True,
            optional=True,
        ),
        cmd(
            "netfilter-modules",
            "Loaded netfilter modules",
            ["sh", "-c", "lsmod | grep -E '^(nf_|nft_|xt_|ipt_|ip6t_|iptable|ip6table|br_netfilter)'"],
        ),
        cmd("fail2ban", "fail2ban jails", ["fail2ban-client", "status"], privileged=True, optional=True),
    ],
)
