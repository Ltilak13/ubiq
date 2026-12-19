"""CI fails when a pull request edits or deletes a cited test without changing the record that cites it."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import cited_test_edits
from conftest import git

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.schemas import bound_schema

CONFIG = 'sync:\n  repo: o/r\n  records:\n    - {glob: "plans/*.md", kind: plan}\n'
TESTS = """import pytest


@pytest.mark.slow
def test_cited():
    assert 1 + 1 == 2


def test_other():
    assert True
"""


def plan(note=""):
    return ("---\nname: p\nstatus: active\ntrunk: main\nsteps:\n"
            f"  a: {{requires: [], checks: [tests/test_demo.py::test_cited]{note}}}\n"
            "  b: {requires: []}\n---\n")


def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    (tmp_path / "ubiq.yaml").write_text(CONFIG)
    (tmp_path / "plans").mkdir()
    (tmp_path / "plans/p.md").write_text(plan())
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_demo.py").write_text(TESTS)
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "base")
    return tmp_path, git(tmp_path, "rev-parse", "HEAD")


def change(root, path, text):
    (root / path).write_text(text)
    git(root, "commit", "-qam", "change")


VIOLATION = [("plans/p.md", "step a", "tests/test_demo.py::test_cited")]


def test_editing_a_cited_test_fails(tmp_path):
    root, base = repo(tmp_path)
    change(root, "tests/test_demo.py", TESTS.replace("1 + 1 == 2", "True"))
    assert cited_test_edits.findings(root, base) == VIOLATION
    assert cited_test_edits.main(["--root", str(root), base]) == 1


def test_editing_a_cited_tests_decorator_fails(tmp_path):
    root, base = repo(tmp_path)
    change(root, "tests/test_demo.py", TESTS.replace("@pytest.mark.slow", "@pytest.mark.skip"))
    assert cited_test_edits.findings(root, base) == VIOLATION


def test_deleting_a_cited_test_or_its_file_fails(tmp_path):
    root, base = repo(tmp_path)
    change(root, "tests/test_demo.py", TESTS.split("@pytest")[0] + TESTS.split("\n\n\n")[-1])
    assert cited_test_edits.findings(root, base) == VIOLATION
    git(root, "rm", "-q", "tests/test_demo.py")
    git(root, "commit", "-qm", "delete")
    assert cited_test_edits.findings(root, base) == VIOLATION


def test_other_tests_in_the_same_file_may_change(tmp_path):
    root, base = repo(tmp_path)
    change(root, "tests/test_demo.py", TESTS.replace("assert True", "assert 2") + "\n\ndef test_new():\n    pass\n")
    assert cited_test_edits.findings(root, base) == []
    assert cited_test_edits.main(["--root", str(root), base]) == 0


def test_changing_the_citing_record_too_passes(tmp_path):
    root, base = repo(tmp_path)
    (root / "tests/test_demo.py").write_text(TESTS.replace("1 + 1 == 2", "True"))
    change(root, "plans/p.md", plan(", status: active"))
    assert cited_test_edits.findings(root, base) == []


def test_changing_another_record_in_the_same_file_does_not_pass(tmp_path):
    root, base = repo(tmp_path)
    (root / "tests/test_demo.py").write_text(TESTS.replace("1 + 1 == 2", "True"))
    change(root, "plans/p.md", plan().replace("b: {requires: []}", "b: {requires: [], priority: P1}"))
    assert cited_test_edits.findings(root, base) == VIOLATION



def test_an_edit_on_the_base_after_the_branch_point_is_not_the_changes(tmp_path):
    root, _ = repo(tmp_path)
    work = git(root, "rev-parse", "--abbrev-ref", "HEAD")
    git(root, "checkout", "-qb", "base")
    change(root, "tests/test_demo.py", TESTS.replace("1 + 1 == 2", "2 + 2 == 4"))
    git(root, "checkout", "-q", work)
    assert cited_test_edits.findings(root, "base") == []


def ack(test="tests/test_demo.py::test_cited"):
    return f", edits: [{{test: {test}, why: call form changed}}]"


def test_an_edits_entry_for_the_edited_test_passes_without_a_rename(tmp_path):
    root, base = repo(tmp_path)
    (root / "tests/test_demo.py").write_text(TESTS.replace("1 + 1 == 2", "True"))
    change(root, "plans/p.md", plan(ack()))
    assert cited_test_edits.findings(root, base) == []
    assert cited_test_edits.main(["--root", str(root), base]) == 0


def test_the_edit_without_an_edits_entry_still_fails(tmp_path):
    root, base = repo(tmp_path)
    change(root, "tests/test_demo.py", TESTS.replace("1 + 1 == 2", "True"))
    assert cited_test_edits.findings(root, base) == VIOLATION
    assert cited_test_edits.main(["--root", str(root), base]) == 1


def test_an_edits_entry_for_a_test_the_change_does_not_edit_is_reported(tmp_path, capsys):
    root, base = repo(tmp_path)
    change(root, "plans/p.md", plan(ack()))
    assert cited_test_edits.main(["--root", str(root), base]) == 1
    assert "does not edit" in capsys.readouterr().out


def test_an_edits_entry_does_not_cover_another_cited_test(tmp_path):
    root, base = repo(tmp_path)
    (root / "plans/p.md").write_text(
        plan().replace("test_cited]", "test_cited, tests/test_demo.py::test_other]"))
    git(root, "commit", "-qam", "cite both")
    base = git(root, "rev-parse", "HEAD")
    (root / "tests/test_demo.py").write_text(TESTS.replace("1 + 1 == 2", "True").replace("assert True", "assert 2"))
    change(root, "plans/p.md", plan(ack()).replace("test_cited]", "test_cited, tests/test_demo.py::test_other]"))
    assert cited_test_edits.findings(root, base) == [("plans/p.md", "step a", "tests/test_demo.py::test_other")]


def test_an_edits_entry_for_a_test_the_record_does_not_cite_is_reported(tmp_path, capsys):
    root, base = repo(tmp_path)
    (root / "tests/test_demo.py").write_text(TESTS.replace("assert True", "assert 2"))
    change(root, "plans/p.md", plan(ack("tests/test_demo.py::test_other")))
    assert cited_test_edits.main(["--root", str(root), base]) == 1
    assert "does not cite" in capsys.readouterr().out


def test_an_edits_entry_from_an_earlier_change_is_reported_when_the_record_changes(tmp_path, capsys):
    root, _ = repo(tmp_path)
    (root / "tests/test_demo.py").write_text(TESTS.replace("1 + 1 == 2", "True"))
    change(root, "plans/p.md", plan(ack()))
    base = git(root, "rev-parse", "HEAD")
    change(root, "tests/test_demo.py", (root / "tests/test_demo.py").read_text() + "\n\ndef test_new():\n    pass\n")
    assert cited_test_edits.main(["--root", str(root), base]) == 0
    change(root, "plans/p.md", plan(ack() + ", priority: P1"))
    assert cited_test_edits.main(["--root", str(root), base]) == 1
    assert "earlier change" in capsys.readouterr().out
    change(root, "plans/p.md", plan(", priority: P1"))
    assert cited_test_edits.main(["--root", str(root), base]) == 0


def test_a_second_edit_to_the_same_test_replaces_the_earlier_entry(tmp_path, capsys):
    root, _ = repo(tmp_path)
    (root / "tests/test_demo.py").write_text(TESTS.replace("1 + 1 == 2", "True"))
    change(root, "plans/p.md", plan(ack()))
    base = git(root, "rev-parse", "HEAD")
    change(root, "tests/test_demo.py", (root / "tests/test_demo.py").read_text().replace("True", "not False"))
    assert cited_test_edits.findings(root, base) == VIOLATION  # the earlier entry does not cover this edit
    change(root, "plans/p.md", plan(ack().replace("call form changed", "second edit")))
    assert cited_test_edits.main(["--root", str(root), base]) == 0
    assert capsys.readouterr().out == ""


def test_the_repository_schemas_accept_edits_on_a_step_a_criterion_and_a_feature():
    index = Index(load_config(ROOT))
    entry = [{"test": "tests/test_demo.py::test_cited", "why": "call form changed"}]
    cases = {
        "plan": {"name": "p", "status": "active", "steps": {"a": {"requires": [], "checks": [entry[0]["test"]], "edits": entry}}},
        "goal": {"name": "g", "status": "active", "summary": "s",
                 "criteria": {"AC1": {"checks": [entry[0]["test"]], "edits": entry}}},
        "feature": {"name": "f", "requires": [], "codes": [], "config": [], "docs": "docs/x.md", "summary": "s", "checks": [entry[0]["test"]], "edits": entry},
    }
    for name, record in cases.items():
        validator = bound_schema(f".ubiq/schemas/{name}.yaml", index)[2]
        assert list(validator.iter_errors(record)) == [], name
        record_with_gap = json.loads(json.dumps(record).replace("call form changed", " "))
        assert list(validator.iter_errors(record_with_gap)), name


def test_a_record_that_moved_to_another_folder_keeps_its_earlier_entries_without_a_report(tmp_path):
    root, base = repo(tmp_path)
    (root / "ubiq.yaml").write_text(CONFIG.replace("plans/*.md", "plans/**/*.md"))
    git(root, "commit", "-qam", "match plans in subfolders")
    base = git(root, "rev-parse", "HEAD")
    note = ", edits: [{test: 'tests/test_demo.py::test_cited', why: earlier}]"
    (root / "plans/p.md").write_text(plan(note))
    git(root, "commit", "-qam", "acknowledge an earlier edit")
    base = git(root, "rev-parse", "HEAD")
    (root / "plans/done").mkdir()
    git(root, "mv", "plans/p.md", "plans/done/p.md")
    git(root, "commit", "-qm", "move the finished plan")
    assert cited_test_edits.review(root, base) == ([], [])
