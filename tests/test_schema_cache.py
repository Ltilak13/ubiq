"""One check loads each schema location and parses each schema file once, and still sees a schema
edited between checks."""
import json
from pathlib import Path

import ubiq.schemas
from ubiq.cli import main
from ubiq.config import load_config
from ubiq.index import Index


def schema(name):
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "title": name,
            "properties": {"name": {"$ref": "shared.json#/$defs/word"}}, "required": ["name"]}


def repo(root):
    (root / "shared.json").write_text(json.dumps({"$defs": {"word": {"type": "string", "pattern": "^[a-z]+$"}}}))
    for kind in ("a", "b"):
        (root / f"{kind}.json").write_text(json.dumps(schema(kind)))
        (root / kind).mkdir(exist_ok=True)
        (root / kind / "one.md").write_text("---\nname: one\n---\n\nOne.\n")
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "a/*.md", term_field: name, ns: a}\n'
        '  - {glob: "b/*.md", term_field: name, ns: b}\ndocs: ["a/*.md", "b/*.md"]\n'
        'schemas:\n  - {schema: a.json, files: ["a/*.md"], format: frontmatter}\n'
        '  - {schema: b.json, files: ["b/*.md"], format: frontmatter}\n')


def check(root, capsys):
    status = main(["check", "--root", str(root), "--json"])
    return status, json.loads(capsys.readouterr().out)


def counting(monkeypatch, name, attribute, key):
    """A count of the calls to `ubiq.schemas.<attribute>` whose `key(*args)` is `name`."""
    calls = []
    original = getattr(ubiq.schemas, attribute)

    def counted(*args, **kwargs):
        calls.append(key(*args))
        return original(*args, **kwargs)

    monkeypatch.setattr(ubiq.schemas, attribute, counted)
    return lambda: calls.count(name)


def test_a_check_parses_each_schema_file_once(tmp_path, capsys, monkeypatch):
    repo(tmp_path)
    text = (tmp_path / "shared.json").read_text()
    count = counting(monkeypatch, text, "_parse", lambda text, *rest: text)
    status, report = check(tmp_path, capsys)
    assert status == 0, report
    assert count() == 1


def test_a_check_loads_each_schema_location_once(tmp_path, capsys, monkeypatch):
    repo(tmp_path)
    with (tmp_path / "a/one.md").open("a") as doc:  # the schema view renders every binding too
        doc.write("\n<!-- ubiq:graph view=schema -->\n```mermaid\n```\n<!-- /ubiq:graph -->\n")
    count = counting(monkeypatch, "a.json", "load_schema", lambda root, path: Path(path).name)
    status, report = check(tmp_path, capsys)
    assert status == 0, report
    assert count() == 1


def test_an_edited_schema_is_read_again_by_the_next_check(tmp_path, capsys):
    repo(tmp_path)
    assert check(tmp_path, capsys)[0] == 0
    (tmp_path / "shared.json").write_text(json.dumps(
        {"$defs": {"word": {"type": "string", "pattern": "^[a-z]+[0-9]$"}}}))
    status, report = check(tmp_path, capsys)
    assert status == 1, report


def test_a_same_size_edit_made_right_after_a_check_is_still_seen(tmp_path, capsys):
    repo(tmp_path)
    assert check(tmp_path, capsys)[0] == 0
    (tmp_path / "shared.json").write_text(json.dumps(
        {"$defs": {"word": {"type": "string", "pattern": "^[0-9]+$"}}}))
    assert check(tmp_path, capsys)[0] == 1


def test_a_caller_that_changes_a_loaded_schema_does_not_change_the_next_load(tmp_path):
    (tmp_path / "mapping.json").write_text(json.dumps({"properties": {"a": {"enum": [1, 2]}}}))
    (tmp_path / "list.json").write_text(json.dumps([1, {"x": [2]}]))
    index = Index(load_config(tmp_path))
    first = ubiq.schemas.load_schema(tmp_path, tmp_path / "mapping.json", index=index)
    first["properties"]["a"]["enum"].append(3)
    assert ubiq.schemas.load_schema(tmp_path, tmp_path / "mapping.json", index=index) == {"properties": {"a": {"enum": [1, 2]}}}
    first = ubiq.schemas.load_schema(tmp_path, tmp_path / "list.json", index=index)
    first[1]["x"].append(3)
    assert ubiq.schemas.load_schema(tmp_path, tmp_path / "list.json", index=index) == [1, {"x": [2]}]


def test_a_check_checks_each_schema_file_against_the_metaschema_once(tmp_path, capsys, monkeypatch):
    repo(tmp_path)
    files = {name: json.loads((tmp_path / name).read_text()) for name in ("a.json", "b.json", "shared.json")}
    checked = []
    original = ubiq.schemas.Draft202012Validator.check_schema

    def counting(schema, *args, **kwargs):
        checked.append(schema)
        return original(schema, *args, **kwargs)

    monkeypatch.setattr(ubiq.schemas.Draft202012Validator, "check_schema", counting)
    status, report = check(tmp_path, capsys)
    assert status == 0, report
    assert len(checked) == len(files), checked
    assert all(checked.count(value) == 1 for value in files.values())


def test_a_metaschema_error_names_the_file_that_failed(tmp_path, capsys):
    repo(tmp_path)
    (tmp_path / "shared.json").write_text(json.dumps({"$defs": {"word": {"type": 5}}}))
    status, report = check(tmp_path, capsys)
    errors = [d["message"] for d in report["diagnostics"] if d["code"] == "E008"]
    assert status == 1 and errors, report
    assert all("shared.json" in message.split("schema ['$defs']")[0] for message in errors), errors
