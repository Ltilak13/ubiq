"""A public symbol's name is the identifier its record's term gives (decision 0014)."""
import json
from pathlib import Path

import pytest

from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]


def sidecar(entries):
    """A sidecar of bound, argument-free records: each entry is (key, term)."""
    text = "---\nsymbols:\n"
    for key, term in entries:
        text += (f"  {key}:\n    id: symbol:demo.api.{key}\n    term: {json.dumps(term)}\n    form: bound\n"
                 "    feature: owner\n    scenarios: []\n    params: {type: object, properties: {}}\n"
                 "    result: {}\n    errors: false\n")
    return text + "---\n"


def make(tmp_path, source, entries, glossary=()):
    """A repository whose one covered module has `source`, the sidecar `entries`, and the glossary records."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    schema = ROOT / ".ubiq/schemas/symbol.yaml"
    (tmp_path / schema.name).write_bytes(schema.read_bytes())
    (tmp_path / "primitives.yaml").write_bytes((schema.parent / "primitives.yaml").read_bytes())
    (tmp_path / "ubiq.yaml").write_text(
        'glossary: ["glossary/*.md", {glob: "features/*.md", term_field: name, ns: feature}]\n'
        'docs: ["*.md"]\n'
        'symbols: {coverage: ["src/demo/*.py"]}\n'
        'schemas: [{schema: symbol.yaml, files: ["src/demo/*.md"], format: frontmatter}]\n')
    (tmp_path / "features").mkdir()
    (tmp_path / "features/owner.md").write_text("---\nname: owner\n---\n\nOwner.\n")
    (tmp_path / "glossary").mkdir()
    for number, (term, aliases) in enumerate(glossary):
        (tmp_path / f"glossary/t{number}.md").write_text(
            f"---\nterm: {term}\naliases: {json.dumps(aliases)}\n---\n\nA term.\n")
    (tmp_path / "src/demo").mkdir(parents=True)
    (tmp_path / "src/demo/api.py").write_text(source)
    (tmp_path / "src/demo/api.md").write_text(sidecar(entries))
    return tmp_path


def check(root, capsys):
    status = main(["check", "--root", str(root), "--json"])
    return status, json.loads(capsys.readouterr().out)["diagnostics"]


def codes(findings, code):
    return [f for f in findings if f["code"] == code]


def test_a_name_that_its_terms_identifier_gives_passes(tmp_path, capsys):
    root = make(tmp_path, "def load_goal(): pass\nclass PlanError: pass\nBLOCKED_BEGIN = 1\n",
                [("load_goal", "load goal"), ("PlanError", "PlanError"), ("BLOCKED_BEGIN", "BLOCKED BEGIN")])
    status, findings = check(root, capsys)
    assert status == 0 and codes(findings, "E025") == [], findings


def test_a_public_name_that_differs_from_its_terms_identifier_is_an_error(tmp_path, capsys):
    root = make(tmp_path, "def load_goal(): pass\n", [("load_goal", "load plan")])
    status, findings = check(root, capsys)
    [found] = codes(findings, "E025")
    assert status == 1
    assert (found["file"], found["line"]) == ("src/demo/api.md", 3)
    assert "load_goal" in found["message"] and "load_plan" in found["message"]


def test_the_spelling_and_case_of_a_term_stay_as_written(tmp_path, capsys):
    root = make(tmp_path, "BLOCKED_BEGIN = 1\n", [("BLOCKED_BEGIN", "blocked begin")])
    _, findings = check(root, capsys)
    [found] = codes(findings, "E025")
    assert "blocked_begin" in found["message"]


@pytest.mark.parametrize("term", ["load-goal", "load goal!", "2nd goal", "load  goal", " load goal"])
def test_a_term_that_is_not_letters_digits_and_spaces_names_no_symbol(tmp_path, capsys, term):
    root = make(tmp_path, "def load_goal(): pass\n", [("load_goal", term)])
    status, findings = check(root, capsys)
    [found] = codes(findings, "E025")
    assert status == 1 and "names no symbol" in found["message"]


def test_a_member_is_its_parents_identifier_a_dot_and_its_own_term(tmp_path, capsys):
    source = "class GitHub:\n    def snapshot(self): pass\n"
    ok = make(tmp_path / "ok", source, [("GitHub", "GitHub"), ("GitHub.snapshot", "GitHub snapshot")])
    assert codes(check(ok, capsys)[1], "E025") == []
    bad = make(tmp_path / "bad", source, [("GitHub", "GitHub"), ("GitHub.snapshot", "GitHub photo")])
    [found] = codes(check(bad, capsys)[1], "E025")
    assert "GitHub.photo" in found["message"]
    loose = make(tmp_path / "loose", source, [("GitHub", "GitHub"), ("GitHub.snapshot", "snapshot")])
    [found] = codes(check(loose, capsys)[1], "E025")
    assert "GitHub" in found["message"]


def test_a_private_name_is_not_checked(tmp_path, capsys):
    source = "def _helper(): pass\ndef shown(): pass\n"
    root = make(tmp_path, source, [("_helper", "anything at all"), ("shown", "shown")],
                glossary=[("shown", [])])
    status, findings = check(root, capsys)
    assert status == 0 and codes(findings, "E025") == [] and codes(findings, "W033") == []


def test_words_that_no_approved_term_contains_make_one_summary_warning(tmp_path, capsys):
    source = "def load_goal(): pass\ndef save_plan(): pass\n"
    entries = [("load_goal", "load goal"), ("save_plan", "save plan")]
    root = make(tmp_path / "gap", source, entries, glossary=[("goal", [])])
    status, findings = check(root, capsys)
    [found] = codes(findings, "W033")
    assert status == 0 and found["file"] == "ubiq.yaml"
    assert "3 words" in found["message"] and "load, plan, save" in found["message"]
    full = make(tmp_path / "full", source, entries, glossary=[("load goal", []), ("save plan", [])])
    assert codes(check(full, capsys)[1], "W033") == []


def test_a_symbol_whose_term_is_an_alias_is_reported_with_its_canonical_term(tmp_path, capsys):
    root = make(tmp_path, "def cmd(): pass\n", [("cmd", "cmd")], glossary=[("command", ["cmd"])])
    status, findings = check(root, capsys)
    [found] = codes(findings, "W034")
    assert status == 0 and codes(findings, "E025") == []
    assert (found["file"], found["line"]) == ("src/demo/api.md", 3)
    assert "command" in found["message"]


def test_a_word_that_differs_from_an_approved_word_only_in_case_is_approved(tmp_path, capsys):
    root = make(tmp_path, "def Goal(): pass\n", [("Goal", "Goal")], glossary=[("goal", [])])
    status, findings = check(root, capsys)
    assert status == 0 and codes(findings, "W033") == []


def test_a_private_member_of_a_public_class_is_not_checked(tmp_path, capsys):
    source = "class GitHub:\n    def _hidden(self): pass\n"
    root = make(tmp_path, source, [("GitHub", "GitHub"), ("GitHub._hidden", "anything at all")],
                glossary=[("GitHub", [])])
    status, findings = check(root, capsys)
    assert status == 0
    assert codes(findings, "E025") == [] and codes(findings, "W033") == []


def test_a_member_follows_the_whole_term_of_a_parent_with_several_words(tmp_path, capsys):
    source = "class load_goal:\n    def save(self): pass\n"
    ok = make(tmp_path / "ok", source, [("load_goal", "load goal"), ("load_goal.save", "load goal save")])
    assert codes(check(ok, capsys)[1], "E025") == []
    bad = make(tmp_path / "bad", source, [("load_goal", "load goal"), ("load_goal.save", "load save")])
    [found] = codes(check(bad, capsys)[1], "E025")
    assert "load goal" in found["message"]


def test_a_canonical_term_is_not_reported_as_an_alias(tmp_path, capsys):
    root = make(tmp_path, "def command(): pass\n", [("command", "command")], glossary=[("command", ["cmd"])])
    status, findings = check(root, capsys)
    assert status == 0 and codes(findings, "W034") == []


@pytest.mark.repo
def test_this_repository_has_no_name_that_differs_from_its_term(capsys):
    status, findings = check(ROOT, capsys)
    assert status == 0
    assert codes(findings, "E025") == []
    [summary] = codes(findings, "W033")
    count, listed = summary["message"].split(" in public identifiers occur in no glossary term: ")
    assert int(count.split()[0]) == len(listed.split(", ")) > 0
