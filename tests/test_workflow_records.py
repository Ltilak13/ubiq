"""Workflow records: a catalog describes each workflow, the action, and the hooks."""

import json
from pathlib import Path

import pytest

from ubiq.build import build
from ubiq.check import run_checks
from ubiq.coverage import measure
from ubiq.index import Index

ROOT = Path(__file__).resolve().parent.parent

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Workflow catalog",
    "type": "object",
    "properties": {"workflows": {"type": "array", "items": {"type": "object", "properties": {
        "file": {"type": "string"},
        "implements": {"type": "array", "items": {"type": "string"},
                       "x-ubiq-ref": {"ns": "feature", "edge": "implements"}}}}}}}


def repo(root, entries, workflows=("ci.yml",)):
    (root / "f").mkdir()
    (root / "f/sync.md").write_text("---\nname: sync\n---\n\nThe sync feature.\n")
    (root / ".github/workflows").mkdir(parents=True)
    for name in workflows:
        (root / ".github/workflows" / name).write_text("on: push\njobs: {}\n")
    (root / "schema.json").write_text(json.dumps(SCHEMA))
    (root / "workflows.json").write_text(json.dumps({"workflows": entries}, indent=2))
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "f/*.md", term_field: name, ns: feature}\ndocs: ["f/*.md"]\n'
        'catalogs:\n  - file: workflows.json\n    items: "workflows[*].file"\n    term: path\n'
        '    cover: [".github/workflows/*.yml"]\n'
        'schemas:\n  - schema: schema.json\n    files: [workflows.json]\n')


def errors(root):
    built = build(root)
    return [d for d in built.diagnostics + run_checks(built.glossary, built.refs,
                                                      built.config.external_id_patterns)
            if d.is_error]


def entry(file, *features):
    return {"file": file, "implements": list(features)}


def test_cataloged_workflows_naming_real_features_pass(tmp_path):
    repo(tmp_path, [entry(".github/workflows/ci.yml", "sync")])
    assert errors(tmp_path) == []


def test_a_workflow_without_a_catalog_entry_fails_naming_it(tmp_path):
    repo(tmp_path, [entry(".github/workflows/ci.yml", "sync")], workflows=("ci.yml", "extra.yml"))
    [error] = errors(tmp_path)
    assert error.code == "E007" and ".github/workflows/extra.yml" in error.message


def test_an_entry_naming_a_missing_file_fails_at_its_line(tmp_path):
    repo(tmp_path, [entry(".github/workflows/ci.yml", "sync"), entry(".github/workflows/gone.yml")])
    [error] = errors(tmp_path)
    assert error.code == "E006" and ".github/workflows/gone.yml" in error.message
    lines = (tmp_path / "workflows.json").read_text().splitlines()
    assert "gone.yml" in lines[error.line - 1]


def test_an_entry_naming_a_missing_feature_fails_at_its_line(tmp_path):
    repo(tmp_path, [entry(".github/workflows/ci.yml", "sync"),
                    entry(".github/workflows/ci2.yml", "sync", "no-such-feature")],
         workflows=("ci.yml", "ci2.yml"))
    [error] = errors(tmp_path)
    assert error.code == "E006" and "no-such-feature" in error.message
    assert error.file.name == "workflows.json"
    lines = (tmp_path / "workflows.json").read_text().splitlines()
    assert "no-such-feature" in lines[error.line - 1]


@pytest.mark.repo
def test_this_repository_catalogs_and_types_every_workflow_the_action_and_the_hooks():
    built = build(ROOT)
    catalog = [d for d in built.diagnostics + run_checks(built.glossary, built.refs,
                                                         built.config.external_id_patterns)
               if d.file.name == "workflows.json"]
    assert catalog == []
    files = {f["file"]: f for f in measure(Index(built.config), built.glossary, git=False)["files"]}
    expected = [p.relative_to(ROOT).as_posix() for p in sorted(ROOT.glob(".github/workflows/*.yml"))]
    for name in [*expected, "action.yml", ".pre-commit-hooks.yaml"]:
        assert files[name]["classification"] == "typed", name
        assert files[name]["conformance"] != "invalid", name
