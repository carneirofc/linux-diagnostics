"""Block devices, filesystems, SMART health and I/O errors."""

from __future__ import annotations

from collections.abc import Sequence

from linux_diagnostics.model import Category, Command, Context, Dynamic, FileSource
from linux_diagnostics.sources._helpers import cmd, files, journal_grep, sys_entries


def _per_disk(_: Context) -> Sequence[Command | FileSource]:
    out: list[Command | FileSource] = []
    for dev in sys_entries("/sys/block"):
        if dev.startswith(("loop", "ram", "zram", "dm-", "md", "sr")):
            continue
        out.append(
            cmd(
                f"smartctl-{dev}",
                f"SMART health and attributes for /dev/{dev}",
                ["smartctl", "-a", f"/dev/{dev}"],
                privileged=True,
                optional=True,
                timeout=60,
            )
        )
        out.append(
            files(
                f"queue-{dev}",
                f"I/O scheduler and queue settings for {dev}",
                [
                    f"/sys/block/{dev}/queue/scheduler",
                    f"/sys/block/{dev}/queue/rotational",
                    f"/sys/block/{dev}/queue/nr_requests",
                    f"/sys/block/{dev}/stat",
                ],
            )
        )
    return out


CATEGORY = Category(
    "storage",
    "Block devices, filesystems, mounts, SMART, RAID/LVM, I/O errors and scheduler settings.",
    [
        cmd(
            "lsblk",
            "Block devices, filesystems, mountpoints",
            ["lsblk", "-o", "NAME,KNAME,TYPE,SIZE,FSTYPE,LABEL,UUID,MOUNTPOINTS,MODEL,SERIAL,ROTA,TRAN,RM,STATE"],
        ),
        cmd("blkid", "Filesystem UUIDs and types", ["blkid"], privileged=True),
        cmd("findmnt", "Mount tree with options", ["findmnt", "-o", "TARGET,SOURCE,FSTYPE,OPTIONS"]),
        files("mounts", "/proc/self/mounts", ["/proc/self/mounts"]),
        cmd(
            "smartctl-scan", "Devices visible to smartmontools", ["smartctl", "--scan"], privileged=True, optional=True
        ),
        Dynamic("per-disk", "SMART and queue settings per disk", _per_disk),
        cmd("nvme-list", "NVMe controllers", ["nvme", "list"], privileged=True, optional=True),
        cmd(
            "mdadm",
            "Software RAID arrays",
            ["mdadm", "--detail", "--scan", "--verbose"],
            privileged=True,
            optional=True,
            ok_codes=(0, 1),
        ),
        files("mdstat", "Kernel RAID status", ["/proc/mdstat"], optional=True),
        cmd(
            "lvm",
            "LVM physical/volume/logical volumes",
            ["sh", "-c", "pvs; vgs; lvs -a -o +devices"],
            privileged=True,
            optional=True,
        ),
        cmd(
            "btrfs",
            "Btrfs filesystems and device error counters",
            [
                "sh",
                "-c",
                'btrfs filesystem show; for m in $(findmnt -t btrfs -n -o TARGET); do echo "## $m"; btrfs device stats $m; btrfs filesystem usage $m; done',
            ],
            privileged=True,
            optional=True,
        ),
        cmd("zfs", "ZFS pool status", ["zpool", "status", "-v"], optional=True, ok_codes=(0, 1)),
        cmd("iostat", "Per-device I/O statistics (2 samples)", ["iostat", "-xz", "1", "2"], optional=True),
        journal_grep(
            "journal-io-errors",
            "I/O errors, ATA/NVMe resets, filesystem errors",
            r"i/o error|blk_update_request|ata\d+(\.\d+)?: (error|exception|failed|hard resetting|link is slow)|nvme.*(timeout|abort|reset|error)|ext4-fs (error|warning)|btrfs (error|warning|critical)|xfs .*(error|corrupt)|journal (commit|abort)|remount(ing|ed)? read-only|device offlined|medium error|sense key|critical (medium|target)",
            kernel=True,
        ),
        journal_grep(
            "journal-usb-storage",
            "USB mass storage attach/detach",
            r"usb-storage|uas |sd \d+:\d+:\d+:\d+|attached scsi",
            kernel=True,
        ),
        cmd(
            "fsck-state",
            "Last fsck and mount counts for ext filesystems",
            [
                "sh",
                "-c",
                "for d in $(lsblk -rno PATH,FSTYPE | awk '$2 ~ /^ext/ {print $1}'); do echo \"## $d\"; tune2fs -l $d | grep -Ei 'state|mount count|last checked|errors'; done",
            ],
            privileged=True,
            optional=True,
        ),
        cmd(
            "dmsetup", "Device-mapper targets (LUKS, LVM)", ["dmsetup", "ls", "--tree"], privileged=True, optional=True
        ),
        cmd(
            "fstrim-timer",
            "fstrim timer state",
            ["systemctl", "--no-pager", "status", "fstrim.timer"],
            optional=True,
            ok_codes=(0, 3, 4),
        ),
    ],
)
