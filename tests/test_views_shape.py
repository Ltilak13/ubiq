"""Shared code has one home: the check wait, the adoption report, the arrow table, the candidate state and the query filters."""
from __future__ import annotations

import ast
import inspect
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import push_after_checks


def _defined(path: Path) -> set[str]:
    return {node.name for node in ast.walk(ast.parse(path.read_text()))
            if isinstance(node, (ast.FunctionDef, ast.ClassDef))}


def test_the_release_script_waits_for_checks_with_the_push_script_loop():
    """The release script keeps no copy of the ruleset reader or the check-run poll."""
    release = ROOT / "scripts/release_version.py"
    assert {"latest", "required_checks"} & _defined(release) == set()
    assert "check-runs" not in release.read_text()


def test_a_failed_check_names_the_failure_text_the_caller_gives(monkeypatch):
    runs = {"check_runs": [{"id": 1, "name": "quality", "app": {"id": 7}, "status": "completed",
                            "conclusion": "failure"}]}

    class Done:
        stdout = json.dumps(runs)

    monkeypatch.setenv("GH_REPO", "example/ubiq")
    monkeypatch.setattr(push_after_checks.subprocess, "run", lambda *args, **kwargs: Done())
    with pytest.raises(SystemExit, match="^Required checks failed on the release commit: quality \\(failure\\)$"):
        push_after_checks.wait_for_checks("abc", [("quality", 7)], 0, 0, "Required checks failed on the release commit")
    with pytest.raises(SystemExit, match="^Required checks failed: quality \\(failure\\)$"):
        push_after_checks.wait_for_checks("abc", [("quality", 7)], 0, 0)


def _adoption_repo(tmp_path: Path) -> Path:
    (tmp_path / "ubiq.yaml").write_text('glossary: ["glossary/*.md"]\ndocs: ["*.md"]\nadoption: {readme: README.md}\n')
    (tmp_path / "glossary").mkdir()
    (tmp_path / "glossary/word.md").write_text("---\nterm: word\n---\n")
    (tmp_path / "README.md").write_text("See [[word]].\n\n<!-- ubiq:adoption:start -->\n<!-- ubiq:adoption:end -->\n")
    (tmp_path / "results.json").write_text("{}")
    return tmp_path


def test_adoption_with_results_measures_the_repository_once(tmp_path, monkeypatch):
    from ubiq import adoption
    from ubiq.cli import main

    root = _adoption_repo(tmp_path)
    calls = []
    measure = adoption.measure
    monkeypatch.setattr(adoption, "measure", lambda *args, **kwargs: calls.append(1) or measure(*args, **kwargs))
    assert main(["adoption", "--root", str(root), "--results", str(root / "results.json"), "--write"]) == 0
    assert len(calls) == 1


def test_the_adoption_block_written_with_results_equals_the_one_written_without(tmp_path):
    from ubiq.cli import main

    root = _adoption_repo(tmp_path)
    assert main(["adoption", "--root", str(root), "--write"]) == 0
    plain = (root / "README.md").read_text()
    (root / "README.md").write_text("See [[word]].\n\n<!-- ubiq:adoption:start -->\n<!-- ubiq:adoption:end -->\n")
    assert main(["adoption", "--root", str(root), "--results", str(root / "results.json"), "--write"]) == 0
    assert (root / "README.md").read_text() == plain
    assert "| Feature | Status |" in plain


def test_the_arrow_of_each_edge_kind_is_written_in_one_table():
    """The map reader inverts the writer's table, and neither module spells an arrow label again."""
    from ubiq import record_maps, view_edits

    assert view_edits.RELATIONS == {label: (kind, backwards)
                                    for kind, (label, backwards) in record_maps.ARROWS.items()}
    source = (ROOT / "src/ubiq/view_edits.py").read_text()
    assert '"supported by"' not in source and '"implemented by"' not in source
    assert "edge.kind ==" not in inspect.getsource(record_maps.diagram)


def test_map_sync_reads_no_record_again_and_keeps_no_one_entry_tables():
    assert {"CARRIED", "_requires", "_record_data"} & _defined(ROOT / "src/ubiq/view_edits.py") == set()
    assert "CARRIED" not in (ROOT / "src/ubiq/view_edits.py").read_text()
    assert "load_data" not in (ROOT / "src/ubiq/view_edits.py").read_text()


def test_the_state_of_a_map_candidate_is_decided_once_on_the_candidate():
    """The commands read `Candidate.state` instead of testing the view, the blocks and the preset again."""
    from ubiq import cli, record_maps, view_edits

    assert not hasattr(record_maps.Candidate, "missing")
    assert isinstance(record_maps.Candidate.state, property)
    maps = inspect.getsource(cli.cmd_maps)
    assert "stale(" not in maps and "prospective" not in maps and ".missing" not in maps
    assert ".empty" not in inspect.getsource(view_edits)


def test_query_filters_travel_as_one_value_and_the_repository_query_lives_in_query():
    """`select`, `select_repositories` and `_follow` take one `Filters`, and `cli` reaches no private name of `query`."""
    from ubiq import cli, query

    for function in (query.select, query.select_repositories, query._follow, query._resolve):
        parameters = inspect.signature(function).parameters
        assert "filters" in parameters
        assert {"kind", "domain", "ident", "document", "direction", "relation"} & set(parameters) == set()
    assert not hasattr(cli, "_query_repositories")
    assert "query._" not in (ROOT / "src/ubiq/cli.py").read_text()
    assert query.Filters(relation="depends_on").direction == "outgoing"
