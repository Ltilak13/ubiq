"""`ubiq check`, the results file, and the scenario runner for records that cite tests (ubiq.proof)."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from test_record_scenarios import REVIEW, codes, repo

from ubiq.proof import CHECKS
from ubiq.scenarios import load_results

ROOT = Path(__file__).resolve().parents[1]


def plan_text(step):
    return ("---\nname: p\nstatus: active\nissue: 1\ntrunk: main\nsteps:\n"
            f"  a: {{issue: 6, requires: []{step}}}\n---\n")


def suite(root):
    (root / "tests").mkdir()
    (root / "tests/test_demo.py").write_text("def test_demo():\n    pass\n")


# -- ubiq check ------------------------------------------------------------------------

def test_a_cited_test_that_does_not_exist_is_e020(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=plan_text(", checks: [{tests/test_demo.py: [test_gone]}]"))
    [(name, message)] = codes(tmp_path, capsys, "E020")
    assert name == "p.md" and "step a cites tests/test_demo.py::test_gone" in message
    assert "names no test function test_gone" in message


def test_a_cited_test_that_exists_passes(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=plan_text(", checks: [{tests/test_demo.py: [test_demo]}]"),
         feature_record="checks: [{tests/test_demo.py: [test_demo]}]\n")
    assert codes(tmp_path, capsys, "E020") == []


def step_with_edits(edits, checks="    checks:\n      - tests/test_demo.py:\n          - test_demo\n"):
    return ("---\nname: p\nstatus: active\nissue: 1\ntrunk: main\nsteps:\n  a:\n    issue: 6\n    requires: []\n"
            f"{checks}{edits}---\n")


STRAY = "    edits:\n      - test: tests/test_demo.py::test_gone\n        why: Reworded.\n"


def test_an_edits_entry_for_a_test_the_record_does_not_cite_is_e020_at_the_entry(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=step_with_edits(STRAY))
    [(name, message)] = codes(tmp_path, capsys, "E020")
    assert name == "p.md" and message.endswith("update `edits:` in plans/p.md:14")
    assert "step a has an edits entry for tests/test_demo.py::test_gone" in message
    assert "cite it in `checks:` or remove the entry" in message


def test_an_edits_entry_for_a_cited_test_is_clean(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=step_with_edits(
        "    edits:\n      - test: tests/test_demo.py::test_demo\n        why: Reworded.\n"))
    assert codes(tmp_path, capsys, "E020") == []


def test_an_edits_entry_on_a_step_with_no_checks_is_e020(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=step_with_edits(STRAY, checks=""))
    [(_, message)] = codes(tmp_path, capsys, "E020")
    assert "step a has an edits entry for tests/test_demo.py::test_gone" in message


def test_only_the_edits_entries_the_record_does_not_cite_are_e020(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=step_with_edits(
        "    edits:\n      - test: tests/test_demo.py::test_demo\n        why: Reworded.\n"
        "      - test: tests/test_demo.py::test_other\n        why: Reworded.\n"))
    [(_, message)] = codes(tmp_path, capsys, "E020")
    assert "test_other" in message and message.endswith(":16")


def test_an_edits_entry_for_a_test_the_feature_does_not_cite_is_e020(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, feature_record="edits:\n  - test: tests/test_demo.py::test_gone\n    why: Reworded.\n")
    [(name, message)] = codes(tmp_path, capsys, "E020")
    assert name == "demo.md" and "feature demo has an edits entry for tests/test_demo.py::test_gone" in message
    assert message.endswith("update `edits:` in features/demo.md:6")
    repo_clean = "checks:\n  - tests/test_demo.py:\n      - test_demo\nedits:\n  - test: tests/test_demo.py::test_demo\n    why: Reworded.\n"
    (tmp_path / "features/demo.md").write_text(
        f"---\nname: demo\nstatus: planned\nsummary: A demo.\n{repo_clean}---\n")
    assert codes(tmp_path, capsys, "E020") == []


def test_an_edits_entry_for_a_test_the_criterion_does_not_cite_is_e020(tmp_path, capsys):
    suite(tmp_path)
    (tmp_path / "goals").mkdir()
    (tmp_path / "ubiq.yaml").write_text(
        'glossary: []\ndocs: []\nsync:\n  repo: o/r\n  records:\n    - {glob: "goals/*-goal.md", kind: goal}\n')
    (tmp_path / "goals/demo-goal.md").write_text(
        "---\nname: demo-goal\nstatus: active\ncriteria:\n  AC1:\n    issues: [5]\n"
        "    checks:\n      - tests/test_demo.py:\n          - test_demo\n"
        "    edits:\n      - test: tests/test_demo.py::test_gone\n        why: Reworded.\n---\n\n1. AC1: Text.\n")
    [(name, message)] = codes(tmp_path, capsys, "E020")
    assert name == "demo-goal.md" and "criterion AC1 has an edits entry for tests/test_demo.py::test_gone" in message
    assert message.endswith("update `edits:` in goals/demo-goal.md:11")


def test_a_done_step_with_cited_tests_needs_no_review(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=plan_text(", checks: [{tests/test_demo.py: [test_demo]}], status: done"))
    assert codes(tmp_path, capsys, "W011") == [] and codes(tmp_path, capsys, "W014") == []


def review(extra=""):
    return f", status: done, review: {{by: L, note: n, at: {REVIEW['at']}, date: 2026-12-01{extra}}}"


def test_a_review_alone_must_say_why_no_test_can_prove_it(tmp_path, capsys):
    repo(tmp_path, plan_text=plan_text(review()))
    [(name, message)] = codes(tmp_path, capsys, "W014")
    assert name == "p.md" and "step a is proved by a review alone" in message
    (tmp_path / "plans/p.md").write_text(plan_text(review(", untestable: it needs a person's judgment")))
    assert codes(tmp_path, capsys, "W014") == []


def test_a_criterion_met_by_a_review_alone_is_w014(tmp_path, capsys):
    (tmp_path / "goals").mkdir()
    (tmp_path / "goals/demo-goal.md").write_text(
        "---\nname: demo-goal\nstatus: active\ncriteria:\n  AC1:\n    assessment: met\n"
        "    support: [{feature: demo, implementation: {path: x.py, anchor: x}, check: {path: x.py, anchor: x}}]\n"
        f"    gap: None.\n    review: {{by: L, note: n, at: {REVIEW['at']}, date: 2026-12-01}}\n---\n\n"
        "1. AC1: Text.\n")
    (tmp_path / "ubiq.yaml").write_text(
        'glossary: []\ndocs: []\nsync:\n  repo: o/r\n  records:\n    - {glob: "goals/*-goal.md", kind: goal}\n')
    [(name, message)] = codes(tmp_path, capsys, "W014")
    assert name == "demo-goal.md" and "criterion AC1 is proved by a review alone" in message


def test_a_met_criterion_gives_its_reason_on_the_criterion_not_the_review(tmp_path, capsys):
    (tmp_path / "goals").mkdir()
    (tmp_path / "ubiq.yaml").write_text(
        'glossary: []\ndocs: []\nsync:\n  repo: o/r\n  records:\n    - {glob: "goals/*-goal.md", kind: goal}\n')
    support = "    support: [{feature: demo, implementation: {path: x.py, anchor: x}, check: {path: x.py, anchor: x}}]\n"
    review = "    review: {by: L, note: n, at: " + REVIEW["at"] + ", date: 2026-12-01"

    def write(reason, extra):
        (tmp_path / "goals/demo-goal.md").write_text(
            "---\nname: demo-goal\nstatus: active\ncriteria:\n  AC1:\n    assessment: met\n" + support
            + "    gap: None.\n" + reason + review + extra + "}\n---\n\n1. AC1: Text.\n")

    write("    untestable: It needs a person's judgment.\n", "")
    assert codes(tmp_path, capsys, "W014") == []
    write("", ", untestable: It needs a person's judgment.")
    [(name, message)] = codes(tmp_path, capsys, "W014")
    assert name == "demo-goal.md" and "criterion AC1 is proved by a review alone" in message


# -- results ---------------------------------------------------------------------------

def test_the_results_file_holds_every_test_outcome(tmp_path):
    (tmp_path / "test_demo.py").write_text("""
