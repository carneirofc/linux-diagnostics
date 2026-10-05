"""Core data model: sources, execution context and results."""

from __future__ import annotations

import enum
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path


class Status(str, enum.Enum):
    """Outcome of collecting a single source."""

    OK = "ok"
    EMPTY = "empty"
    ERROR = "error"
    DENIED = "denied"
    MISSING = "missing"
    TIMEOUT = "timeout"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class Context:
    """Runtime parameters shared by every source during a collection run."""

    output_dir: Path
    since: str | None
    journal_lines: int
    timeout: float
    max_bytes: int
    is_root: bool
    sudo: tuple[str, ...]
    user_uid: int
    user_home: Path
    redact: bool = False

    @property
    def privileged(self) -> bool:
        """True when privileged commands can be executed (root or working sudo)."""
        return self.is_root or bool(self.sudo)

    def journal_range(self) -> list[str]:
        """journalctl arguments selecting the time window of this run."""
        if self.since:
            return ["--since", self.since]
        return ["-b", "0"]


ArgvFactory = Callable[[Context], "Sequence[str] | None"]


@dataclass(frozen=True)
class Command:
    """Run an external command and capture its output.

    ``argv`` may be a static argument vector or a factory that builds it from
    the :class:`Context` (returning ``None`` to skip the command).
    ``privileged`` means the command benefits from root (it is prefixed with
    sudo when available but still executed otherwise).
    ``optional`` marks tools that are commonly absent; a missing binary is then
    reported quietly instead of as a gap.
    ``ok_codes`` lists exit codes that do not indicate failure (``None`` accepts
    any exit code, useful for ad-hoc shell loops).
    """

    name: str
    description: str
    argv: Sequence[str] | ArgvFactory
    privileged: bool = False
    optional: bool = False
    timeout: float | None = None
    stdin: str | None = None
    ok_codes: tuple[int, ...] | None = (0,)

    def resolve(self, ctx: Context) -> list[str] | None:
        if callable(self.argv):
            resolved = self.argv(ctx)
            return None if resolved is None else list(resolved)
        return list(self.argv)


@dataclass(frozen=True)
class FileSource:
    """Copy one or more files (glob patterns, ``~`` expanded) into the bundle."""

    name: str
    description: str
    patterns: Sequence[str]
    privileged: bool = False
    optional: bool = False
    tail_lines: int | None = None


@dataclass(frozen=True)
class Dynamic:
    """A source that expands into other sources at runtime (e.g. per disk)."""

    name: str
    description: str
    expand: Callable[[Context], Sequence[Command | FileSource]]


Source = Command | FileSource | Dynamic


@dataclass(frozen=True)
class Category:
    """A named group of sources, written to its own sub-directory."""

    name: str
    description: str
    sources: Sequence[Source]


@dataclass
class Result:
    """What happened when a source was collected."""

    category: str
    name: str
    description: str
    kind: str
    origin: str
    status: Status
    path: str | None = None
    returncode: int | None = None
    duration: float = 0.0
    size: int = 0
    truncated: bool = False
    optional: bool = False
    note: str = ""
    stderr: str = ""
    extra: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status in (Status.OK, Status.EMPTY)
