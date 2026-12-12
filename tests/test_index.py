"""One index per repository and command reads and parses each file once, and shares read-only values."""
import copy
import json
import os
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


def documents_repo(root):
    """Documents that the scan, the marker blocks, the authored diagrams, the link closure, and
    anchor checks read; and Python sources that the symbol check and two cited tests read."""
    (root / "terms").mkdir()
    (root / "terms/alpha.md").write_text(
        "---\nname: alpha\n---\n\n# Alpha\n\nSee [the guide](../guide.md#usage).\n")
    (root / "guide.md").write_text("# Guide\n\n## Usage\n\nThe [alpha](terms/alpha.md#alpha) term.\n")
    (root / "README.md").write_text("Read [the guide](guide.md).\n")
    (root / "plans").mkdir()
    (root / "plans/p.md").write_text(
        "---\nname: p\nstatus: active\nissue: 1\ntrunk: main\nsteps:\n"
        "  a: {issue: 6, requires: [], checks: [tests/test_demo.py::test_demo]}\n"
        "  b: {issue: 7, requires: [], checks: [tests/test_demo.py::test_other]}\n---\n\nThe plan.\n")
    (root / "tests").mkdir()
    (root / "tests/test_demo.py").write_text(
        "from demo.api import command\n\n\ndef test_demo():\n    command()\n\n\ndef test_other():\n    pass\n")
    (root / "demo").mkdir()
    (root / "demo/api.py").write_text("def command():\n    return 0\n")
    (root / "demo/api.md").write_text(
        "---\nsymbols:\n  command:\n    id: symbol:demo.api.command\n    form: bound\n"
        "    feature: alpha\n    scenarios: [tests/test_demo.py::test_demo]\n"
        "    params: {type: object, properties: {}}\n    result: {type: integer}\n    errors: false\n---\n")
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "terms/*.md", term_field: name, ns: feature}\n'
        'docs: ["terms/*.md", "README.md"]\n'
        'symbols: {coverage: ["demo/*.py"]}\n'
        'sync:\n  repo: o/r\n  records:\n    - {glob: "plans/*.md", kind: plan}\n')


def test_a_check_reads_each_file_once(tmp_path, capsys, monkeypatch):
    documents_repo(tmp_path)
    reads: Counter[Path] = Counter()
    original = Path.read_text

    def counting(self, *args, **kwargs):
        reads[self.resolve()] += 1
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", counting)
    status = main(["check", "--root", str(tmp_path), "--json"])
    report = json.loads(capsys.readouterr().out)
    assert status == 0, report
    corpus = {path for path in reads if path.name != "ubiq.yaml"}
    assert {path.relative_to(tmp_path).as_posix() for path in corpus} >= {
        "terms/alpha.md", "guide.md", "README.md", "plans/p.md", "tests/test_demo.py", "demo/api.md"}
    assert {path: reads[path] for path in corpus} == dict.fromkeys(corpus, 1), reads


def test_a_check_parses_each_python_source_once(tmp_path, capsys, monkeypatch):
    import ast
    documents_repo(tmp_path)
    parses: Counter[str] = Counter()
    original = ast.parse

    def counting(source, filename="<unknown>", *args, **kwargs):
        path = Path(str(filename)).resolve()
        if path.is_relative_to(tmp_path.resolve()):
            parses[path.relative_to(tmp_path.resolve()).as_posix()] += 1
        return original(source, filename, *args, **kwargs)

    monkeypatch.setattr(ast, "parse", counting)
    status = main(["check", "--root", str(tmp_path), "--json"])
    monkeypatch.undo()
    report = json.loads(capsys.readouterr().out)
    assert status == 0, report
    assert parses == {"tests/test_demo.py": 1, "demo/api.py": 1}, parses


def test_a_rule_cannot_change_a_shared_document_or_syntax_tree(tmp_path):
    """A `Document` and an `ast` tree are not frozen, so a check that changes one fails here."""
    import ast

    from ubiq.build import check
    from ubiq.config import load_config
    from ubiq.index import Index
    from ubiq.markdown import Document
    documents_repo(tmp_path)
    index = Index(load_config(tmp_path))
    assert not check(tmp_path, index=index).diagnostics
    documents = {path: entry.__dict__["document"] for path, entry in index._entries.items()
                 if "document" in entry.__dict__}
    trees = {path: entry.__dict__["syntax"] for path, entry in index._entries.items()
             if "syntax" in entry.__dict__}
    assert {p.relative_to(tmp_path.resolve()).as_posix() for p in documents} >= {"guide.md", "terms/alpha.md"}
    assert {p.relative_to(tmp_path.resolve()).as_posix() for p in trees} == {"tests/test_demo.py", "demo/api.py"}
    for path, document in documents.items():
        fresh = Document(path.read_text(encoding="utf-8"))
        assert (document.prose, document.links, document.anchors, document.headings,
                [document.line(n) for n in range(len(document.text))]) == (
            fresh.prose, fresh.links, fresh.anchors, fresh.headings,
            [fresh.line(n) for n in range(len(fresh.text))]), path
    for path, tree in trees.items():
        assert ast.dump(tree) == ast.dump(ast.parse(path.read_text(encoding="utf-8"))), path


def test_a_check_walks_each_repository_once(tmp_path, capsys, monkeypatch):
    repo(tmp_path)
    listed: Counter[str] = Counter()
    original = os.scandir

    def counting(path="."):
        listed[os.fspath(path)] += 1
        return original(path)

    monkeypatch.setattr(os, "scandir", counting)
    status = main(["check", "--root", str(tmp_path), "--json"])
    report = json.loads(capsys.readouterr().out)
    assert status == 0, report
    inside = {path: n for path, n in listed.items() if Path(path).is_relative_to(tmp_path)}
    assert {str(tmp_path), str(tmp_path / "plans"), str(tmp_path / "terms")} <= set(inside), inside
    assert {path: n for path, n in inside.items() if n > 1} == {}


def test_a_check_analyses_the_python_sources_once(tmp_path, capsys, monkeypatch):
    """The schema rule and the symbol rule share one `load_symbols` run."""
    import ubiq.symbols
    documents_repo(tmp_path)
    (tmp_path / "any.json").write_text(json.dumps({"type": "object", "properties": {
        "owner": {"type": "string", "x-ubiq": {"readers": ["symbol:demo.api.command"]}}}}))
    (tmp_path / "data.yaml").write_text("owner: x\n")
    with (tmp_path / "ubiq.yaml").open("a") as handle:
        handle.write("schemas:\n  - {schema: any.json, files: [data.yaml]}\n")
    runs: list[object] = []
    original = ubiq.symbols.load_symbols

    def counting(*args, **kwargs):
        runs.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(ubiq.symbols, "load_symbols", counting)
    status = main(["check", "--root", str(tmp_path), "--json"])
    report = json.loads(capsys.readouterr().out)
    assert status == 0, report
    assert len(runs) == 1, runs
