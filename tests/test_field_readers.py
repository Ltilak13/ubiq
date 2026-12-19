"""E021: each field of a schema that declares readers names them, as symbol ids or `people`."""

import json
import shutil
from pathlib import Path

import pytest
import yaml

from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
SYMBOL = "symbol:demo.api.command"


def copy_feature_schema(directory: Path) -> None:
    """This repository's feature schema without its readers, for a fixture that has no symbol
    records: there its symbol readers would name no symbol (E021)."""
    data = yaml.safe_load((ROOT / ".ubiq/schemas/feature.yaml").read_text())
    for field in data["properties"].values():
        field.pop("x-ubiq", None)
    (directory / "feature.yaml").write_text(yaml.safe_dump(data, sort_keys=False))


def readers(*names):
    return {"x-ubiq": {"readers": list(names)}}


def repo(root, properties):
    """A repository with one symbol record, `symbol:demo.api.command`, and a record schema."""
    package = root / "src/demo"
    package.mkdir(parents=True)
    (package / "api.py").write_text("def command() -> int:\n    return 0\n")
    (package / "api.md").write_text(
        "---\nsymbols:\n  command:\n    id: symbol:demo.api.command\n    term: command\n"
        "    feature: owner\n    scenarios: []\n    params: {type: object, properties: {}}\n"
        "    result: {type: integer, x-python-type: int}\n    errors: false\n---\n")
    (root / "schema.json").write_text(json.dumps({"type": "object", "properties": properties}, indent=2))
    (root / "record.md").write_text("---\nkind: a\n---\n")
    (root / "ubiq.yaml").write_text(
        "glossary: []\ndocs: []\nsymbols:\n  coverage: [src/demo/api.py]\nschemas:\n"
        "  - schema: schema.json\n    files: [record.md]\n    format: frontmatter\n")


def e021(root, capsys):
    status = main(["check", "--root", str(root), "--json"])
    diagnostics = json.loads(capsys.readouterr().out)["diagnostics"]
    return status, [(d["line"], d["message"]) for d in diagnostics if d["code"] == "E021"]


def test_every_field_with_a_symbol_or_people_reader_passes(tmp_path, capsys):
    repo(tmp_path, {"kind": {"type": "string", **readers(SYMBOL)},
                    "note": {"type": "string", **readers("people")}})
    assert e021(tmp_path, capsys) == (0, [])


def test_a_field_with_no_reader_fails_at_its_line_in_the_schema(tmp_path, capsys):
    repo(tmp_path, {"kind": {"type": "string", **readers(SYMBOL)}, "note": {"type": "string"}})
    status, [(line, message)] = e021(tmp_path, capsys)
    assert status == 1
    assert line == (tmp_path / "schema.json").read_text().splitlines().index('    "note": {') + 1
    assert message.startswith("field note of schema.json names no reader")


def test_a_reader_that_names_no_symbol_fails(tmp_path, capsys):
    repo(tmp_path, {"kind": {"type": "string", **readers("symbol:demo.api.gone", "people")}})
    status, found = e021(tmp_path, capsys)
    assert status == 1 and [message for _, message in found] == [
        "field kind of schema.json names reader symbol:demo.api.gone, which is neither people nor a symbol record"]


def test_a_schema_that_declares_no_readers_is_not_checked(tmp_path, capsys):
    repo(tmp_path, {"kind": {"type": "string"}, "note": {"type": "string"}})
    assert e021(tmp_path, capsys) == (0, [])


def test_a_nested_field_takes_the_readers_of_the_field_that_contains_it(tmp_path, capsys):
    """`review` covers `review.by`; a nested field outside any annotated field needs its own."""
    nested = {"type": "object", "properties": {"by": {"type": "string"}}}
    repo(tmp_path, {"review": {**nested, **readers(SYMBOL)}, "kind": {"type": "string", **readers("people")}})
    assert e021(tmp_path, capsys) == (0, [])
    (tmp_path / "schema.json").write_text(json.dumps({"type": "object", "properties": {
        "review": nested, "kind": {"type": "string", **readers("people")}}}))
    _, found = e021(tmp_path, capsys)
    assert sorted(message.split(" of ")[0] for _, message in found) == ["field review", "field review.by"]


def test_a_reader_list_that_is_empty_or_not_text_fails(tmp_path, capsys):
    repo(tmp_path, {"kind": {"type": "string", **readers()}, "note": {"type": "string", "x-ubiq": {"readers": [1]}}})
    _, found = e021(tmp_path, capsys)
    assert [message.split(" of ")[0] for _, message in found] == ["field kind", "field note"]
    assert all("must be a non-empty list" in message for _, message in found)


@pytest.mark.repo
def test_the_feature_schema_names_a_reader_for_every_field(tmp_path, capsys):
    """This repository's feature schema declares readers, so removing one fails `ubiq check`."""
    shutil.copytree(ROOT / ".ubiq/schemas", tmp_path / ".ubiq/schemas")
    shutil.copytree(ROOT / "src/ubiq", tmp_path / "src/ubiq", ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "ubiq.yaml").write_text(
        "glossary: []\ndocs: []\nsymbols:\n  coverage: [src/ubiq/tracking/sync.py, src/ubiq/plan.py, src/ubiq/readmes.py]\n"
        "schemas:\n  - schema: .ubiq/schemas/feature.yaml\n    files: [\"src/ubiq/features/*.md\"]\n"
        "    format: frontmatter\n")
    assert e021(tmp_path, capsys)[1] == []
    schema = tmp_path / ".ubiq/schemas/feature.yaml"
    data = yaml.safe_load(schema.read_text())
    del data["properties"]["config"]["x-ubiq"]
    data["properties"]["pr"]["x-ubiq"]["readers"] = ["symbol:ubiq.tracking.sync.no_such_reader"]
    schema.write_text(yaml.safe_dump(data, sort_keys=False))
    status, found = e021(tmp_path, capsys)
    assert status == 1 and [message.split(",")[0].split(";")[0] for _, message in found] == [
        "field config of .ubiq/schemas/feature.yaml names no reader",
        "field pr of .ubiq/schemas/feature.yaml names reader symbol:ubiq.tracking.sync.no_such_reader"]
    lines = schema.read_text().splitlines()
    assert [lines[line - 1].strip() for line, _ in found] == ["config:", "pr:"]
