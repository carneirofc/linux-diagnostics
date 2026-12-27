"""Take the README screenshots: the real CLI, run in a sandbox on an invented machine.

Needs bwrap, chromium and ImageMagick. Usage: python3 scripts/screenshots/capture.py [--png DIR]
"""

import argparse
import fcntl
import html
import math
import os
import pty
import re
import struct
import subprocess
import sys
import tempfile
import termios
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
MACHINE = HERE / "machine"
FONT_PX = 18
LINE_PX = 26
CHAR_PX = FONT_PX * 0.6
REAL_TOOLS = ("sh", "awk", "basename", "cat", "env", "grep", "head", "ls", "python3", "sed", "sort", "tail", "tr")
FAKE_TOOLS = [
    "dmesg",
    "df",
    "findmnt",
    "free",
    "journalctl",
    "lsmod",
    "lspci",
    "lscpu",
    "lsusb",
    "mount",
    "nfsstat",
    "ps",
    "ss",
    "sudo",
    "swapon",
    "sysctl",
    "systemctl",
    "top",
    "udevadm",
    "uname",
    "uptime",
    "vmstat",
]
HOST_DATA = ("/usr/lib/firmware", "/usr/lib/modprobe.d", "/usr/lib/modules")
GREP_MATCH = re.compile(r"\x1b\[01;36m\x1b\[K(.*?)\x1b\[m\x1b\[K")
BUNDLE_COMMAND = "linux-diagnostics --sudo -q -c system,kernel,hardware,services,nfs -o demo-laptop"

PAGE = """<!doctype html><meta charset="utf-8"><style>
html,body{{margin:0;background:#0d1117}}
header{{height:44px;background:#161b22;border-bottom:1px solid #30363d;display:flex;align-items:center;gap:9px;
padding:0 20px;color:#8b949e;font:15px sans-serif}}
i{{width:13px;height:13px;border-radius:50%}} header span{{flex:1;text-align:center;margin-right:66px}}
pre{{margin:0;padding:20px 24px;width:{columns}ch;color:#e6edf3;white-space:pre-wrap;word-break:break-all;
font:{font}px/{line}px "JetBrains Mono","DejaVu Sans Mono",monospace;font-variant-ligatures:none}}
.prompt{{color:#3fb950;font-weight:700}} .typed{{color:#fff;font-weight:700}} .match{{color:#56d4dd;font-weight:700}}
</style><header><i style="background:#ff5f57"></i><i style="background:#febc2e"></i><i style="background:#28c840"></i>
<span>demo@demo-laptop: ~</span></header><pre>{body}</pre>"""


class Shot(NamedTuple):
    name: str
    columns: int
    commands: tuple[str, ...]


SHOTS = (
    Shot("summary", 116, ("linux-diagnostics summary demo-laptop | grep --color -E '^#.*|^- (`[^`]+`)?'",)),
    Shot("search", 116, ("linux-diagnostics search demo-laptop 'blocked for more' -c kernel -C 1",)),
    Shot("collect", 80, ("linux-diagnostics --sudo --archive -c nfs -o nfs-only",)),
    Shot("bundle", 116, ("ls demo-laptop demo-laptop/nfs", "head -n 7 demo-laptop/nfs/journal-nfs-kernel.txt")),
)


