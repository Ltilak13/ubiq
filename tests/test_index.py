"""One index per repository and command reads and parses each file once, and shares read-only values."""
import copy
import json
from collections import Counter
from pathlib import Path

import pytest

from ubiq.build import build
from ubiq.cli import main
from ubiq.schemas import read_frontmatter, record_files, schema_files

SCHEMA = {"type": "object", "properties": {
    "name": {"type": "string"},
    "requires": {"type": "array", "items": {"type": "string"},
                 "x-ubiq-ref": {"ns": "term", "edge": "requires", "acyclic": True, "single": True}},
    "advances": {"type": "array", "items": {"type": "object", "properties": {
        "goal": {"type": "string", "x-ubiq-ref": {"ns": "term", "edge": "advances"}},
        "criterion": {"type": "string"}}}},
    "steps": {"type": "object", "patternProperties": {"^[a-z]+$": {"type": "object", "properties": {
        "requires": {"type": "array", "items": {"type": "string"},
                     "x-ubiq-ref": {"ns": "plan-step", "edge": "requires", "acyclic": True,
                                    "within": "steps"}}}}}}}}
PLAN = "name: demo\nstatus: active\nissue: 10\nrequires: [alpha]\nadvances: [{goal: alpha, criterion: AC1}]\nsteps:\n  x:\n    requires: [y]\n  y:\n    requires: []\n"


def repo(root):
    """Bound files that no glossary rule or docs glob reads, so only the schema readers read them."""
    (root / "schema.json").write_text(json.dumps(SCHEMA))
    (root / "any.json").write_text(json.dumps({"type": "object"}))
    (root / "terms").mkdir()
    (root / "terms/alpha.md").write_text("---\nname: alpha\n---\n\nAlpha.\n")
    (root / "plans").mkdir()
    (root / "plans/demo.md").write_text(f"---\n{PLAN}---\n\nDemo.\n")
    (root / "data.yaml").write_text("name: data\nitems: [1, 2]\n")
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "terms/*.md", term_field: name, ns: term}\ndocs: ["terms/*.md"]\n'
        'schemas:\n'
        '  - {schema: schema.json, files: ["plans/*.md"], format: frontmatter}\n'
        '  - {schema: any.json, files: [data.yaml]}\n'
        'sync:\n  repo: o/r\n  records:\n    - {glob: "plans/*.md", kind: plan}\n')
    return [root / "plans/demo.md", root / "data.yaml"]


def test_a_check_reads_each_schema_bound_file_once(tmp_path, capsys, monkeypatch):
    bound = {path.resolve() for path in repo(tmp_path)}
    reads: Counter[Path] = Counter()
    original = Path.read_text

    def counting(self, *args, **kwargs):
        if self.resolve() in bound:
            reads[self.resolve()] += 1
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", counting)
    status = main(["check", "--root", str(tmp_path), "--json"])
    report = json.loads(capsys.readouterr().out)
    assert status == 0, report
    assert reads == Counter(bound), reads


def test_a_rule_cannot_change_a_shared_parsed_value(tmp_path):
    repo(tmp_path)
    index = build(tmp_path).index  # the index every rule of the build reads through
    [file] = schema_files(index)
    [record] = record_files(index, "plan")
    data, _ = read_frontmatter(tmp_path / "plans/demo.md", index)
    assert file.data is record.data is data  # one parse, shared by every reader
    for change in (lambda: data.__setitem__("name", "x"), lambda: data.pop("name"),
                   lambda: data.update(name="x"), lambda: data["requires"].append("x"),
                   lambda: data["steps"]["x"]["requires"].clear()):
        with pytest.raises(TypeError):
            change()
    assert data["name"] == "demo" and data["requires"] == ["alpha"]
    copied = copy.deepcopy(data)  # a copy is the caller's own to change
    copied["requires"].append("beta")
    assert copied["requires"] == ["alpha", "beta"] and data["requires"] == ["alpha"]


def vocabulary_repo(root):
    """Records that the glossary, an overlay, a field-value link, restated values, readme
    declarations, and a schema binding all read."""
    (root / "terms").mkdir()
    (root / "terms/alpha.md").write_text(
        "---\nname: alpha\npct: 12\n---\n\nAlpha takes a share. See [beta](beta.md).\n")
    (root / "terms/beta.md").write_text(
        "---\nname: beta\nlabel: Beta Label\n---\n\nBeta's pct is [12](alpha.md#pct).\n")
    (root / ".ubiq").mkdir()
    (root / ".ubiq/beta.md").write_text("---\nsource: terms/beta.md\naliases: [b]\n---\n")
    (root / "README.md").write_text("The [alpha](terms/alpha.md) record.\n")
    (root / "schema.json").write_text(json.dumps({"type": "object"}))
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "terms/*.md", term_field: name, ns: term}\n'
        'docs: ["terms/*.md", "README.md"]\noverlays: [".ubiq/*.md"]\n'
        'restated_values: [pct, label]\n'
        'schemas:\n  - {schema: schema.json, files: ["terms/*.md"], format: frontmatter}\n')


def test_a_check_parses_each_frontmatter_once_per_loader(tmp_path, capsys, monkeypatch):
    import yaml
    vocabulary_repo(tmp_path)
    parses: Counter[tuple[str, str]] = Counter()
    original = yaml.load

    def counting(stream, Loader):
        parses[(stream if isinstance(stream, str) else "", Loader.__name__)] += 1
        return original(stream, Loader=Loader)

    monkeypatch.setattr(yaml, "load", counting)
    status = main(["check", "--root", str(tmp_path), "--json"])
    report = json.loads(capsys.readouterr().out)
    assert status == 0, report
    blocks = {(text, loader) for text, loader in parses if text.startswith(("name:", "source:"))}
    assert {loader for _, loader in blocks} == {"_VocabularyLoader", "_TypedLoader"}, parses
    assert {key: parses[key] for key in blocks} == dict.fromkeys(blocks, 1), parses
