"""An index carries its configuration, and one assessment of its schemas keeps every scan error."""
import ast
import errno
import inspect
import json
import os
from pathlib import Path

import pytest

from ubiq import schemas
from ubiq.cli import main


def test_check_reports_an_unscannable_schema_pattern_beside_the_other_diagnostics(tmp_path, monkeypatch, capsys):
    (tmp_path / "glossary").mkdir()
    (tmp_path / "glossary/session.md").write_text("---\nterm: session\n---\n\nA period.\n")
    (tmp_path / "doc.md").write_text("A [[session]] and a [[missing]].\n")
    data = tmp_path / "data"
    data.mkdir()
    (data / "a.md").write_text("---\nx: 1\n---\n")
    (tmp_path / "schema.json").write_text("{}")
    (tmp_path / "ubiq.yaml").write_text(json.dumps({
        "glossary": ["glossary/*.md"], "docs": ["doc.md"],
        "schemas": [{"schema": "schema.json", "files": ["data/**/*.md"]}]}))
    scandir = os.scandir

    def denied(path):
        if Path(path) == data:
            raise PermissionError(errno.EACCES, "Permission denied", str(path))
        return scandir(path)

    monkeypatch.setattr(os, "scandir", denied)
    status = main(["check", "--root", str(tmp_path), "--json"])
    result = json.loads(capsys.readouterr().out)
    assert status == 1
    assert [(d["code"], d["file"]) for d in result["diagnostics"]] == [("E002", "doc.md"), ("E005", "data")]
    assert result["diagnostics"][1]["message"].startswith(
        "cannot scan schema pattern data/**/*.md: [Errno 13] Permission denied")


SRC = Path(__file__).resolve().parents[1] / "src/ubiq"

# Functions that take an index beside a configuration or root on purpose.
BOTH_ON_PURPOSE = {
    # Entry points: they load the configuration and create the index when the caller has none.
    ("build.py", "build"), ("build.py", "check"),
    # `config` is the new ubiq.yaml mapping that init fills in, not the index's configuration.
    ("discovery.py", "init_assets"),
    # `cfg` holds this repository's edge settings; `layout` gives each target its own repository's.
    ("graph.py", "_blocked_invokes"),
}

# Functions that keep a configuration or root beside the index only because a cited test calls
# them that way, and `cited-test-edits` cannot yet accept a change to that call without renaming
# the test. Plan step `index-carries-config-cited` of docs/plans/simplification-2.md takes the
# index alone in each and deletes this set.
HELD_BACK = {
    ("adoption.py", "criterion_inventory"),
    ("coverage.py", "measure"),
    ("files.py", "close_docs"),
    ("proof.py", "defined"), ("proof.py", "_formal"), ("proof.py", "_locate"),
    ("proof.py", "source"), ("proof.py", "diagnostics"),
    ("record_maps.py", "select_goal"),
    ("records.py", "assemble_glossary"),
    ("scan.py", "file_link_targets"),  # `close_docs` passes it `root` and `agent_imports`
    ("schemas.py", "load_schema"), ("schemas.py", "read"),  # `read` is `RecordFile.read`
    ("support_check.py", "check_support"),
    ("symbols.py", "load_symbols"),
    ("sync.py", "tracked_records"), ("sync.py", "desired_from_config"),
    ("sync.py", "tracked_kinds_and_records"),
}

# Functions that build an index of their own when the caller passes none: the held-back ones
# whose cited tests pass a configuration alone.
FALLBACK = {
    ("coverage.py", "measure"),
    ("sync.py", "tracked_records"), ("sync.py", "desired_from_config"),
    ("sync.py", "tracked_kinds_and_records"),
    ("build.py", "build"),
}


def _parameters(function: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    arguments = function.args
    return {a.arg for a in [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]}


@pytest.mark.repo
def test_no_function_takes_a_configuration_or_root_beside_the_index_that_holds_it():
    both = set()
    for path in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text())):
            if (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and "index" in _parameters(node) and _parameters(node) & {"cfg", "config", "root"}):
                both.add((path.name, node.name))
    assert both == BOTH_ON_PURPOSE | HELD_BACK


def test_bound_schema_takes_no_root_it_never_read():
    assert list(inspect.signature(schemas.bound_schema).parameters) == ["location", "index"]


@pytest.mark.repo
def test_only_the_listed_functions_create_an_index_when_the_caller_passes_none():
    creating = set()
    for path in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and "index or Index(" in ast.unparse(node):
                creating.add((path.name, node.name))
    assert creating == FALLBACK
