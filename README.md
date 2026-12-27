# linux-diagnostics

![python: 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![dependencies: none](https://img.shields.io/badge/dependencies-none-brightgreen)
![Linux](https://img.shields.io/badge/Linux-FCC624?logo=linux&logoColor=white)

Collect Linux troubleshooting data into one directory that a human or an LLM can read and query.

![Terminal: the triage summary of a laptop lists a failed backup unit, a process stuck on NFS, a high retransmission rate, a missing firmware file and USB resets, each log hit with its file and line](docs/screenshots/summary.webp)

It gathers kernel messages, driver and firmware errors, Bluetooth state and logs, NFS/CIFS mounts and RPC statistics, network and firewall rules, systemd failures, storage health, graphics/audio/power logs and package history, then writes:

- one text file per source under a category directory (`kernel/dmesg.txt`, `bluetooth/journal-bluetooth-service.txt`, ...), each starting with a header that records the command, exit code and status;
- `summary.md`, a heuristic triage (failed units, kernel taint, stuck processes, OOM, hung tasks, NFS "server not responding", USB resets, firmware failures, firewall drops, GPU hangs, ...) with file:line references;
- `README.md`, an index of every file with description, source command, status and size;
- `manifest.json`, the same index as JSON.

No runtime dependencies: standard library only, Python 3.10+.

## Screenshots

| Collect | Search with context |
|---|---|
| ![Terminal: collecting the NFS category, one line per source with its status and size, then the totals and the archive name](docs/screenshots/collect.webp) | ![Terminal: searching the kernel files for a blocked task, each hit shown as file:line with the lines around it](docs/screenshots/search.webp) |

![Terminal: the files of a bundle, and the header of one of them with the command, status, exit code and collection time](docs/screenshots/bundle.webp)

This is real output of the tool; the machine and its data are invented. `python3 scripts/screenshots/capture.py` takes the pictures again: it runs the tool in a sandbox with fake system commands and needs bubblewrap, chromium and ImageMagick.

## Install / run

```sh
# one-off, no install
uvx linux-diagnostics

# install as a tool
uv tool install linux-diagnostics
linux-diagnostics

# from a checkout
uv run linux-diagnostics
```

`pipx install linux-diagnostics` and `pip install linux-diagnostics` work too.

## Usage

```sh
linux-diagnostics                       # collect everything for the current boot into ./linux-diagnostics-<host>-<timestamp>/
linux-diagnostics --sudo                # prompt for sudo once; unlocks firewall rules, SMART, full journals
linux-diagnostics -c bluetooth,kernel   # only some categories
linux-diagnostics --since -2h           # journal window instead of the whole boot
linux-diagnostics --redact --archive    # mask MACs/public IPs/serials/SSIDs/hostname and build a .tar.gz
linux-diagnostics list -v               # show categories and sources
linux-diagnostics search BUNDLE 'not responding|stale file handle' -C 2
linux-diagnostics summary BUNDLE        # re-run triage on an existing bundle
```

Running as root (or with `--sudo`) is recommended. Without it the tool still runs; sources that need root are marked `denied` and listed under "Known gaps" in the bundle README.

### Categories

| Category | What it covers |
|---|---|
| system | os-release, uname, CPU/memory/disk usage, processes (including D-state), sessions |
| kernel | dmesg, kernel journal, previous boot, hung tasks, OOM, modules, taint, sysctl |
| hardware | lspci/lsusb with drivers, udev db, firmware failures, probe errors, USB resets, sensors, input devices |
| services | failed units, unit list, timers, boot timing, coredumps, system and user journal |
| bluetooth | rfkill, bluetoothctl, bluez service log, btusb/hci kernel log, config |
| nfs | fstab, network mounts, nfsstat, /proc/self/mountstats, rpcbind, exports, autofs, mount unit logs |
| network | ip addr/route/neigh, sockets, DNS, NetworkManager/networkd/iwd logs, ethtool and iw per interface |
| firewall | nft ruleset, iptables-save, ufw, firewalld, kernel-logged drops, conntrack |
| storage | lsblk, mounts, SMART per disk, RAID/LVM/btrfs, I/O errors, schedulers |
| graphics | GPU driver kernel log, DRM connectors, Xorg logs, display manager and session errors |
| audio | ALSA cards, PipeWire/WirePlumber/PulseAudio state and logs |
| power | suspend/resume, thermal throttling, batteries, cpufreq, TLP |
| packages | package manager history, installed kernel/driver/firmware packages |
| security | SELinux/AppArmor denials, audit log, polkit, user groups |
| logs | classic /var/log files |

## Using the bundle with an LLM

Point the model at the bundle directory and tell it to start with `summary.md`, then `README.md`. Every file is plain UTF-8 text with a two-line header, so retrieval by path or by grep works without parsing. Journal output uses ISO timestamps for cross-file correlation.

This repository ships a Claude Code skill (`.claude/skills/linux-diagnostics`) and agents (`.claude/agents/`) that know how to collect a bundle and investigate it.

## Development

```sh
uv sync
uv run pytest
uv run mypy
uv run ruff check .
uv run python scripts/check_comments.py  # fails on new code comments
uv build        # wheel + sdist in dist/
```

Add a source by appending a `Command`, `FileSource` or `Dynamic` entry to the relevant module in `src/linux_diagnostics/sources/`; add a triage heuristic by appending a `Check` in `src/linux_diagnostics/triage.py`.

## License

MIT
