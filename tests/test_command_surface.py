"""The command names that decision 0024 fixes: each removed name points at its replacement."""
import argparse
import json
from pathlib import Path

import pytest

from ubiq import plan
from ubiq.cli import COMMAND_GROUPS, main, parser
from ubiq.config import load_config
from ubiq.index import Index

ROOT = Path(__file__).resolve().parents[1]


def _subcommands() -> dict:
    return next(a for a in parser()._actions if isinstance(a, argparse._SubParsersAction)).choices


def _removed(capsys, *argv):
    """The exit code, stdout and stderr of a removed name."""
    code = main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def test_adoption_plan_prints_what_plan_printed(capsys):
    expected = argparse.Namespace(root=".", json=True, next=True, used=["query"], features=None)
    assert plan.cmd_plan(expected) == 0
    before = capsys.readouterr().out
    assert main(["adoption", "--plan", "--next", "--used", "query", "--json"]) == 0
    assert capsys.readouterr().out == before
    assert "features" in json.loads(before)


def test_adoption_plan_options_need_plan(capsys):
    for option in (["--next"], ["--used", "query"], ["--features", "."]):
        assert main(["adoption", *option]) == 2
        assert "--plan" in capsys.readouterr().err


def test_ubiq_plan_prints_its_replacement_and_exits_2(capsys):
    code, out, err = _removed(capsys, "plan", "--next", "--json")
    assert (code, out) == (2, "")
    assert "`ubiq adoption --plan`" in err
    assert "plan" not in _subcommands()
    assert all("plan" not in names for names in COMMAND_GROUPS.values())


@pytest.mark.parametrize("argv", [["plan", "--help"], ["plan", "--no-such-option"]])
def test_a_removed_name_runs_nothing_whatever_its_options(argv, capsys):
    code, out, err = _removed(capsys, *argv)
    assert (code, out) == (2, "")
    assert "adoption --plan" in err


ORDER = """---
term: order
states: [draft, done]
transitions:
  - {from: draft, to: done, on: ship}
---

# Order
"""


def _state_repository(root):
    (root / "ubiq.yaml").write_text(
        "docs: [machines/*.md]\nglossary:\n  - {glob: 'machines/*.md', ns: machine}\n")
    (root / "machines").mkdir()
    (root / "machines" / "order.md").write_text(ORDER)


def test_diagram_state_prints_the_state_diagram_of_a_record(tmp_path, capsys):
    from ubiq.state_diagram import render
    _state_repository(tmp_path)
    assert main(["diagram", "state", "order", "--root", str(tmp_path)]) == 0
    expected = render(tmp_path / "machines" / "order.md", "machine:order", Index(load_config(tmp_path)))
    assert capsys.readouterr().out == "\n".join(expected) + "\n"


@pytest.mark.repo
@pytest.mark.parametrize("fmt", ["mermaid", "table"])
def test_diagram_schema_prints_the_bound_schemas(fmt, capsys):
    from ubiq.schema_diagram import render, render_tables
    index = Index(load_config(ROOT))
    assert main(["diagram", "schema", "--root", str(ROOT), "--format", fmt]) == 0
    expected = render_tables(index) if fmt == "table" else render(index)
    assert capsys.readouterr().out == "\n".join(expected) + "\n"


@pytest.mark.parametrize(("argv", "replacement"), [
    (["state-diagram", "order"], "`ubiq diagram state TARGET`"),
    (["schema-diagram", "--format", "table"], "`ubiq diagram schema`"),
])
def test_the_two_diagram_names_print_their_replacement_and_exit_2(argv, replacement, capsys):
    assert main(argv) == 2
    out = capsys.readouterr()
    assert out.out == ""
    assert replacement in out.err
    assert argv[0] not in _subcommands()
    assert "diagram" in COMMAND_GROUPS["Explore records"]
