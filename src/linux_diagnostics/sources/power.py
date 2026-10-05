"""Power management, suspend/resume, thermal throttling, CPU frequency."""

from __future__ import annotations

from linux_diagnostics.model import Category
from linux_diagnostics.sources._helpers import cmd, files, journal_grep

CATEGORY = Category(
    "power",
    "Suspend/resume history, batteries, CPU frequency governors, thermal throttling, TLP/power-profiles.",
    [
        cmd("upower", "Power devices (batteries, adapters)", ["upower", "-d"], optional=True),
        cmd(
            "power-supply",
            "Kernel power supply sysfs",
            ["sh", "-c", 'for p in /sys/class/power_supply/*; do echo "## $p"; cat $p/uevent; done'],
            optional=True,
        ),
        files(
            "mem-sleep",
            "Supported and selected suspend modes",
            ["/sys/power/mem_sleep", "/sys/power/state"],
            optional=True,
        ),
        journal_grep(
            "journal-suspend",
            "Suspend/resume/hibernate events and failures",
            r"suspend|resume|hibernat|sleep state|pm: |s2idle|wakeup|wake up|rtc_cmos|acpi.*(lid|button)|freezing|thawing",
        ),
        journal_grep(
            "journal-thermal",
            "Thermal throttling and critical temperature",
            r"thermal|throttl|critical temperature|core temperature|power limit|package temperature",
            kernel=True,
        ),
        cmd("cpupower", "CPU frequency policy", ["cpupower", "frequency-info"], optional=True),
        cmd(
            "cpufreq-sysfs",
            "Governor and current frequency per CPU",
            [
                "sh",
                "-c",
                'for c in /sys/devices/system/cpu/cpu[0-9]*/cpufreq; do echo "$c: gov=$(cat $c/scaling_governor) cur=$(cat $c/scaling_cur_freq) min=$(cat $c/scaling_min_freq) max=$(cat $c/scaling_max_freq)"; done; cat /sys/devices/system/cpu/cpufreq/policy0/energy_performance_preference 2>/dev/null',
            ],
            optional=True,
        ),
        cmd("power-profiles", "power-profiles-daemon state", ["powerprofilesctl"], optional=True, ok_codes=(0, 1)),
        cmd("tlp", "TLP status", ["tlp-stat", "-s", "-b", "-p"], privileged=True, optional=True),
        cmd(
            "power-services",
            "Power related units",
            [
                "systemctl",
                "--no-pager",
                "status",
                "thermald.service",
                "tlp.service",
                "power-profiles-daemon.service",
                "systemd-logind.service",
            ],
            optional=True,
            ok_codes=(0, 3, 4),
        ),
        files(
            "logind-conf",
            "logind power/lid configuration",
            [
                "/etc/systemd/logind.conf",
                "/etc/systemd/logind.conf.d/*.conf",
                "/etc/systemd/sleep.conf",
                "/etc/systemd/sleep.conf.d/*.conf",
            ],
            optional=True,
        ),
        cmd(
            "wakeup-sources",
            "Devices allowed to wake the system",
            ["sh", "-c", "cat /proc/acpi/wakeup; echo; grep -H . /sys/bus/usb/devices/*/power/wakeup 2>/dev/null"],
            optional=True,
        ),
        cmd("acpi", "ACPI battery/thermal/AC info", ["acpi", "-V"], optional=True),
    ],
)
