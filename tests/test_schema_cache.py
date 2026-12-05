"""One check reads each schema file once, and still sees a schema edited between checks."""
import json
import os
import time
from pathlib import Path

from ubiq.cli import main

LONG_AGO = time.time() - 3600


def schema(name):
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object", "title": name,
            "properties": {"name": {"$ref": "shared.json#/$defs/word"}}, "required": ["name"]}


def repo(root, settled=True):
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
    if settled:  # a file written a moment ago can't be trusted by its timestamp alone
        for name in ("shared.json", "a.json", "b.json"):
            os.utime(root / name, (LONG_AGO, LONG_AGO))


def check(root, capsys):
    status = main(["check", "--root", str(root), "--json"])
    return status, json.loads(capsys.readouterr().out)


def reads_of(monkeypatch, name):
    reads = []
    original = Path.read_text

    def counting(self, *args, **kwargs):
        reads.append(self.name)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", counting)
    return lambda: reads.count(name)


def test_a_check_reads_each_schema_file_once(tmp_path, capsys, monkeypatch):
    repo(tmp_path)
    count = reads_of(monkeypatch, "shared.json")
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


def test_a_same_size_edit_made_just_after_a_check_is_still_seen(tmp_path, capsys):
    repo(tmp_path, settled=False)
    assert check(tmp_path, capsys)[0] == 0
    (tmp_path / "shared.json").write_text(json.dumps(
        {"$defs": {"word": {"type": "string", "pattern": "^[0-9]+$"}}}))
    assert check(tmp_path, capsys)[0] == 1
