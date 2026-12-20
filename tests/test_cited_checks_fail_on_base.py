"""A test that a pull request newly cites in `checks:` must not already pass at the merge base."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import cited_checks_fail_on_base as script
from conftest import git

CONFIG = 'sync:\n  repo: o/r\n  records:\n    - {glob: "plans/*.md", kind: plan}\n'


def plan(steps):
    body = "".join(f"  {name}:\n    requires: []\n" + (f"    checks: {checks}\n" if checks else "")
                   for name, checks in steps.items())
    return f"---\nname: demo\nstatus: active\nsteps:\n{body}---\n"


def commit(root, files, message):
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    git(root, "add", ".")
    git(root, "commit", "-qm", message)


def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    commit(tmp_path, {
        "ubiq.yaml": CONFIG,
        "tests/test_a.py": "def test_old():\n    assert True\n\ndef test_red():\n    assert False\n",
        "plans/demo.md": plan({"one": ["tests/test_a.py::test_old"], "two": None}),
    }, "base")
    git(tmp_path, "checkout", "-qb", "work")
    return tmp_path


def test_newly_cited_ids_compare_each_record_at_base_and_head(tmp_path):
    root = repo(tmp_path)
    commit(root, {"plans/demo.md": plan({
        "one": ["tests/test_a.py::test_old"],  # cited before: not new
        "two": ["tests/test_a.py::test_old", "tests/test_a.py::test_new"],  # test_new: absent at base
    })}, "cite")
    ran = []
    assert script.passing_at_base(root, "main", run=lambda base_root, node: ran.append(node) or True) == [
        ("plans/demo.md", "step two", "tests/test_a.py::test_old")]
    assert ran == ["tests/test_a.py::test_old"]


def test_a_newly_cited_test_that_passes_at_the_base_fails(tmp_path):
    root = repo(tmp_path)
    commit(root, {
        "tests/test_a.py": "def test_old():\n    assert True\n\ndef test_red():\n    assert True\n\n"
                           "def test_new():\n    assert True\n",
        "plans/demo.md": plan({"one": ["tests/test_a.py::test_old"], "two": [
            "tests/test_a.py::test_old",  # passes at base: proves nothing
            "tests/test_a.py::test_red",  # fails at base: a real proof
            "tests/test_a.py::test_new",  # absent at base: new, so it passes this check
        ]}),
    }, "work")
    ran = []

    def run(base_root, node):
        ran.append(node)
        assert (base_root / "tests/test_a.py").read_text().count("def test_") == 2  # the base tree
        return node.endswith("test_old")

    assert script.passing_at_base(root, "main", run=run) == [
        ("plans/demo.md", "step two", "tests/test_a.py::test_old")]
    assert ran == ["tests/test_a.py::test_old", "tests/test_a.py::test_red"]


def test_main_runs_the_cited_tests_at_the_base_with_pytest(tmp_path, capsys):
    root = repo(tmp_path)
    commit(root, {"plans/demo.md": plan({"one": ["tests/test_a.py::test_old"],
                                         "two": ["tests/test_a.py::test_red"]})}, "red")
    assert script.main(["--root", str(root), "main"]) == 0
    commit(root, {"plans/demo.md": plan({"one": ["tests/test_a.py::test_old"],
                                         "two": ["tests/test_a.py::test_red", "tests/test_a.py::test_old"]})}, "old")
    assert script.main(["--root", str(root), "main"]) == 1
    assert "plans/demo.md step two cites tests/test_a.py::test_old" in capsys.readouterr().out


GOAL_CONFIG = CONFIG + '    - {glob: "goals/*-goal.md", kind: goal}\n'


def goal(criterion):
    return f"---\nname: demo-goal\nstatus: active\nsummary: s\ncriteria:\n  AC1:\n{criterion}---\n"


def supported(anchor):
    return ("    assessment: partial\n    support:\n      - feature: f\n"
            "        implementation: {path: src/f.py, anchor: x}\n"
            f"        check: {{path: tests/test_a.py, anchor: '{anchor}'}}\n    gap: g\n")


def goal_repo(tmp_path, base_criterion):
    root = repo(tmp_path)
    git(root, "checkout", "-q", "main")
    commit(root, {"ubiq.yaml": GOAL_CONFIG, "goals/demo-goal.md": goal(base_criterion)}, "goal")
    git(root, "checkout", "-q", "work")
    git(root, "merge", "-q", "main")
    return root


def test_a_goal_criterion_may_newly_cite_a_test_that_passes_at_the_base(tmp_path):
    root = goal_repo(tmp_path, "    assessment: unassessed\n")  # no support: the criterion never cited the test
    commit(root, {"goals/demo-goal.md": goal("    checks: [tests/test_a.py::test_old]\n")}, "cite")
    ran = []
    assert script.passing_at_base(root, "main", run=lambda base_root, node: ran.append(node) or True) == []
    assert ran == []  # a goal criterion records the state of the repository: the base is not asked


def test_a_plan_step_that_cites_the_same_passing_test_still_fails(tmp_path):
    root = goal_repo(tmp_path, "    assessment: unassessed\n")
    commit(root, {"goals/demo-goal.md": goal("    checks: [tests/test_a.py::test_old]\n"),
                  "plans/demo.md": plan({"one": ["tests/test_a.py::test_old"],
                                         "two": ["tests/test_a.py::test_old"]})}, "cite")
    assert script.passing_at_base(root, "main", run=lambda base_root, node: True) == [
        ("plans/demo.md", "step two", "tests/test_a.py::test_old")]


def test_a_feature_that_cites_a_passing_test_still_fails(tmp_path):
    root = goal_repo(tmp_path, "    assessment: unassessed\n")
    git(root, "checkout", "-q", "main")
    commit(root, {"ubiq.yaml": GOAL_CONFIG + '    - {glob: "features/*.md", kind: feature}\n',
                  "features/f.md": "---\nname: f\n---\n"}, "feature")
    git(root, "checkout", "-q", "work")
    git(root, "merge", "-q", "main")
    commit(root, {"features/f.md": "---\nname: f\nchecks: [tests/test_a.py::test_old]\n---\n"}, "cite")
    assert script.passing_at_base(root, "main", run=lambda base_root, node: True) == [
        ("features/f.md", "feature f", "tests/test_a.py::test_old")]


def test_a_record_that_only_moved_to_another_folder_cites_nothing_new(tmp_path):
    root = repo(tmp_path)
    commit(root, {"ubiq.yaml": CONFIG.replace("plans/*.md", "plans/**/*.md")}, "match subfolders")
    git(root, "checkout", "-q", "main")
    git(root, "merge", "-q", "work")
    git(root, "checkout", "-q", "work")
    (root / "plans/done").mkdir()
    git(root, "mv", "plans/demo.md", "plans/done/demo.md")
    git(root, "commit", "-qm", "move the finished plan")
    ran = []
    assert script.passing_at_base(root, "main", run=lambda base_root, node: ran.append(node) or True) == []
    assert ran == []
