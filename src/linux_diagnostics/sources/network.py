"""Interfaces, routing, DNS, wireless and network manager logs."""

from __future__ import annotations

from collections.abc import Sequence

from linux_diagnostics.model import Category, Command, Context, Dynamic, FileSource
from linux_diagnostics.sources._helpers import cmd, files, journal, journal_grep, sys_entries


def _per_interface(_: Context) -> Sequence[Command | FileSource]:
    out: list[Command | FileSource] = []
    for ifname in sys_entries("/sys/class/net"):
        if ifname == "lo":
            continue
        out.append(cmd(f"ethtool-{ifname}", f"ethtool link settings for {ifname}", ["ethtool", ifname], optional=True))
        out.append(
            cmd(
                f"ethtool-driver-{ifname}",
                f"Driver and firmware for {ifname}",
                ["ethtool", "-i", ifname],
                optional=True,
            )
        )
        out.append(
            cmd(
                f"ethtool-stats-{ifname}",
                f"NIC statistics (errors, drops) for {ifname}",
                ["ethtool", "-S", ifname],
                optional=True,
                ok_codes=(0, 94),
            )
        )
        if sys_entries(f"/sys/class/net/{ifname}/wireless") or sys_entries(f"/sys/class/net/{ifname}/phy80211"):
            out.append(
                cmd(
                    f"iw-link-{ifname}",
                    f"Wireless link state for {ifname}",
                    ["iw", "dev", ifname, "link"],
                    optional=True,
                )
            )
            out.append(
                cmd(
                    f"iw-station-{ifname}",
                    f"Wireless station stats for {ifname}",
                    ["iw", "dev", ifname, "station", "dump"],
                    optional=True,
                )
            )
    return out


CATEGORY = Category(
    "network",
    "Interfaces, addresses, routes, sockets, DNS, Wi-Fi, NetworkManager/systemd-networkd/iwd/wpa_supplicant logs.",
    [
        cmd("ip-addr", "Addresses per interface", ["ip", "-d", "addr"]),
        cmd("ip-link-stats", "Link state and RX/TX counters", ["ip", "-s", "-s", "link"]),
        cmd("ip-route", "IPv4 routing table", ["ip", "route", "show", "table", "all"]),
        cmd("ip-route6", "IPv6 routing table", ["ip", "-6", "route", "show", "table", "all"]),
        cmd("ip-rule", "Policy routing rules", ["ip", "rule"]),
        cmd("ip-neigh", "ARP/NDP neighbour cache", ["ip", "neigh"]),
        cmd("ss-listen", "Listening sockets with owning processes", ["ss", "-tulpn"], privileged=True),
        cmd("ss-all", "All TCP/UDP sockets with state and process", ["ss", "-tunap"], privileged=True),
        cmd("ss-summary", "Socket statistics summary", ["ss", "-s"]),
        files("resolv-conf", "Resolver configuration", ["/etc/resolv.conf"]),
        cmd("resolvectl", "systemd-resolved status (DNS servers per link)", ["resolvectl", "status"], optional=True),
        files("hosts", "/etc/hosts", ["/etc/hosts"]),
        files("nsswitch", "Name service switch order", ["/etc/nsswitch.conf"]),
        cmd("nmcli-general", "NetworkManager overall state", ["nmcli", "general", "status"], optional=True),
        cmd("nmcli-devices", "NetworkManager devices", ["nmcli", "-f", "all", "device"], optional=True),
        cmd("nmcli-connections", "NetworkManager connections", ["nmcli", "-f", "all", "connection"], optional=True),
        cmd(
            "nmcli-wifi", "Visible Wi-Fi networks", ["nmcli", "device", "wifi", "list", "--rescan", "no"], optional=True
        ),
        cmd("iw-dev", "Wireless interfaces", ["iw", "dev"], optional=True),
        cmd("iw-reg", "Wireless regulatory domain", ["iw", "reg", "get"], optional=True),
        cmd("networkctl", "systemd-networkd links", ["networkctl", "status", "--all"], optional=True, ok_codes=(0, 1)),
        cmd(
            "net-services",
            "Network daemon states",
            [
                "systemctl",
                "--no-pager",
                "-l",
                "status",
                "NetworkManager.service",
                "systemd-networkd.service",
                "systemd-resolved.service",
                "wpa_supplicant.service",
                "iwd.service",
                "dhcpcd.service",
            ],
            ok_codes=(0, 3, 4),
        ),
        journal("journal-networkmanager", "NetworkManager log", "-u", "NetworkManager.service"),
        journal(
            "journal-networkd-resolved",
            "systemd-networkd and systemd-resolved log",
            "-u",
            "systemd-networkd.service",
            "-u",
            "systemd-resolved.service",
        ),
        journal(
            "journal-wifi-daemons", "wpa_supplicant / iwd log", "-u", "wpa_supplicant.service", "-u", "iwd.service"
        ),
        journal_grep(
            "journal-network-kernel",
            "Kernel NIC/Wi-Fi driver messages",
            r"link (is )?(up|down)|carrier|wlan|wlp|iwlwifi|ath\d+k|rtw|rtl8|mt76|brcmfmac|r8169|e1000|igc|igb|ixgbe|tg3|nic|phy\b|eth\d|enp|renamed from",
            kernel=True,
        ),
        Dynamic("per-interface", "ethtool / iw per interface", _per_interface),
        files("networkd-conf", "systemd-networkd configuration", ["/etc/systemd/network/*"], optional=True),
        files(
            "nm-conf",
            "NetworkManager configuration (no secrets)",
            ["/etc/NetworkManager/NetworkManager.conf", "/etc/NetworkManager/conf.d/*.conf"],
            optional=True,
        ),
        cmd(
            "sysctl-net",
            "Network kernel tunables",
            [
                "sysctl",
                "net.ipv4.ip_forward",
                "net.ipv4.conf.all.rp_filter",
                "net.core.rmem_max",
                "net.core.wmem_max",
                "net.ipv4.tcp_congestion_control",
                "net.netfilter.nf_conntrack_count",
                "net.netfilter.nf_conntrack_max",
            ],
        ),
    ],
)
