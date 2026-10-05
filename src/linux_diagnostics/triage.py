"""Heuristic scan of a collected bundle, producing summary.md for quick triage."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

_TS_JOURNAL = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d{4} \S+ (?:\S+?(?:\[\d+\])?: )?")
_TS_DMESG = re.compile(r"^\[[^\]]*\]\s*")
_PID = re.compile(r"\[\d+\]")
_HEX = re.compile(r"0x[0-9a-fA-F]+")
_NUM = re.compile(r"\b\d+\b")

TAINT_FLAGS: tuple[tuple[int, str], ...] = (
    (0, "proprietary module loaded (P)"),
    (1, "module force-loaded (F)"),
    (2, "kernel running on out-of-spec system (S)"),
    (3, "module force-unloaded (R)"),
    (4, "machine check exception occurred (M)"),
    (5, "bad page referenced / unexpected page flags (B)"),
    (6, "taint requested by userspace (U)"),
    (7, "kernel died recently: OOPS or BUG (D)"),
    (8, "ACPI table overridden (A)"),
    (9, "kernel issued a warning: WARN_ON (W)"),
    (10, "staging driver loaded (C)"),
    (11, "workaround for platform firmware bug (I)"),
    (12, "out-of-tree module loaded (O)"),
    (13, "unsigned module loaded (E)"),
    (14, "soft lockup occurred (L)"),
    (15, "kernel live patched (K)"),
    (16, "auxiliary taint (X)"),
    (17, "kernel built with struct randomization plugin (T)"),
    (18, "in-kernel test has been run (N)"),
)


@dataclass(frozen=True)
class Check:
    """A named regex applied to a set of bundle files."""

    key: str
    title: str
    files: tuple[str, ...]
    pattern: str
    hint: str


CHECKS: tuple[Check, ...] = (
    Check(
        "oom",
        "Out-of-memory kills",
        ("kernel/dmesg*.txt", "kernel/journal-*.txt", "services/journal-errors.txt"),
        r"out of memory|oom-killer|oom_reaper|killed process",
        "Check system/ps-mem and system/meminfo; look for the process named in the OOM report.",
    ),
    Check(
        "hung",
        "Hung tasks / lockups / RCU stalls",
        ("kernel/dmesg*.txt", "kernel/journal-*.txt"),
        r"hung_task|blocked for more than \d+ seconds|soft lockup|hard lockup|rcu_\w+ .*stall",
        "A task stuck in D state usually points at storage or NFS; see system/ps-blocked and nfs/.",
    ),
    Check(
        "oops",
        "Kernel oops / BUG / WARN",
        ("kernel/dmesg*.txt", "kernel/journal-*.txt"),
        r"\bBUG:|\bOops\b|kernel panic|WARNING: CPU:|general protection fault|unable to handle kernel",
        "Kernel bug; read the call trace in kernel/dmesg near the match.",
    ),
    Check(
        "firmware",
        "Firmware load failures",
        ("hardware/journal-firmware.txt", "kernel/dmesg-errors.txt", "hardware/firmware-search.txt"),
        r"failed to load|firmware.*(fail|error|not found|missing)|direct firmware load .* failed|MISSING",
        "Install the firmware package providing the blob, then reboot or reload the module.",
    ),
    Check(
        "driver",
        "Driver probe failures",
        ("hardware/journal-driver-errors.txt", "kernel/dmesg-errors.txt"),
        r"probe .*failed|failed with error -?\d+|error -\d+|deferred probe pending|unknown symbol|disagrees about version|init failed",
        "Match the device in hardware/lspci or hardware/lsusb; check kernel/modprobe-conf for blacklists.",
    ),
    Check(
        "usb",
        "USB enumeration problems and resets",
        ("hardware/journal-usb.txt", "kernel/dmesg-errors.txt"),
        r"device descriptor read/\w+, error|not accepting address|unable to enumerate|reset (high|full|low|super)-speed|device not responding|port \d+ disabled by hub|over-current",
        "Repeated resets indicate a bad cable/port, power issue or a driver bug; see hardware/lsusb-tree.",
    ),
    Check(
        "bluetooth",
        "Bluetooth errors",
        ("bluetooth/journal-*.txt", "bluetooth/bluetoothctl-*.txt", "bluetooth/hciconfig.txt", "bluetooth/btmgmt.txt"),
        r"hci\d+: .*\b(failed|error|timeout|timed out|unknown|invalid|urb|not supported|hardware error|command disallowed|reset)\b|failed to (load|set|start|connect|pair|open|read|register)|\btimed out\b|\btimeout\b|not available|no such device|br-connection|profile .* failed|\berror\b|refused|unable to",
        "Compare bluetooth/bluetoothctl-show (Powered) with bluetooth/rfkill; firmware/btusb errors are in bluetooth/journal-bluetooth-kernel.",
    ),
    Check(
        "nfs",
        "NFS / RPC problems",
        ("nfs/journal-*.txt", "nfs/nfs-services.txt", "kernel/dmesg-errors.txt"),
        r"server .* not responding|still trying|stale file handle|rpc: .*(timed out|unreachable|refused|error)|nfs: .*(error|failed|timeout)|lockd: .*(failed|error|server not responding)|can't (connect|bind)|mount\.nfs: .*(failed|timed out|refused|denied)",
        "'server not responding' = network path/latency; 'stale file handle' = export changed; check retransmissions in nfs/nfsstat-client and nfs/mountstats.",
    ),
    Check(
        "mounts",
        "Mount unit failures",
        ("nfs/journal-mounts.txt", "services/journal-errors.txt"),
        r"(failed to mount|mount process exited|mount: .*failed|dependency failed for .*mount|timed out waiting for device)",
        "A failing fstab entry can delay or block boot; consider nofail/x-systemd.automount options.",
    ),
    Check(
        "storage",
        "Storage I/O errors",
        ("storage/journal-io-errors.txt", "kernel/dmesg-errors.txt"),
        r"i/o error|blk_update_request|hard resetting link|link is slow to respond|medium error|ext4-fs error|btrfs (error|critical)|xfs .*(error|corrupt)|remount(ing|ed)? read-only|nvme.*(timeout|abort|reset)",
        "Check storage/smartctl-* for reallocated/pending sectors and storage/lsblk for the affected device.",
    ),
    Check(
        "smart",
        "SMART health warnings",
        ("storage/smartctl-*.txt",),
        r"SMART overall-health self-assessment test result: FAILED|Reallocated_Sector_Ct\s+.*\s[1-9]\d*$|Current_Pending_Sector\s+.*\s[1-9]\d*$|Offline_Uncorrectable\s+.*\s[1-9]\d*$|Media and Data Integrity Errors:\s+[1-9]|critical warning:\s+0x0[1-9a-f]",
        "Back up the disk; non-zero pending/reallocated sectors predict failure.",
    ),
    Check(
        "network",
        "Network link flaps and driver errors",
        ("network/journal-network-kernel.txt", "kernel/dmesg-errors.txt"),
        r"(?<!sata )link (is )?down|carrier lost|nic link is down|tx (timeout|hang)|reset adapter|firmware (crash|error)|microcode (sw )?error|(wlan|wlp)\S*: .*(deauth|disconnect|failed|timeout)",
        "Correlate timestamps with NFS/SSH stalls; see network/ethtool-stats-* for error counters.",
    ),
    Check(
        "dns",
        "DNS resolution failures",
        ("network/journal-*.txt", "services/journal-errors.txt"),
        r"temporary failure in name resolution|dns (failure|timeout|server .* failed)|resolution failed|could not resolve (host|hostname|address|name)|servfail",
        "Check network/resolv-conf and network/resolvectl.",
    ),
    Check(
        "firewall",
        "Firewall blocks logged",
        ("firewall/journal-firewall-kernel.txt",),
        r"ufw block|_drop|_reject|final_reject|filter_in",
        "Count which destination ports (DPT=) are being dropped; match against firewall/nft-ruleset or ufw-status.",
    ),
    Check(
        "gpu",
        "GPU hangs / resets",
        ("graphics/journal-gpu.txt", "kernel/dmesg-errors.txt"),
        r"gpu (hang|reset|fault|crash)|ring .* timeout|\*ERROR\*|flip_done timed out|atomic.*failed|nvrm: xid|amdgpu: .*(failed|error)|i915.*(hang|reset|error)",
        "Try a newer/older Mesa or kernel; see graphics/gpu-modules for the driver in use.",
    ),
    Check(
        "thermal",
        "Thermal throttling",
        ("power/journal-thermal.txt", "kernel/dmesg-errors.txt"),
        r"throttl|critical temperature|core temperature above threshold|power limit notification",
        "See hardware/sensors; clean fans or check power-profile.",
    ),
    Check(
        "suspend",
        "Suspend/resume failures",
        ("power/journal-suspend.txt",),
        r"failed to (suspend|resume|freeze|thaw)|pm: .*(failed|error|aborted)|freezing of tasks failed|device .* failed to suspend",
        "The driver named in 'failed to suspend' is the usual culprit; unload or blacklist it to confirm.",
    ),
    Check(
        "segfault",
        "Application crashes",
        ("kernel/journal-segfaults.txt", "services/coredumpctl.txt", "services/journal-errors.txt"),
        r"segfault at|general protection|dumped core|core dump|traps: .* trap",
        "See services/coredumpctl-last for the backtrace of the most recent crash.",
    ),
    Check(
        "mac",
        "SELinux/AppArmor denials",
        ("security/journal-mac-denials.txt", "security/audit-log.txt"),
        r"avc:  denied|apparmor=\"denied\"",
        "A denial can look like a device/daemon 'not responding'; check the profile named in the message.",
    ),
    Check(
        "audio",
        "Audio stack errors",
        ("audio/journal-*.txt", "audio/pw-services.txt"),
        r"error|failed|timeout|xrun|underrun|no such device|not available|refused",
        "Check that the user daemons in audio/pw-services are running and the card appears in audio/asound-cards.",
    ),
    Check(
        "systemd",
        "systemd unit failures in journal",
        ("services/journal-errors.txt",),
        r"failed with result|failed to start|start request repeated too quickly|dependency failed|timed out",
        "See services/systemctl-failed and `journalctl -u <unit>` in services/journal-full.",
    ),
)


def normalize(line: str) -> str:
    """Strip timestamps, pids and numbers so repeated messages collapse."""
    line = _TS_JOURNAL.sub("", line)
    line = _TS_DMESG.sub("", line)
    line = _PID.sub("[]", line)
    line = _HEX.sub("0x?", line)
    line = _NUM.sub("#", line)
    return line.strip()


def _iter_lines(bundle: Path, patterns: tuple[str, ...]) -> list[tuple[str, int, str]]:
    seen: set[Path] = set()
    out: list[tuple[str, int, str]] = []
    for pattern in patterns:
        for path in sorted(bundle.glob(pattern)):
            if path in seen or not path.is_file():
                continue
            seen.add(path)
            rel = path.relative_to(bundle).as_posix()
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            lines = text.splitlines()
            start = 3 if lines[:1] and lines[0].startswith("# linux-diagnostics") else 0
            for n, line in enumerate(lines[start:], start + 1):
                if line.startswith("# ---") or line.startswith("# === "):
                    continue
                out.append((rel, n, line))
    return out


@dataclass
class CheckResult:
    check: Check
    count: int
    samples: list[tuple[str, int, str, int]]  # file, line, text, occurrences

    @property
    def found(self) -> bool:
        return self.count > 0


def run_check(bundle: Path, check: Check, max_samples: int = 8) -> CheckResult:
    regex = re.compile(check.pattern, re.IGNORECASE)
    counter: Counter[str] = Counter()
    first: dict[str, tuple[str, int, str]] = {}
    for rel, n, line in _iter_lines(bundle, check.files):
        if not regex.search(line):
            continue
        key = normalize(line)
        counter[key] += 1
        first.setdefault(key, (rel, n, line.strip()))
    samples = [(*first[key], c) for key, c in counter.most_common(max_samples)]
    return CheckResult(check, sum(counter.values()), samples)


def failed_units(bundle: Path) -> list[str]:
    path = bundle / "services" / "systemctl-failed.txt"
    if not path.exists():
        return []
    regex = re.compile(
        r"^\s*[●*x✗]?\s*(\S+\.(?:service|mount|automount|timer|socket|target|device|path|swap|slice))\s+loaded\s+failed"
    )
    return [
        m.group(1)
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
        if (m := regex.match(line))
    ]


def taint(bundle: Path) -> list[str]:
    path = bundle / "kernel" / "tainted.txt"
    if not path.exists():
        return []
    body = [
        ln for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln and not ln.startswith("#")
    ]
    try:
        value = int(body[-1].strip())
    except (IndexError, ValueError):
        return []
    return [desc for bit, desc in TAINT_FLAGS if value & (1 << bit)]


def nfs_retrans(bundle: Path) -> str | None:
    path = bundle / "nfs" / "nfsstat-client.txt"
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"calls\s+retrans\s+authrefrsh\s*\n\s*(\d+)\s+(\d+)\s+(\d+)", text)
    if not match:
        return None
    calls, retrans = int(match.group(1)), int(match.group(2))
    if calls == 0:
        return None
    pct = 100.0 * retrans / calls
    return f"{retrans} retransmissions out of {calls} RPC calls ({pct:.2f}%)" + (
        " - HIGH, network path to the NFS server is lossy or the server is overloaded" if pct > 0.5 else ""
    )


def blocked_processes(bundle: Path) -> list[str]:
    path = bundle / "system" / "ps-blocked.txt"
    if not path.exists():
        return []
    lines = [
        ln for ln in path.read_text(encoding="utf-8", errors="replace").splitlines() if ln and not ln.startswith("#")
    ]
    return lines[1:] if len(lines) > 1 else []


def render_summary(bundle: Path) -> str:
    """Build summary.md content for an existing bundle directory."""
    results = [run_check(bundle, c) for c in CHECKS]
    lines: list[str] = [
        "# Triage summary",
        "",
        "Automatically generated heuristics. A hit is a lead, not a verdict; follow the file references.",
        "",
    ]

    units = failed_units(bundle)
    lines.append("## Failed systemd units")
    lines.extend([f"- `{u}`" for u in units] or ["- none"])
    lines.append("")

    flags = taint(bundle)
    lines.append("## Kernel taint")
    lines.extend([f"- {f}" for f in flags] or ["- not tainted (or unknown)"])
    lines.append("")

    stuck = blocked_processes(bundle)
    lines.append("## Processes in uninterruptible sleep (D state)")
    lines.extend([f"- `{p.strip()}`" for p in stuck[:15]] or ["- none at collection time"])
    lines.append("")

    retrans = nfs_retrans(bundle)
    if retrans:
        lines.extend(["## NFS client retransmissions", f"- {retrans}", ""])

    lines.append("## Pattern checks")
    lines.append("")
    lines.append("| Check | Hits | Where to look |")
    lines.append("|---|---:|---|")
    for r in results:
        where = ", ".join(sorted({s[0] for s in r.samples})) or ", ".join(r.check.files)
        lines.append(f"| {r.check.title} | {r.count} | {where} |")
    lines.append("")

    for r in results:
        if not r.found:
            continue
        lines.append(f"### {r.check.title} ({r.count} hits)")
        lines.append("")
        lines.append(f"Hint: {r.check.hint}")
        lines.append("")
        for rel, n, text, occurrences in r.samples:
            snippet = text if len(text) <= 300 else text[:300] + "..."
            lines.append(f"- `{rel}:{n}` x{occurrences}: `{snippet.replace('`', chr(39))}`")
        lines.append("")
    return "\n".join(lines) + "\n"
