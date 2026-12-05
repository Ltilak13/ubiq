"""A plan step that `advances` a goal criterion: integrity (E006) and the needs-attention signal."""
import json
from pathlib import Path

import pytest
from test_sync import READ, Fake, flags

from ubiq.cli import main
from ubiq.proof import CHECKS
from ubiq.sync import attention_actions, cmd_sync, drift

ROOT = Path(__file__).resolve().parents[1]
REVIEW = {"by": "Lucas", "note": "Read the diff.", "at": "a" * 40, "date": "2026-12-05"}
TEST = "tests/test_demo.py::test_demo"
ADVANCES = [{"goal": "demo-goal", "criterion": "AC1"}]
PROVED = {"status": "done", "review": REVIEW}
UNMET = {"assessment": "unassessed", "support": [], "gap": "g"}


def goal(**criterion):
    return {"name": "demo-goal", "path": "docs/goals/demo-goal.md", "criteria": {"AC1": criterion}, "text": {}}


def plan_record(**step):
    return {"name": "demo", "path": "docs/plans/demo.md", "status": "active", "issue": 10, "trunk": "main",
            "steps": {"first": {"requires": [], "advances": ADVANCES, **step}}}


def attention(step, criterion, results=None):
    return attention_actions([plan_record(**step)], [goal(**criterion)], "abc", results)


# -- the signal -----------------------------------------------------------------------------

def test_needs_attention_names_the_step_goal_criterion_and_proof_when_a_proved_step_leaves_the_criterion_unmet():
    [action] = attention(PROVED, UNMET)
    assert action["action"] == "needs-attention"
    assert (action["plan"], action["step"], action["goal"], action["criterion"]) == (
        "demo", "first", "demo-goal", "AC1")
    assert "Read the diff." in action["proof"]


def test_needs_attention_is_silent_when_the_criterion_is_held():
    assert attention(PROVED, {"assessment": "met", "support": []}) == []
    assert attention(PROVED, {"assessment": "deferred", "support": [], "gap": "later"}) == []
    cited = {"checks": [TEST]}
    assert attention(PROVED, cited, {(CHECKS, TEST): "passed"}) == []
    [action] = attention(PROVED, cited, {(CHECKS, TEST): "failed"})
    assert action["criterion"] == "AC1"


def test_needs_attention_is_silent_while_the_step_is_unproved():
    assert attention({}, UNMET) == []
    assert attention({"status": "done"}, UNMET) == []
    assert attention({"checks": [TEST]}, UNMET, {(CHECKS, TEST): "failed"}) == []


def test_a_step_proved_by_passing_results_needs_attention_for_an_unmet_criterion():
    [action] = attention({"checks": [TEST]}, UNMET, {(CHECKS, TEST): "passed"})
    assert action["step"] == "first" and TEST in action["proof"]


def test_a_step_without_advances_or_with_an_unknown_target_makes_no_signal():
    record = plan_record(**PROVED)
    del record["steps"]["first"]["advances"]
    assert attention_actions([record], [goal(**UNMET)]) == []
    unknown = [{"goal": "nowhere-goal", "criterion": "AC1"}, {"goal": "demo-goal", "criterion": "AC9"}]
    other = plan_record(**PROVED, advances=unknown)
    assert attention_actions([other], [goal(**UNMET)]) == []


# -- the signal is not drift ----------------------------------------------------------------

def write_repo(root, criterion="assessment: unassessed\n    support: []\n    gap: g\n"):
    (root / "goals").mkdir()
    (root / "plans").mkdir()
    (root / "goals/demo-goal.md").write_text(
        f"---\nname: demo-goal\nstatus: proposed\ncriteria:\n  AC1:\n    {criterion}---\n\n1. AC1: First.\n")
    (root / "plans/demo.md").write_text(
        "---\nname: demo\nstatus: active\nissue: 10\ntrunk: main\nsteps:\n  first:\n    requires: []\n"
        "    advances:\n      - goal: demo-goal\n        criterion: AC1\n    status: done\n"
        f"    review: {{by: Lucas, note: Read the diff., at: {'a' * 40}, date: '2026-12-05'}}\n---\n\nPlan.\n")
    (root / "ubiq.yaml").write_text(
        'sync:\n  repo: o/r\n  records:\n    - {glob: "goals/*-goal.md", kind: goal}\n'
        '    - {glob: "plans/*.md", kind: plan}\n')
    return root


def synced(root, **extra):
    snapshot = {READ: [{"number": 10, "state": "open", "body": "plan", "user": {"login": "x"}}]}
    return cmd_sync(flags(root, **extra), Fake(snapshot), 0)


