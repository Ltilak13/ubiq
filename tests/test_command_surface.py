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


SESSION = "---\nterm: session\n---\n\nA play session.\n"


def _vocabulary_repository(root):
    (root / "ubiq.yaml").write_text("glossary: ['glossary/*.md']\ndocs: ['*.md']\n")
    (root / "glossary").mkdir()
    (root / "glossary" / "session.md").write_text(SESSION)
    (root / "a.md").write_text("A [[session]] uses `line-item`.\n")
    (root / "b.md").write_text("Each session lists a `line-item`.\n")


def test_terms_refs_lists_every_use_of_a_term(tmp_path, capsys):
    _vocabulary_repository(tmp_path)
    assert main(["terms", "--refs", "session", "--root", str(tmp_path), "--json", "--kind", "wiki"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["query"] == "session"
    assert [(r["file"], r["policy"]) for r in out["references"]] == [("a.md", "wiki")]
    assert main(["terms", "--refs", "missing", "--root", str(tmp_path)]) == 1
    assert "no record defines 'missing'" in capsys.readouterr().err


def test_terms_candidates_lists_unrecorded_names(tmp_path, capsys):
    _vocabulary_repository(tmp_path)
    assert main(["terms", "--candidates", "--root", str(tmp_path), "--json", "--min-files", "2"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert (out["min_files"], [c["name"] for c in out["candidates"]]) == (2, ["line-item"])
    assert main(["terms", "--candidates", "--root", str(tmp_path)]) == 0
    assert capsys.readouterr().out.endswith("1 candidate\n")


@pytest.mark.parametrize("argv", [
    ["terms", "--json"], ["terms", "--kind", "wiki"], ["terms", "--min-files", "1"],
    ["terms", "--refs", "session", "--candidates"], ["terms", "--refs", "session", "--format", "context"],
    ["terms", "--candidates", "--ns", "core"],
])
def test_terms_rejects_options_of_another_mode(argv, tmp_path, capsys):
    _vocabulary_repository(tmp_path)
    assert main([*argv, "--root", str(tmp_path)]) == 2
    assert capsys.readouterr().err.startswith("error: ")


@pytest.mark.parametrize(("argv", "replacement"), [
    (["refs", "session", "--json"], "`ubiq terms --refs TERM`"),
    (["candidates", "--min-files", "1"], "`ubiq terms --candidates`"),
])
def test_refs_and_candidates_print_their_replacement_and_exit_2(argv, replacement, capsys):
    assert main(argv) == 2
    out = capsys.readouterr()
    assert out.out == ""
    assert replacement in out.err
    assert argv[0] not in _subcommands()


def _related_repository(root):
    from test_related import repo
    repo(root, {"a": ["introduced_in: v0.14.0"], "b": ["introduced_in: v0.14.0", "requires: [a]"]})


def test_graph_edge_lists_the_records_one_edge_away(tmp_path, capsys):
    _related_repository(tmp_path)
    assert main(["graph", "v0.14.0", "--edge", "introduced_in", "--root", str(tmp_path), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert (out["target"], out["relationship"]) == ("release:v0.14.0", "introduces")
    assert [r["record"] for r in out["related"]] == ["feature:a", "feature:b"]
    assert main(["graph", "b", "--edge", "requires", "--forward", "--root", str(tmp_path)]) == 0
    assert capsys.readouterr().out.startswith("feature:b requires:\n")


@pytest.mark.parametrize("argv", [
    ["graph", "--edge", "requires"], ["graph", "b", "--forward"],
    ["graph", "b", "--edge", "requires", "--callers"], ["graph", "b", "--edge", "requires", "--kind", "invoke"],
    ["graph", "b", "--edge", "requires", "--depth", "1"], ["graph", "b", "--edge", "requires", "--format", "mermaid"],
])
def test_graph_edge_rejects_options_of_the_edge_graph(argv, tmp_path, capsys):
    _related_repository(tmp_path)
    assert main([*argv, "--root", str(tmp_path)]) == 2
    assert capsys.readouterr().err.startswith("error: ")


def test_related_prints_its_replacement_and_exits_2(capsys):
    assert main(["related", "b", "--edge", "requires", "--forward"]) == 2
    out = capsys.readouterr()
    assert out.out == ""
    assert "`ubiq graph TARGET --edge EDGE`" in out.err
    assert "related" not in _subcommands()


def test_a_stale_related_view_names_the_graph_command(tmp_path, capsys):
    from test_related import VIEW, repo
    repo(tmp_path, {"a": ["introduced_in: v0.14.0"]},
         notes=VIEW.format(target="v0.14.0", edge="introduced_in", body="stale"))
    assert main(["check", "--root", str(tmp_path), "--json"]) == 0
    w013 = [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] == "W013"]
    assert len(w013) == 1 and "`ubiq graph v0.14.0 --edge introduced_in`" in w013[0]["message"]
