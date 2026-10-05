"""Devices, driver bindings, firmware and udev."""

from __future__ import annotations

from linux_diagnostics.model import Category
from linux_diagnostics.sources._helpers import cmd, files, journal_grep

CATEGORY = Category(
    "hardware",
    "PCI/USB devices with bound drivers, firmware loading, udev database, sensors.",
    [
        cmd("lspci", "PCI devices with kernel driver and available modules", ["lspci", "-nnk"]),
        cmd(
            "lspci-verbose",
            "PCI devices, verbose (capabilities, IRQs, link state)",
            ["lspci", "-vvnn"],
            privileged=True,
        ),
        cmd("lsusb", "USB devices", ["lsusb"]),
        cmd("lsusb-tree", "USB topology with drivers and speeds", ["lsusb", "-t", "-v"]),
        cmd("lsusb-verbose", "USB descriptors (verbose)", ["lsusb", "-v"], privileged=True),
        cmd("lshw", "Hardware summary", ["lshw", "-short"], privileged=True, optional=True),
        cmd("inxi", "inxi full hardware report", ["inxi", "-Fxxxz"], optional=True),
        cmd("dmidecode", "DMI/SMBIOS: board, BIOS, memory slots", ["dmidecode"], privileged=True, optional=True),
        cmd("udevadm-db", "udev device database export", ["udevadm", "info", "--export-db"]),
        cmd(
            "drivers-bound",
            "Devices bound per driver under /sys/bus/*/drivers",
            [
                "sh",
                "-c",
                "for d in /sys/bus/*/drivers/*; do n=$(ls $d 2>/dev/null | grep -Ev '^(bind|unbind|uevent|module|new_id|remove_id)$' | tr '\\n' ' '); [ -n \"$n\" ] && echo \"$d: $n\"; done",
            ],
        ),
        cmd(
            "devices-unbound",
            "PCI devices without a driver",
            [
                "sh",
                "-c",
                'for d in /sys/bus/pci/devices/*; do [ -e $d/driver ] || echo "$(basename $d) $(cat $d/vendor 2>/dev/null):$(cat $d/device 2>/dev/null) class=$(cat $d/class 2>/dev/null)"; done',
            ],
        ),
        journal_grep(
            "journal-firmware",
            "Firmware load failures and missing blobs",
            r"firmware|microcode|failed to load|direct firmware load",
            kernel=True,
        ),
        journal_grep(
            "journal-driver-errors",
            "Driver probe failures and generic device errors",
            r"probe (of|failed|with error)|failed with error|error -\d+|deferred probe|device not accepting|can't set config|init failed|unknown symbol|disagrees about version",
            kernel=True,
        ),
        journal_grep(
            "journal-usb",
            "USB enumeration, resets and disconnects",
            r"usb \d+-[\d.]+:|hub \d+-|xhci|ehci|device descriptor read|reset (high|full|low|super)|not accepting address|unable to enumerate",
            kernel=True,
        ),
        journal_grep(
            "journal-pci-acpi",
            "PCI/ACPI/AER errors",
            r"pcieport|aer:|acpi (error|bios|warning)|\bAE_|nvme.*(abort|timeout|reset)",
            kernel=True,
        ),
        cmd("sensors", "Temperatures, fans and voltages", ["sensors"], optional=True),
        cmd(
            "thermal-zones",
            "Kernel thermal zones",
            [
                "sh",
                "-c",
                'for z in /sys/class/thermal/thermal_zone*; do echo "$z $(cat $z/type) $(cat $z/temp 2>/dev/null)"; done',
            ],
        ),
        cmd(
            "firmware-search",
            "Firmware files the kernel looks for (lsinitcpio/initramfs not inspected)",
            [
                "sh",
                "-c",
                "ls /lib/firmware 2>/dev/null | head -200; echo; echo '## modules referencing firmware files not present in /lib/firmware:'; for m in $(lsmod | awk 'NR>1{print $1}'); do for f in $(modinfo -F firmware $m 2>/dev/null); do [ -e /lib/firmware/$f ] || [ -e /lib/firmware/$f.zst ] || [ -e /lib/firmware/$f.xz ] || echo \"$m: $f MISSING\"; done; done",
            ],
        ),
        files(
            "dmi-ids",
            "Board/BIOS identity from sysfs",
            [
                "/sys/class/dmi/id/sys_vendor",
                "/sys/class/dmi/id/product_name",
                "/sys/class/dmi/id/bios_version",
                "/sys/class/dmi/id/bios_date",
                "/sys/class/dmi/id/board_name",
            ],
            optional=True,
        ),
        cmd("input-devices", "Input devices known to the kernel", ["cat", "/proc/bus/input/devices"]),
        cmd("libinput", "libinput device capabilities", ["libinput", "list-devices"], privileged=True, optional=True),
        cmd("xinput", "X input devices", ["xinput", "list"], optional=True),
        journal_grep(
            "journal-input",
            "HID/input device events",
            r"\bhid\b|hid-|input: |i2c_hid|psmouse|synaptics|elan|touchpad|keyboard",
            kernel=True,
        ),
    ],
)