def sandbox(home: Path) -> list[str]:
    arguments = ["bwrap", "--unshare-all", "--die-with-parent", "--clearenv", "--hostname", "demo-laptop"]
    arguments += ["--uid", "1000", "--gid", "1000", "--ro-bind", "/usr/lib", "/usr/lib"]
    arguments += ["--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib", "/lib64"]
    for path in HOST_DATA:
        if Path(path).is_dir():
            arguments += ["--tmpfs", path]
    for tool in REAL_TOOLS:
        arguments += ["--ro-bind", f"/usr/bin/{tool}", f"/usr/bin/{tool}"]
    for tool in FAKE_TOOLS:
        arguments += ["--symlink", "/fake_tool.py", f"/usr/bin/{tool}"]
    for name in ("etc", "proc", "sys"):
        arguments += ["--ro-bind", str(MACHINE / name), f"/{name}"]
    arguments += ["--ro-bind", str(MACHINE), "/machine", "--ro-bind", str(REPO / "src"), "/src"]
    arguments += ["--ro-bind", str(HERE / "fake_tool.py"), "/fake_tool.py"]
    arguments += ["--ro-bind", str(HERE / "launcher.py"), "/usr/bin/linux-diagnostics"]
    arguments += ["--dev", "/dev", "--tmpfs", "/tmp", "--bind", str(home), "/home/demo", "--chdir", "/home/demo"]
    environment = {
        "HOME": "/home/demo",
        "PATH": "/usr/bin",
        "LANG": "C.UTF-8",
        "TZ": "UTC",
        "TERM": "xterm-256color",
        "GREP_COLORS": "mt=01;36",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    for name, value in environment.items():
        arguments += ["--setenv", name, value]
    return arguments


def run_in_terminal(home: Path, command: str, columns: int = 116) -> str:
    """Output of a command as a terminal of that many columns receives it."""
    ours, theirs = pty.openpty()
    fcntl.ioctl(theirs, termios.TIOCSWINSZ, struct.pack("HHHH", 50, columns, 0, 0))
    process = subprocess.Popen(
        [*sandbox(home), "sh", "-c", command], stdin=subprocess.DEVNULL, stdout=theirs, stderr=theirs
    )
    os.close(theirs)
    received = bytearray()
    while True:
        try:
            received += os.read(ours, 65536)
        except OSError:
            break
    os.close(ours)
    if process.wait() != 0:
        raise SystemExit(f"{command} failed:\n{received.decode()}")
    return received.decode().replace("\r\n", "\n")


def to_html(output: str) -> str:
    return GREP_MATCH.sub(r'<span class="match">\1</span>', html.escape(output))


def render(home: Path, shot: Shot, png: Path) -> None:
    body, plain = "", ""
    for command in shot.commands:
        output = run_in_terminal(home, command, shot.columns).rstrip("\n") + "\n"
        body += f'<span class="prompt">demo@demo-laptop:~$</span> <span class="typed">{html.escape(command)}</span>\n'
        body += to_html(output)
        plain += f"demo@demo-laptop:~$ {command}\n" + GREP_MATCH.sub(r"\1", output)
    if "\x1b" in plain:
        raise SystemExit(f"unsupported terminal escape sequence in {shot.name}")
    rows = sum(max(1, math.ceil(len(line) / shot.columns)) for line in plain.splitlines())
    page = home.parent / f"{shot.name}.html"
    page.write_text(PAGE.format(columns=shot.columns, font=FONT_PX, line=LINE_PX, body=body), encoding="utf-8")
    width, height = math.ceil(shot.columns * CHAR_PX) + 48, rows * LINE_PX + 40 + 45
    subprocess.run(
        [
            "chromium",
            "--headless",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            f"--user-data-dir={home.parent / 'browser'}",
            f"--window-size={width},{height}",
            f"--screenshot={png}",
            page.as_uri(),
        ],
        check=True,
        capture_output=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--png", type=Path, help="also keep the full-size PNG files in this directory")
    keep = parser.parse_args().png
    target = REPO / "docs" / "screenshots"
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        home = Path(scratch) / "home"
        home.mkdir()
        run_in_terminal(home, BUNDLE_COMMAND)
        pngs = (keep or Path(scratch)).resolve()
        pngs.mkdir(parents=True, exist_ok=True)
        for shot in SHOTS:
            png = pngs / f"{shot.name}.png"
            render(home, shot, png)
            webp = target / f"{shot.name}.webp"
            subprocess.run(["magick", str(png), "-strip", "-define", "webp:lossless=true", str(webp)], check=True)
            print(f"{webp.relative_to(REPO)}: {webp.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
