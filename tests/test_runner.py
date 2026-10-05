from __future__ import annotations

from pathlib import Path

from linux_diagnostics.model import Category, Command, Context, Dynamic, FileSource, Status
from linux_diagnostics.runner import collect, run_command, run_file, truncate


def make_ctx(tmp_path: Path, **overrides: object) -> Context:
    base: dict[str, object] = {
        "output_dir": tmp_path / "bundle",
        "since": None,
        "journal_lines": 100,
        "timeout": 5.0,
        "max_bytes": 1024 * 1024,
        "is_root": False,
        "sudo": (),
        "user_uid": 1000,
        "user_home": tmp_path,
    }
    base.update(overrides)
    return Context(**base)  # type: ignore[arg-type]


def test_command_ok_writes_file_with_header(tmp_path: Path) -> None:
    ctx = make_ctx(tmp_path)
    result = run_command(Command("echo", "say hi", ["echo", "hello"]), "cat", ctx, lambda s: s)
    assert result.status is Status.OK
    assert result.returncode == 0
    assert result.path == "cat/echo.txt"
    text = (ctx.output_dir / "cat" / "echo.txt").read_text()
    assert text.startswith("# linux-diagnostics | cat/echo | command: echo hello | status: ok | exit: 0")
    assert text.rstrip().endswith("hello")


def test_command_missing_binary(tmp_path: Path) -> None:
    ctx = make_ctx(tmp_path)
    result = run_command(Command("nope", "", ["definitely-not-a-binary-xyz"]), "cat", ctx, lambda s: s)
    assert result.status is Status.MISSING
    assert result.path is None


def test_command_error_keeps_output_and_stderr(tmp_path: Path) -> None:
    ctx = make_ctx(tmp_path)
    src = Command("fail", "", ["sh", "-c", "echo out; echo err >&2; exit 3"])
    result = run_command(src, "cat", ctx, lambda s: s)
    assert result.status is Status.ERROR
    assert result.returncode == 3
    text = (ctx.output_dir / "cat" / "fail.txt").read_text()
    assert "out" in text and "# --- stderr ---" in text and "err" in text


def test_command_denied_detected(tmp_path: Path) -> None:
    ctx = make_ctx(tmp_path)
    src = Command("denied", "", ["sh", "-c", "echo 'Operation not permitted' >&2; exit 1"], privileged=True)
    result = run_command(src, "cat", ctx, lambda s: s)
    assert result.status is Status.DENIED


def test_command_timeout_keeps_partial(tmp_path: Path) -> None:
    ctx = make_ctx(tmp_path, timeout=0.5)
    src = Command("slow", "", ["sh", "-c", "echo partial; sleep 5"])
    result = run_command(src, "cat", ctx, lambda s: s)
    assert result.status is Status.TIMEOUT
    assert "partial" in (ctx.output_dir / "cat" / "slow.txt").read_text()


def test_command_factory_skip(tmp_path: Path) -> None:
    ctx = make_ctx(tmp_path)
    result = run_command(Command("skip", "", lambda _ctx: None), "cat", ctx, lambda s: s)
    assert result.status is Status.SKIPPED


def test_file_source_tail_and_glob(tmp_path: Path) -> None:
    (tmp_path / "a.log").write_text("\n".join(str(i) for i in range(10)) + "\n")
    (tmp_path / "b.log").write_text("bee\n")
    ctx = make_ctx(tmp_path)
    src = FileSource("logs", "", [str(tmp_path / "*.log")], tail_lines=3)
    result = run_file(src, "cat", ctx, lambda s: s)
    assert result.status is Status.OK
    text = (ctx.output_dir / "cat" / "logs.txt").read_text()
    assert "first 7 lines omitted" in text
    assert "7\n8\n9" in text
    assert "bee" in text


def test_file_source_missing(tmp_path: Path) -> None:
    ctx = make_ctx(tmp_path)
    result = run_file(FileSource("none", "", [str(tmp_path / "nothing-*")]), "cat", ctx, lambda s: s)
    assert result.status is Status.MISSING


def test_truncate_keeps_head_and_tail() -> None:
    text = "a" * 1000 + "b" * 1000
    out, truncated = truncate(text, 500)
    assert truncated
    assert out.startswith("a" * 100)
    assert out.endswith("b" * 100)
    assert "truncated 1500 bytes" in out


def test_collect_expands_dynamic_and_sorts(tmp_path: Path) -> None:
    ctx = make_ctx(tmp_path)
    cat = Category(
        "cat",
        "",
        [
            Command("z", "", ["echo", "z"]),
            Dynamic("dyn", "", lambda _ctx: [Command("a", "", ["echo", "a"]), Command("m", "", ["true"])]),
        ],
    )
    seen: list[str] = []
    results = collect([cat], ctx, workers=2, on_result=lambda r: seen.append(r.name))
    assert [r.name for r in results] == ["a", "m", "z"]
    assert sorted(seen) == ["a", "m", "z"]
    assert results[1].status is Status.EMPTY


def test_transform_applied_to_output(tmp_path: Path) -> None:
    ctx = make_ctx(tmp_path)
    run_command(Command("echo", "", ["echo", "secret"]), "cat", ctx, lambda s: s.replace("secret", "X"))
    assert "secret" not in (ctx.output_dir / "cat" / "echo.txt").read_text()
