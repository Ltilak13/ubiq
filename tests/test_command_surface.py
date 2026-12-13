"""The command names that decision 0024 fixes: each removed name points at its replacement."""
import argparse
import json

import pytest

from ubiq import plan
from ubiq.cli import COMMAND_GROUPS, main, parser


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
