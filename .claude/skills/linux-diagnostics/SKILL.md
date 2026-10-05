---
name: linux-diagnostics
description: Collect and investigate Linux system diagnostics (kernel/driver errors, Bluetooth, NFS mounts and lag, unresponsive devices, firewall rules, failed services, storage, graphics, audio, power). Use when the user reports a Linux problem on this machine or hands you a linux-diagnostics bundle directory, or asks to "collect logs", "diagnose", "why is X not working".
---

# linux-diagnostics

`linux-diagnostics` is the CLI in this repository. It snapshots logs and state from many sources into one
bundle directory built for LLM reading, then you investigate the bundle with `search`, `Grep` and `Read`.
Never diagnose from memory when a bundle can be collected: collect first, read `summary.md`, then drill down.

## Commands

```sh
uv run linux-diagnostics [collect] [-o DIR] [-c cat1,cat2] [--since -2h] [--sudo] [--redact] [--archive]
uv run linux-diagnostics list -v                 # categories and every source
uv run linux-diagnostics search DIR 'regex' [-c category] [-C 2] [--case-sensitive]
uv run linux-diagnostics summary DIR [-w]        # re-run triage heuristics on an existing bundle
```

Outside this repo the same commands work as `uvx linux-diagnostics ...` or `linux-diagnostics ...` after
`uv tool install linux-diagnostics`.

Categories: `system kernel hardware services bluetooth nfs network firewall storage graphics audio power packages security logs`.

## Privilege

- Firewall rulesets, SMART, dmesg, full journals and some sysfs need root.
- Default (`--sudo auto`) uses sudo only if it works without a password. Otherwise the bundle still builds and
  the README lists the gaps under "Known gaps".
- `--sudo` (same as `--sudo always`) prompts for the password once, interactively. In an agent session that
  prompt cannot be answered, so either ask the user to run `uv run linux-diagnostics --sudo -o DIR` themselves
  (suggest `! uv run linux-diagnostics --sudo` in Claude Code) or proceed unprivileged and say what is missing.
- Never run collection with `--sudo` from a subagent; collect with `--sudo never` there.

## Workflow

1. Collect. Narrow with `-c` when the complaint is specific (Bluetooth: `-c bluetooth,hardware,kernel,services`;
   NFS lag: `-c nfs,network,kernel,system`; device not responding: `-c hardware,kernel,power,services`;
   firewall: `-c firewall,network`). Collect everything when the symptom is vague. Use `--since` to cover a
   period that spans reboots, e.g. `--since "2 days ago"`.
2. Read `DIR/summary.md`. It lists failed units, kernel taint, processes stuck in D state, NFS retransmission
   rate and pattern hits with `file:line` references. Treat hits as leads, not conclusions.
3. Read `DIR/README.md` "Known gaps" and the file table to know what was and was not captured.
4. Drill into category files. Each file starts with a 3-line header (`# linux-diagnostics | category/name |
   command: ... | status: ...`, description, `# ---`) and then raw output. Journal files use ISO timestamps,
   so correlate events across files by time.
5. Search across the bundle: `uv run linux-diagnostics search DIR 'pattern' -C 2` or `Grep` on the directory.
6. Report: symptom, evidence (file:line quotes), most likely cause, how to confirm, how to fix. Prefer
   reversible fixes first. Do not change the system without the user's approval.

## Where to look, by symptom

- Driver / device not working: `hardware/lspci.txt` and `hardware/lsusb-tree.txt` (is a driver bound?),
  `hardware/devices-unbound.txt`, `hardware/journal-driver-errors.txt`, `hardware/journal-firmware.txt`,
  `hardware/firmware-search.txt` (modules whose firmware blobs are absent), `kernel/modprobe-conf.txt`
  (blacklists), `kernel/tainted.txt`, `packages/*` (did an update precede the breakage?).
- Device stops responding / USB resets: `hardware/journal-usb.txt`, `kernel/dmesg-errors.txt`,
  `power/journal-suspend.txt` (broke after resume?), `power/wakeup-sources.txt`, `hardware/journal-pci-acpi.txt`.
- Bluetooth: `bluetooth/rfkill.txt` (blocked?), `bluetooth/bluetoothctl-show.txt` (Powered, Pairable),
  `bluetooth/journal-bluetooth-service.txt` (bluez), `bluetooth/journal-bluetooth-kernel.txt` (btusb, hci
  firmware, "command timeout"), `bluetooth/bluetooth-sys.txt` (which USB device/driver), audio profiles in
  `bluetooth/journal-user-bluetooth.txt` and `audio/*`.
- NFS hangs or lag: `nfs/journal-nfs-kernel.txt` ("server not responding" = network path; "stale file handle"
  = export changed), `nfs/nfsstat-client.txt` (retrans), `nfs/mountstats.txt` (per-op RTT and retransmits,
  `xprt:` line shows transport), `nfs/findmnt-network.txt` (hard/soft, timeo, vers), `system/ps-blocked.txt`
  (D-state processes), `network/journal-network-kernel.txt` (link flaps at the same time), `nfs/nfs-units.txt`.
- Firewall: `firewall/nft-ruleset.txt` or `firewall/iptables-save.txt`, `firewall/ufw-status.txt`,
  `firewall/journal-firewall-kernel.txt` (UFW BLOCK / nft log lines carry SRC, DST, DPT), `network/ss-listen.txt`
  (is the service listening at all?).
- Failed services / slow boot: `services/systemctl-failed.txt`, `services/journal-errors.txt`,
  `services/analyze-blame.txt`, `services/analyze-critical-chain.txt`, `services/journal-full.txt`.
- Freezes, OOM, crashes: `kernel/journal-hung-tasks.txt`, `kernel/journal-oom.txt`, `system/ps-mem.txt`,
  `services/coredumpctl*.txt`, `kernel/journal-segfaults.txt`.
- Storage: `storage/journal-io-errors.txt`, `storage/smartctl-*.txt`, `storage/lsblk.txt`, `storage/fsck-state.txt`.
- Graphics: `graphics/journal-gpu.txt`, `graphics/gpu-pci.txt`, `graphics/xorg-log.txt`, `graphics/journal-user-session.txt`.
- Network: `network/ip-addr.txt`, `network/ip-route.txt`, `network/resolvectl.txt`, `network/journal-networkmanager.txt`,
  `network/ethtool-stats-*.txt` (rx_errors, dropped), `network/iw-link-*.txt` (signal).

## Extending

Add a source: append a `cmd(...)`, `files(...)`, `journal(...)`, `journal_grep(...)` or `Dynamic(...)` entry to
the matching module in `src/linux_diagnostics/sources/`. Add a heuristic: append a `Check` to `CHECKS` in
`src/linux_diagnostics/triage.py`. Run `uv run pytest`, `uv run mypy`, `uv run ruff check .` afterwards.
