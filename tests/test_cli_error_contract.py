"""Errors follow one contract: text on stderr, JSON on stdout; `next` never fails, `sync` exits 2."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from ubiq.cli import main


def bad_config(tmp_path: Path) -> Path:
    (tmp_path / "ubiq.yaml").write_text("docs: [unclosed\n  - : x", encoding="utf-8")
    return tmp_path


def test_next_exits_zero_on_invalid_config(tmp_path, capsys):
    assert main(["next", "--root", str(bad_config(tmp_path))]) == 0
    out = capsys.readouterr()
    assert out.out == ""
    assert "cannot read the plans" in out.err


def test_sync_github_invalid_config_is_exit_2_on_stderr(tmp_path, capsys):
    assert main(["sync", "github", "--root", str(bad_config(tmp_path))]) == 2
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.startswith("error: ")


@pytest.mark.parametrize("argv", [
    ["related", "no-such-record", "--edge", "refs"],
    ["graph", "no-such-record"],
    ["diagram", "state", "no-such-record"],
])
def test_text_errors_of_each_command_go_to_stderr(tmp_path, capsys, argv):
    (tmp_path / "ubiq.yaml").write_text("docs: [docs]\n", encoding="utf-8")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "a.md").write_text("# A\n", encoding="utf-8")
    assert main([*argv, "--root", str(tmp_path)]) == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.startswith("error: ")


def test_adoption_plan_error_goes_to_stderr(tmp_path, capsys):
    assert main(["adoption", "--plan", "--used", "no-such-feature"]) == 1
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err.startswith("error: ")
    assert main(["adoption", "--plan", "--used", "no-such-feature", "--json"]) == 1
    assert "error" in json.loads(capsys.readouterr().out)
