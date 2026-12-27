#!/usr/bin/python3
"""Stand-in for every system tool inside the screenshot sandbox: answers from the invented machine's fixtures."""

import argparse
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

MACHINE = Path("/machine")
HOSTNAME = "demo-laptop"
WARNING = 4
PRIORITIES = {"err": 3, "warning": WARNING}


class Entry(NamedTuple):
    time: str
    priority: int
    identifier: str
    unit: str
    message: str


def journal_entries() -> list[Entry]:
    entries = []
    for line in (MACHINE / "journal.txt").read_text(encoding="utf-8").splitlines():
        time, priority, identifier, unit, message = line.split(" ", 4)
        entries.append(Entry(time, int(priority), identifier, unit, message))
    return entries


def transcript() -> dict[str, str]:
    sections = re.split(r"(?m)^\$ (.+)\n", (MACHINE / "commands.txt").read_text(encoding="utf-8"))
    return dict(zip(sections[1::2], sections[2::2], strict=True))


def journalctl(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("-k", dest="kernel", action="store_true")
    parser.add_argument("-p", dest="priority", choices=PRIORITIES)
    parser.add_argument("-g", dest="grep", default="")
    parser.add_argument("-u", dest="units", action="append", default=[])
    parser.add_argument("-b", dest="boot", default="0")
    options, rest = parser.parse_known_args(arguments)
    other_user = any(argument.startswith("_UID=") for argument in rest)
    entries = [
        entry
        for entry in journal_entries()
        if options.boot == "0"
        and not other_user
        and (not options.kernel or entry.identifier == "kernel")
        and (not options.priority or entry.priority <= PRIORITIES[options.priority])
        and (not options.units or entry.unit in options.units)
        and re.search(options.grep, entry.message, re.IGNORECASE)
    ]
    for entry in entries:
        print(f"{entry.time} {HOSTNAME} {entry.identifier}: {entry.message}")
    if not entries:
        print("-- No entries --")
    return 1 if options.grep and not entries else 0


def dmesg(arguments: list[str]) -> int:
    only_problems = any(argument.startswith("--level=") for argument in arguments)
    for entry in journal_entries():
        if entry.identifier == "kernel" and (not only_problems or entry.priority <= WARNING):
            stamp = datetime.strptime(entry.time, "%Y-%m-%dT%H:%M:%S%z").strftime("%a %b %e %H:%M:%S %Y")
            print(f"[{stamp}] {entry.message}")
    return 0


def main() -> int:
    tool, arguments = Path(sys.argv[0]).name, sys.argv[1:]
    if tool == "sudo":
        command = [argument for argument in arguments if argument not in ("-n", "-v")]
        if command:
            os.execvp(command[0], command)
        return 0
    recorded = transcript().get(" ".join([tool, *arguments]))
    if recorded is not None:
        print(recorded, end="")
        return 0
    if tool == "journalctl":
        return journalctl(arguments)
    if tool == "dmesg":
        return dmesg(arguments)
    return 0


if __name__ == "__main__":
    sys.exit(main())