@pytest.fixture
def token(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")


def test_dry_run_lists_needs_attention_and_prints_it_on_stderr(tmp_path, token, capsys):
    assert synced(write_repo(tmp_path)) == 0
    out = capsys.readouterr()
    assert "needs-attention" in {a["action"] for a in json.loads(out.out)}
    assert "needs attention: " in out.err and "demo/first" in out.err and "demo-goal AC1" in out.err


def test_drift_skips_needs_attention():
    listed = [{"action": "needs-attention", "plan": "demo", "step": "first"}, {"action": "noop"}]
    assert drift(listed) == []


def test_check_does_not_count_needs_attention_as_drift(tmp_path, token, capsys):
    (tmp_path / "held").mkdir()
    (tmp_path / "unheld").mkdir()
    held = write_repo(tmp_path / "held", "assessment: met\n    support: []\n")
    unheld = write_repo(tmp_path / "unheld")
    results = []
    for root in (held, unheld):
        code = synced(root, check=True)
        out = capsys.readouterr()
        results.append((code, out.out, out.err.count("drift:")))
    assert results[0] == results[1]
    code = synced(unheld, check=True)
    assert "needs attention: " in capsys.readouterr().err and code == results[0][0]


def test_the_baseline_comparison_does_not_count_needs_attention(tmp_path, token, capsys):
    root = write_repo(tmp_path)
    baseline = tmp_path / "base.json"
    for before in ("", json.dumps([{"action": "step-landed", "pr": 1}])):
        baseline.write_text(before)
        synced(root, check=True, baseline=str(baseline))
        assert "needs-attention" not in {a["action"] for a in json.loads(capsys.readouterr().out)}


def test_apply_does_not_exit_one_for_needs_attention(tmp_path, token, capsys):
    code = synced(write_repo(tmp_path), apply=True)
    out = capsys.readouterr()
    assert code == 0 and "needs attention: " in out.err
    assert json.loads(out.out)["warnings"] == []


def test_needs_attention_stops_when_the_criterion_is_met(tmp_path, token, capsys):
    synced(write_repo(tmp_path, "assessment: met\n    support: []\n"))
    out = capsys.readouterr()
    assert "needs-attention" not in out.out and "needs attention" not in out.err


# -- integrity (E006) -----------------------------------------------------------------------

def check_repo(root, entry):
    for name in ("plan.json", "tracking.json", "primitives.json"):
        (root / name).write_bytes((ROOT / ".ubiq/schemas" / name).read_bytes())
    (root / "goals").mkdir()
    (root / "plans").mkdir()
    (root / "goals/demo-goal.md").write_text(
        "---\nname: demo-goal\nstatus: proposed\ncriteria:\n  AC1:\n    assessment: unassessed\n"
        "    support: []\n    gap: g\n---\n\n1. AC1: First.\n")
    (root / "plans/demo.md").write_text(
        "---\nname: demo\nstatus: active\nissue: 10\ntrunk: main\nsteps:\n  first:\n    requires: []\n"
        f"    advances:\n{entry}---\n\nPlan.\n")
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "goals/*-goal.md", term_field: name, ns: goal}\n'
        '  - {glob: "plans/*.md", term_field: name, ns: plan}\ndocs: ["plans/*.md", "goals/*.md"]\n'
        'schemas:\n  - schema: plan.json\n    files: ["plans/*.md"]\n    format: frontmatter\n')


def e006(root, capsys):
    status = main(["check", "--root", str(root), "--json"])
    found = json.loads(capsys.readouterr().out)["diagnostics"]
    return status, [d for d in found if d["code"] == "E006"]


def test_an_advances_entry_that_resolves_passes(tmp_path, capsys):
    check_repo(tmp_path, "      - goal: demo-goal\n        criterion: AC1\n")
    assert e006(tmp_path, capsys) == (0, [])


def test_a_missing_goal_is_e006_at_the_goal_field(tmp_path, capsys):
    check_repo(tmp_path, "      - goal: nowhere-goal\n        criterion: AC1\n")
    status, [error] = e006(tmp_path, capsys)
    assert status == 1 and error["file"].endswith("plans/demo.md")
    assert error["line"] == 10 and "nowhere-goal" in error["message"]


def test_a_missing_criterion_is_e006_at_the_entry(tmp_path, capsys):
    check_repo(tmp_path, "      - criterion: AC9\n        goal: demo-goal\n")
    status, [error] = e006(tmp_path, capsys)
    assert status == 1 and error["file"].endswith("plans/demo.md")
    assert error["line"] == 10 and "AC9" in error["message"] and "demo-goal" in error["message"]


def test_each_entry_is_checked_at_its_own_line(tmp_path, capsys):
    check_repo(tmp_path, "      - goal: demo-goal\n        criterion: AC1\n"
                         "      - goal: demo-goal\n        criterion: AC8\n")
    [error] = e006(tmp_path, capsys)[1]
    assert error["line"] == 12 and "AC8" in error["message"]


@pytest.mark.parametrize("entry", ["      - goal: demo-goal\n", "      - criterion: AC1\n",
                                   "      - {goal: demo-goal, criterion: AC1, extra: 1}\n"])
def test_an_incomplete_entry_fails_the_schema(tmp_path, entry):
    check_repo(tmp_path, entry)
    assert main(["check", "--root", str(tmp_path)]) == 1
