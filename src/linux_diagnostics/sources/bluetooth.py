"""Bluetooth stack: controller, devices, bluez service and kernel driver."""

from __future__ import annotations

from linux_diagnostics.model import Category
from linux_diagnostics.sources._helpers import cmd, files, journal, journal_grep, user_journal

CATEGORY = Category(
    "bluetooth",
    "Controllers, paired devices, bluez service logs, btusb/hci kernel messages, rfkill.",
    [
        cmd("rfkill", "Soft/hard radio blocks", ["rfkill", "list"], optional=True),
        cmd("bluetoothctl-list", "Bluetooth controllers", ["bluetoothctl", "list"], optional=True),
        cmd(
            "bluetoothctl-show",
            "Default controller state (powered, discoverable, UUIDs)",
            ["bluetoothctl", "show"],
            optional=True,
        ),
        cmd("bluetoothctl-devices", "Known devices", ["bluetoothctl", "devices"], optional=True),
        cmd("bluetoothctl-paired", "Paired devices", ["bluetoothctl", "devices", "Paired"], optional=True),
        cmd("bluetoothctl-connected", "Connected devices", ["bluetoothctl", "devices", "Connected"], optional=True),
        cmd(
            "bluetoothctl-device-info",
            "Info for every known device",
            [
                "sh",
                "-c",
                "for m in $(bluetoothctl devices | awk '{print $2}'); do echo \"## $m\"; bluetoothctl info $m; echo; done",
            ],
            optional=True,
        ),
        cmd("hciconfig", "HCI interface details (legacy tool)", ["hciconfig", "-a"], optional=True),
        cmd("btmgmt", "Controller info via management API", ["btmgmt", "info"], privileged=True, optional=True),
        cmd(
            "bluetooth-service",
            "bluetooth.service state",
            ["systemctl", "--no-pager", "-l", "status", "bluetooth.service"],
            ok_codes=(0, 3, 4),
        ),
        journal("journal-bluetooth-service", "bluez daemon log", "-u", "bluetooth.service"),
        journal_grep(
            "journal-bluetooth-kernel",
            "Kernel Bluetooth/HCI/btusb messages",
            r"bluetooth|hci\d|btusb|btintel|btrtl|btbcm|btmtk",
            kernel=True,
        ),
        journal_grep(
            "journal-bluetooth-all",
            "Any Bluetooth mention across the journal (audio profiles, agents, PipeWire)",
            r"bluetooth|bluez|bluetoothd|\ba2dp|hfp|hsp|avrcp",
        ),
        user_journal(
            "journal-user-bluetooth",
            "User-session Bluetooth (applets, PipeWire bluez plugin)",
            "--case-sensitive=false",
            "-g",
            "bluetooth|bluez|a2dp|hfp",
        ),
        files("bluetooth-conf", "bluez configuration", ["/etc/bluetooth/*.conf"], optional=True),
        cmd(
            "bluetooth-sys",
            "Controllers in sysfs with driver and power state",
            [
                "sh",
                "-c",
                'for h in /sys/class/bluetooth/hci*; do echo "$h -> $(readlink -f $h/device) driver=$(basename $(readlink -f $h/device/driver 2>/dev/null) 2>/dev/null)"; cat $h/device/power/runtime_status 2>/dev/null; done',
            ],
            optional=True,
        ),
        cmd(
            "bluetooth-usb",
            "USB Bluetooth adapters",
            [
                "sh",
                "-c",
                "lsusb | grep -iE 'bluetooth|wireless|8087:|0a12:|0bda:|13d3:|0cf3:' ; lsusb -t -v | grep -iB2 -A2 btusb",
            ],
            optional=True,
        ),
        cmd(
            "bluetooth-modules",
            "Loaded Bluetooth kernel modules",
            [
                "sh",
                "-c",
                "lsmod | grep -E '^(bluetooth|btusb|btintel|btrtl|btbcm|btmtk|rfcomm|bnep|hidp|btsdio|btuart)'",
            ],
        ),
        cmd(
            "bluetooth-var",
            "Stored adapter/device directories (names only)",
            ["sh", "-c", "find /var/lib/bluetooth -maxdepth 2 -printf '%p %TY-%Tm-%Td\\n'"],
            privileged=True,
            optional=True,
        ),
        cmd(
            "wpctl-bluetooth",
            "PipeWire Bluetooth devices",
            ["sh", "-c", "wpctl status | grep -iA30 'audio' | grep -iE 'bluez|bluetooth|\\*|Sinks|Sources'"],
            optional=True,
        ),
    ],
)
