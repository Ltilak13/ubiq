"""An index carries its configuration, and one assessment of its schemas keeps every scan error."""
import ast
import errno
import importlib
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

# The one function that builds an index of its own when the caller passes none: the entry point
# that loads the configuration. Every other function takes the index it is given.
CREATES_INDEX = {("build.py", "build")}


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
    assert both == BOTH_ON_PURPOSE


def test_bound_schema_takes_no_root_it_never_read():
    assert list(inspect.signature(schemas.bound_schema).parameters) == ["location", "index"]


@pytest.mark.repo
def test_only_the_listed_functions_create_an_index_when_the_caller_passes_none():
    creating = set()
    for path in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and "index or Index(" in ast.unparse(node):
                creating.add((path.name, node.name))
    assert creating == CREATES_INDEX


# The functions that cited tests call. Each takes the index alone: the index holds the root and
# the configuration, and none builds an index of its own when the caller passes none.
CITED_CALLS = [
    ("ubiq.adoption", "criterion_inventory"), ("ubiq.coverage", "measure"), ("ubiq.files", "close_docs"),
    ("ubiq.proof", "defined"), ("ubiq.proof", "_formal"), ("ubiq.proof", "_locate"),
    ("ubiq.proof", "source"), ("ubiq.proof", "diagnostics"), ("ubiq.record_maps", "select_goal"),
    ("ubiq.records", "assemble_glossary"), ("ubiq.scan", "file_link_targets"),
    ("ubiq.schemas", "load_schema"), ("ubiq.schemas", "RecordFile.read"),
    ("ubiq.support_check", "check_support"), ("ubiq.symbols", "load_symbols"),
    ("ubiq.tracking.sync", "tracked_records"), ("ubiq.tracking.sync", "desired_from_config"),
    ("ubiq.tracking.sync", "tracked_kinds_and_records"),
]


@pytest.mark.parametrize("module, name", CITED_CALLS)
def test_the_functions_that_cited_tests_call_take_the_index_alone(module, name):
    function = importlib.import_module(module)
    for part in name.split("."):
        function = getattr(function, part)
    parameters = inspect.signature(function).parameters
    assert "index" in parameters and parameters["index"].default is inspect.Parameter.empty
    assert not set(parameters) & {"cfg", "config", "root"}
