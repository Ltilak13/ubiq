"""Workflow records: a catalog describes each workflow, the action, and the hooks."""

import json
from pathlib import Path

import pytest

from ubiq.build import build
from ubiq.check import run_checks
from ubiq.cli import main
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
                       "x-ubiq-ref": {"ns": "feature", "edge": "implements"}},
        "reads": {"type": "object", "additionalProperties": False, "properties": {
            ns: {"type": "array", "items": {"type": "string"}, "x-ubiq-ref": {"ns": ns, "edge": "reads"}}
            for ns in ("feature", "plan")}}}}}}}


def repo(root, entries, workflows=("ci.yml",)):
    (root / "f").mkdir()
    (root / "f/sync.md").write_text("---\nname: sync\n---\n\nThe sync feature.\n")
    (root / "p").mkdir()
    (root / "p/roadmap.md").write_text("---\nname: roadmap\n---\n\nThe roadmap plan.\n")
    (root / ".github/workflows").mkdir(parents=True)
    for name in workflows:
        (root / ".github/workflows" / name).write_text("on: push\njobs: {}\n")
    (root / "schema.json").write_text(json.dumps(SCHEMA))
    (root / "workflows.json").write_text(json.dumps({"workflows": entries}, indent=2))
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "f/*.md", term_field: name, ns: feature}\n'
        '  - {glob: "p/*.md", term_field: name, ns: plan}\ndocs: ["f/*.md", "p/*.md"]\n'
        'catalogs:\n  - file: workflows.json\n    items: "workflows[*].file"\n    term: path\n'
        '    cover: [".github/workflows/*.yml"]\n'
        'schemas:\n  - schema: schema.json\n    files: [workflows.json]\n')


def errors(root):
    built = build(root)
    return [d for d in built.diagnostics + run_checks(built.glossary, built.refs,
                                                      built.config.external_id_patterns)
            if d.is_error]


def entry(file, *features, **reads):
    return {"file": file, "implements": list(features), **({"reads": reads} if reads else {})}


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


def test_an_entry_reading_records_in_two_namespaces_passes(tmp_path):
    repo(tmp_path, [entry(".github/workflows/ci.yml", "sync", plan=["roadmap"], feature=["sync"])])
    assert errors(tmp_path) == []


def test_an_entry_reading_a_missing_record_fails_at_its_line(tmp_path):
    repo(tmp_path, [entry(".github/workflows/ci.yml", "sync", plan=["no-such-plan"])])
    [error] = errors(tmp_path)
    assert error.code == "E006" and "no-such-plan" in error.message and "plan" in error.message
    lines = (tmp_path / "workflows.json").read_text().splitlines()
    assert "no-such-plan" in lines[error.line - 1]


def test_an_entry_reading_a_record_in_the_wrong_namespace_fails(tmp_path):
    repo(tmp_path, [entry(".github/workflows/ci.yml", "sync", plan=["sync"])])
    [error] = errors(tmp_path)
    assert error.code == "E006" and "sync" in error.message


@pytest.mark.repo
def test_this_repository_catalogs_and_types_every_workflow_the_action_and_the_hooks_through_the_index():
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


FENCE = "<!-- ubiq:graph view=workflows -->\n```mermaid\n{}\n```\n<!-- /ubiq:graph -->\n"


def diagram(root, capsys):
    capsys.readouterr()
    assert main(["diagram", "workflows", "--root", str(root)]) == 0
    return capsys.readouterr().out.rstrip()


def warnings(root, capsys):
    capsys.readouterr()
    main(["check", "--root", str(root), "--json"])
    return [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] == "W009"]


def test_the_diagram_draws_a_feature_to_its_workflow_to_the_records_it_reads(tmp_path, capsys):
    repo(tmp_path, [entry(".github/workflows/ci.yml", "sync", plan=["roadmap"])])
    lines = diagram(tmp_path, capsys).splitlines()
    assert "  feature_sync --> _github_workflows_ci_yml" in lines
    assert "  _github_workflows_ci_yml --> plan_roadmap" in lines
    assert lines[2] == "  accDescr: 1 file, 1 feature, and 1 record, joined by 2 arrows."


def test_a_file_that_implements_and_reads_nothing_is_not_drawn(tmp_path, capsys):
    repo(tmp_path, [entry(".github/workflows/ci.yml", "sync"), entry(".github/workflows/plain.yml")],
         workflows=("ci.yml", "plain.yml"))
    text = diagram(tmp_path, capsys)
    assert "plain" not in text and "1 more file names neither." in text


def test_a_marked_diagram_is_current_until_a_catalog_feature_changes(tmp_path, capsys):
    repo(tmp_path, [entry(".github/workflows/ci.yml", "sync")])
    (tmp_path / "f/other.md").write_text("---\nname: other\n---\n\nAnother feature.\n")
    (tmp_path / "f/sync.md").write_text("---\nname: sync\n---\n\nThe sync feature.\n")
    (tmp_path / "ubiq.yaml").write_text((tmp_path / "ubiq.yaml").read_text().replace(
        'docs: ["f/*.md", "p/*.md"]', 'docs: ["f/*.md", "p/*.md", "guide.md"]'))
    (tmp_path / "guide.md").write_text(FENCE.format(diagram(tmp_path, capsys)))
    assert warnings(tmp_path, capsys) == []
    entries = json.loads((tmp_path / "workflows.json").read_text())
    entries["workflows"][0]["implements"] = ["other"]
    (tmp_path / "workflows.json").write_text(json.dumps(entries, indent=2))
    [stale] = warnings(tmp_path, capsys)
    assert stale["file"].endswith("guide.md") and "ubiq diagram workflows" in stale["message"]


def test_a_repository_without_a_path_catalog_cannot_draw_the_diagram(tmp_path, capsys):
    (tmp_path / "ubiq.yaml").write_text("docs: []\n")
    assert main(["diagram", "workflows", "--root", str(tmp_path)]) == 1
    assert "exactly one catalog" in capsys.readouterr().err


@pytest.mark.repo
def test_the_guide_shows_this_repositorys_workflow_diagram_current(capsys):
    assert "<!-- ubiq:graph view=workflows -->" in (ROOT / "docs/guide.md").read_text()
    assert [w for w in warnings(ROOT, capsys) if w["file"].endswith("guide.md")] == []
