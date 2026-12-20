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


def counted_reads(monkeypatch) -> Counter[Path]:
    """The number of times each resolved path is read, as text or as bytes, from now on."""
    reads: Counter[Path] = Counter()
    for method in ("read_text", "read_bytes"):
        original = getattr(Path, method)

        def counting(self, *args, _original=original, **kwargs):
            reads[self.resolve()] += 1
            return _original(self, *args, **kwargs)

        monkeypatch.setattr(Path, method, counting)
    return reads


def test_a_check_reads_each_schema_bound_file_once(tmp_path, capsys, monkeypatch):
    bound = {path.resolve() for path in repo(tmp_path)}
    reads = counted_reads(monkeypatch)
    status = main(["check", "--root", str(tmp_path), "--json"])
    report = json.loads(capsys.readouterr().out)
    assert status == 0, report
    assert {path: n for path, n in reads.items() if path in bound} == Counter(bound), reads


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
        "  a: {issue: 6, requires: [], checks: [{tests/test_demo.py: [test_demo]}]}\n"
        "  b: {issue: 7, requires: [], checks: [{tests/test_demo.py: [test_other]}]}\n---\n\nThe plan.\n")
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
    reads = counted_reads(monkeypatch)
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
    import ubiq.build
    documents_repo(tmp_path)
    (tmp_path / "any.json").write_text(json.dumps({"type": "object", "properties": {
        "owner": {"type": "string", "x-ubiq": {"readers": ["symbol:demo.api.command"]}}}}))
    (tmp_path / "data.yaml").write_text("owner: x\n")
    with (tmp_path / "ubiq.yaml").open("a") as handle:
        handle.write("schemas:\n  - {schema: any.json, files: [data.yaml]}\n")
    runs: list[object] = []
    original = ubiq.build.load_symbols

    def counting(*args, **kwargs):
        runs.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(ubiq.build, "load_symbols", counting)
    status = main(["check", "--root", str(tmp_path), "--json"])
    report = json.loads(capsys.readouterr().out)
    assert status == 0, report
    assert len(runs) == 1, runs


GOAL = """---
name: g
issue: 3
criteria:
  AC1:
    scenario: true
  AC2:
    issue: 4
---

# Goal

1. AC1: The first criterion.
2. AC2: The second criterion.
"""
OLD_PLAN = "---\nname: old\nstatus: abandoned\nissue: 1\nsteps:\n  a: {}\n---\n\nOld.\n"
NEW_PLAN = """---
name: new
status: active
issue: 2
steps:
  a:
    issue: 5
    moved_from: {plan: old, step: a, reason: rescoped}
---

New.
"""
DECISION = """---
name: pick
question: 9
status: rejected
decided: 2026-01-01
by: someone
options: [a, b]
outcome: [a]
---

Rationale.
"""


def records_repo(root):
    """Goals with scenarios, plans with a moved step, and decisions with their generated index:
    the records whose readers each used to read the file again."""
    (root / "any.json").write_text(json.dumps({"type": "object"}))
    for name, text in {"goals/g.md": GOAL, "goals/g.feature": "Feature: g\n\n  @AC1\n  Scenario: one\n    Given x\n",
                       "plans/old.md": OLD_PLAN, "plans/new.md": NEW_PLAN, "decisions/0001-pick.md": DECISION}.items():
        (root / name).parent.mkdir(exist_ok=True)
        (root / name).write_text(text)
    (root / "decisions/README.md").write_text(
        "# Decisions\n\n<!-- ubiq-decisions:start -->\n<!-- ubiq-decisions:end -->\n")
    (root / "ubiq.yaml").write_text(
        'docs: ["goals/*.md"]\n'
        'schemas:\n  - {schema: any.json, files: ["goals/*.md", "plans/*.md", "decisions/0*.md"], format: frontmatter}\n'
        'sync:\n  repo: o/r\n  records:\n    - {glob: "goals/*.md", kind: goal}\n'
        '    - {glob: "plans/*.md", kind: plan}\n    - {glob: "decisions/0*.md", kind: decision}\n')


def test_a_check_reads_each_record_file_once(tmp_path, capsys, monkeypatch):
    """Goals, moved steps, decisions and their scenarios are read through the index, as other files are."""
    records_repo(tmp_path)
    reads = counted_reads(monkeypatch)
    main(["check", "--root", str(tmp_path), "--json"])
    codes = {d["code"] for d in json.loads(capsys.readouterr().out)["diagnostics"]}
    assert {"E009", "W012"} <= codes  # the decision index is stale; AC2 has no route to proof
    corpus = {path for path in reads if path.name != "ubiq.yaml"}
    assert {path.relative_to(tmp_path.resolve()).as_posix() for path in corpus} >= {
        "goals/g.md", "goals/g.feature", "plans/old.md", "plans/new.md", "decisions/0001-pick.md",
        "decisions/README.md"}
    assert {path: reads[path] for path in corpus} == dict.fromkeys(corpus, 1), reads


def test_record_diagnostics_point_at_the_field_they_name(tmp_path, capsys):
    """A diagnostic about one field of a record points at that field's line, not at line 1."""
    records_repo(tmp_path)
    main(["check", "--root", str(tmp_path), "--json"])
    found = {(d["code"], d["file"]): d["line"] for d in json.loads(capsys.readouterr().out)["diagnostics"]}
    assert found[("W012", "goals/g.md")] == GOAL.splitlines().index("  AC2:") + 1
    assert found[("E009", "plans/new.md")] == NEW_PLAN.splitlines().index("    moved_from: {plan: old, step: a, reason: rescoped}") + 1
    assert found[("E009", "decisions/0001-pick.md")] == DECISION.splitlines().index("status: rejected") + 1


def test_a_check_of_this_repository_reads_each_file_once(capsys, monkeypatch):
    """This repository has goals, moved steps, decisions, catalogs, a support matrix, an adoption
    report and integrity evidence, so every reader of a check takes part. Only `ubiq.yaml` is
    read twice: the configuration reads it before the index exists."""
    root = Path(__file__).resolve().parents[1]
    reads = counted_reads(monkeypatch)
    main(["check", "--root", str(root), "--json"])
    capsys.readouterr()
    again = {path: n for path, n in reads.items() if n > 1 and path != root / "ubiq.yaml"}
    assert again == {}, again
