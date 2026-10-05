from __future__ import annotations

from pathlib import Path

import pytest

from linux_diagnostics.cli import main
from linux_diagnostics.sources import CATEGORIES, by_name


def test_list(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["list", "-v"]) == 0
    out = capsys.readouterr().out
    for cat in CATEGORIES:
        assert f"{cat.name}:" in out
    assert "bluetoothctl-show" in out


def test_source_names_unique() -> None:
    for cat in CATEGORIES:
        names = [s.name for s in cat.sources]
        assert len(names) == len(set(names)), cat.name
    assert len(by_name()) == len(CATEGORIES)


def test_collect_one_category_and_search(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "bundle"
    rc = main(["collect", "-o", str(out), "-c", "system", "--sudo", "never", "-q", "--timeout", "20"])
    assert rc == 0
    assert (out / "README.md").exists()
    assert (out / "manifest.json").exists()
    assert (out / "summary.md").exists()
    assert (out / "system" / "uname.txt").exists()
    capsys.readouterr()
    assert main(["search", str(out), "Linux", "-c", "system"]) == 0
    assert "system/uname.txt:" in capsys.readouterr().out


def test_unknown_category() -> None:
    with pytest.raises(SystemExit):
        main(["collect", "-c", "nope", "-o", "/nonexistent/dir"])
