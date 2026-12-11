"""CI fails when a pull request edits or deletes a cited test without changing the record that cites it."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import cited_test_edits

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


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout.strip()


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
