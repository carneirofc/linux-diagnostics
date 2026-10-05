"""Package manager history, to correlate breakage with updates."""

from __future__ import annotations

from collections.abc import Sequence

from linux_diagnostics.model import Category, Command, Context, Dynamic, FileSource
from linux_diagnostics.sources._helpers import cmd, exists, files, has


def _by_manager(_: Context) -> Sequence[Command | FileSource]:
    out: list[Command | FileSource] = []
    if has("pacman"):
        out.append(files("pacman-log", "pacman transaction log (tail)", ["/var/log/pacman.log"], tail_lines=1500))
        out.append(
            cmd(
                "pacman-recent",
                "Recently installed/upgraded packages",
                ["sh", "-c", "grep -E '\\] (installed|upgraded|removed|downgraded) ' /var/log/pacman.log | tail -300"],
            )
        )
        out.append(
            cmd(
                "pacman-kernel-packages",
                "Installed kernel, firmware and driver packages",
                [
                    "sh",
                    "-c",
                    "pacman -Q | grep -Ei 'linux|firmware|nvidia|mesa|bluez|nfs|pipewire|networkmanager|iwd|wpa|systemd|xf86|wayland|ufw|nftables|iptables|firewalld'",
                ],
            )
        )
        out.append(
            cmd(
                "pacman-check",
                "Packages with modified/missing files",
                ["sh", "-c", "pacman -Qkk 2>&1 | grep -v ' 0 altered' | head -200"],
                timeout=180,
            )
        )
    if has("dpkg"):
        out.append(files("dpkg-log", "dpkg log (tail)", ["/var/log/dpkg.log"], tail_lines=1500))
        out.append(files("apt-history", "apt history", ["/var/log/apt/history.log"], tail_lines=600))
        out.append(
            cmd(
                "dpkg-kernel-packages",
                "Installed kernel, firmware and driver packages",
                [
                    "sh",
                    "-c",
                    "dpkg -l | grep -Ei 'linux-|firmware|nvidia|mesa|bluez|nfs|pipewire|network-manager|wpasupplicant|iwd|systemd|xserver|ufw|nftables|iptables|firewalld'",
                ],
            )
        )
    if has("rpm"):
        out.append(cmd("rpm-recent", "Recently installed packages (rpm)", ["sh", "-c", "rpm -qa --last | head -300"]))
        out.append(
            cmd(
                "rpm-kernel-packages",
                "Installed kernel, firmware and driver packages",
                [
                    "sh",
                    "-c",
                    "rpm -qa | grep -Ei 'kernel|firmware|nvidia|mesa|bluez|nfs|pipewire|NetworkManager|wpa|iwd|systemd|xorg|firewalld|nftables|iptables' | sort",
                ],
            )
        )
    if has("dnf"):
        out.append(cmd("dnf-history", "dnf transaction history", ["dnf", "history", "list"], optional=True))
    if has("zypper"):
        out.append(files("zypper-history", "zypper history (tail)", ["/var/log/zypp/history"], tail_lines=600))
    if has("flatpak"):
        out.append(cmd("flatpak", "Installed flatpaks", ["flatpak", "list"], optional=True))
    if has("snap"):
        out.append(cmd("snap", "Installed snaps", ["snap", "list"], optional=True))
    if exists("/boot"):
        out.append(
            cmd(
                "boot-dir",
                "Kernels and initramfs present in /boot",
                ["sh", "-c", "ls -la /boot /boot/loader/entries 2>/dev/null"],
                privileged=True,
            )
        )
    return out


CATEGORY = Category(
    "packages",
    "Package manager history and installed kernel/driver/firmware packages (correlate problems with updates).",
    [
        Dynamic("package-manager", "Detect package manager and dump its history", _by_manager),
        cmd(
            "installed-kernels",
            "Kernel modules directories present",
            [
                "sh",
                "-c",
                "ls -la /lib/modules; echo; echo running: $(uname -r); [ -d /lib/modules/$(uname -r) ] || echo 'WARNING: no module directory for the running kernel (reboot needed after kernel upgrade?)'",
            ],
        ),
    ],
)
