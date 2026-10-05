from __future__ import annotations

from pathlib import Path

from linux_diagnostics.search import format_hit, search
from linux_diagnostics.triage import CHECKS, failed_units, normalize, render_summary, run_check, taint


def make_bundle(tmp_path: Path) -> Path:
    b = tmp_path / "bundle"
    (b / "kernel").mkdir(parents=True)
    (b / "services").mkdir()
    (b / "nfs").mkdir()
    (b / "kernel" / "dmesg-errors.txt").write_text(
        "# linux-diagnostics | kernel/dmesg-errors | command: dmesg | status: ok\n# desc\n# ---\n"
        "[Mon Jan  1 10:00:00 2024] Out of memory: Killed process 1234 (firefox)\n"
        "[Mon Jan  1 10:00:01 2024] Out of memory: Killed process 1235 (firefox)\n"
        "[Mon Jan  1 10:00:02 2024] nfs: server nas not responding, still trying\n"
    )
    (b / "kernel" / "tainted.txt").write_text("# linux-diagnostics | kernel/tainted\n# desc\n# ---\n8193\n")
    (b / "services" / "systemctl-failed.txt").write_text(
        "# linux-diagnostics | services/systemctl-failed\n# desc\n# ---\n  UNIT              LOAD   ACTIVE SUB    DESCRIPTION\n"
        "● bluetooth.service loaded failed failed Bluetooth service\n"
        "* nfs-client.target loaded failed failed NFS client\n"
    )
    (b / "nfs" / "nfsstat-client.txt").write_text(
        "# linux-diagnostics | nfs/nfsstat-client\n# desc\n# ---\nClient rpc stats:\ncalls      retrans    authrefrsh\n1000       50         1000\n"
    )
    return b


def test_normalize_collapses_variants() -> None:
    a = normalize("2024-01-01T10:00:00+0000 host kernel: Killed process 1234 (x) at 0xdead")
    b = normalize("[Mon Jan  1 10:00:01 2024] Killed process 99 (x) at 0xbeef")
    assert a == b


def test_checks_and_sections(tmp_path: Path) -> None:
    b = make_bundle(tmp_path)
    oom = next(c for c in CHECKS if c.key == "oom")
    res = run_check(b, oom)
    assert res.count == 2
    assert len(res.samples) == 1 and res.samples[0][3] == 2
    assert failed_units(b) == ["bluetooth.service", "nfs-client.target"]
    assert "proprietary module loaded (P)" in taint(b)
    assert "unsigned module loaded (E)" in taint(b)
    summary = render_summary(b)
    assert "`bluetooth.service`" in summary
    assert "Out-of-memory kills | 2" in summary
    assert "50 retransmissions out of 1000" in summary and "HIGH" in summary
    assert "kernel/dmesg-errors.txt:4" in summary


def test_search_with_context(tmp_path: Path) -> None:
    b = make_bundle(tmp_path)
    hits = list(search(b, r"not responding", context=1, category="kernel"))
    assert len(hits) == 1
    assert hits[0].path == "kernel/dmesg-errors.txt" and hits[0].line == 6
    text = format_hit(hits[0])
    assert "kernel/dmesg-errors.txt:6:" in text and "kernel/dmesg-errors.txt-5-" in text
    assert list(search(b, "not responding", category="services")) == []