import pytest


def test_pass():
    pass

def test_fail():
    assert False

@pytest.mark.skip
def test_skip():
    pass

@pytest.mark.parametrize("n", [1, 2])
def test_many(n):
    pass
""")
    out = tmp_path / "results.json"
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "ubiq.pytest_plugin",
                    "--ubiq-results", str(out), "test_demo.py"], cwd=tmp_path, capture_output=True, check=False)
    checks = {row["test"]: row["outcome"] for row in json.loads(out.read_text())["checks"]}
    assert checks == {"test_demo.py::test_pass": "passed", "test_demo.py::test_fail": "failed",
                      "test_demo.py::test_skip": "skipped", "test_demo.py::test_many[1]": "passed",
                      "test_demo.py::test_many[2]": "passed"}


def write(tmp_path, checks, execution_error=False):
    path = tmp_path / "results.json"
    path.write_text(json.dumps({"version": 1, "results": [], "checks": checks,
                                "execution_error": execution_error}))
    return path


def test_load_results_reads_cited_test_outcomes(tmp_path):
    rows = [{"test": "t.py::a", "outcome": "passed"}, {"test": "t.py::b", "outcome": "failed"}]
    assert load_results(write(tmp_path, rows), tmp_path) == {(CHECKS, "t.py::a"): "passed",
                                                             (CHECKS, "t.py::b"): "failed"}


def test_an_execution_error_keeps_failures_and_withholds_passes(tmp_path):
    rows = [{"test": "t.py::a", "outcome": "passed"}, {"test": "t.py::b", "outcome": "failed"}]
    assert load_results(write(tmp_path, rows, True), tmp_path) == {(CHECKS, "t.py::a"): "error",
                                                                   (CHECKS, "t.py::b"): "failed"}


# -- the runner ------------------------------------------------------------------------

def runner_module():
    spec = importlib.util.spec_from_file_location("runner", ROOT / "scripts/run_sync_scenarios.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    return runner


def test_the_runner_runs_the_tests_that_records_cite(tmp_path, monkeypatch):
    runner = runner_module()
    suite(tmp_path)
    repo(tmp_path, plan_text=plan_text(", checks: [{tests/test_demo.py: [test_demo]}]"))
    assert runner.cited_checks(tmp_path) == ["tests/test_demo.py::test_demo"]
    seen = []

    def fake(command, **kwargs):
        seen.append(command)
        results = Path(command[command.index("--ubiq-results") + 1])
        results.write_text(json.dumps({"results": [], "checks": [{"test": "x", "outcome": "failed"}]}))
        results.with_suffix(".xml").write_text("<testsuites><testsuite><testcase><failure/>"
                                               "</testcase></testsuite></testsuites>")
        return SimpleNamespace(returncode=1)

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(runner.subprocess, "run", fake)
    monkeypatch.setattr(sys, "argv", ["runner", str(tmp_path / "results.json")])
    # A failed cited test is a failure the sync plans as a regression, not an execution error.
    assert runner.main() == 0
    assert "tests/test_demo.py::test_demo" in seen[0]
