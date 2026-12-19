"""A plan step that `advances` a goal criterion: integrity (E006) and the needs-attention signal."""
import json
from pathlib import Path

import pytest
from test_sync import READ, Fake, flags

from ubiq.advances import needs_attention
from ubiq.cli import main
from ubiq.tracking.sync import cmd_sync, drift

ROOT = Path(__file__).resolve().parents[1]
TEST = "tests/test_demo.py::test_demo"
SHA = "a" * 40
UNMET = "assessment: unassessed\n    support: []\n    gap: g\n"
MET = f"assessment: met\n    support: []\n    gap: g\n    review: {{by: Lucas, note: ok, at: {SHA}, date: '2026-12-05'}}\n"
DEFERRED = "assessment: deferred\n    support: []\n    gap: later\n"
CITED = f"checks:\n      - {TEST}\n"
REVIEWED = f"    status: done\n    review: {{by: Lucas, note: Read the diff., at: {SHA}, date: '2026-12-05'}}\n"
CHECKED = f"    checks:\n      - {TEST}\n"


def write_repo(root, criterion=UNMET, step=REVIEWED, advances="goal: demo-goal\n        criterion: AC1"):
    (root / "goals").mkdir()
    (root / "plans").mkdir()
    (root / "goals/demo-goal.md").write_text(
        f"---\nname: demo-goal\nstatus: proposed\ncriteria:\n  AC1:\n    {criterion}---\n\n1. AC1: First.\n")
    (root / "plans/demo.md").write_text(
        "---\nname: demo\nstatus: active\nissue: 10\ntrunk: main\nsteps:\n  first:\n    requires: []\n"
        f"    advances:\n      - {advances}\n{step}  second:\n    requires: []\n---\n\nPlan.\n")
    (root / "ubiq.yaml").write_text(
        'sync:\n  repo: o/r\n  records:\n    - {glob: "goals/*-goal.md", kind: goal}\n'
        '    - {glob: "plans/*.md", kind: plan}\n')
    return root


def results_file(root, outcome):
    path = root / "results.json"
    path.write_text(json.dumps({"version": 1, "results": [], "checks": [{"test": TEST, "outcome": outcome}]}))
    return str(path)


def synced(root, **extra):
    snapshot = {READ: [{"number": 10, "state": "open", "body": "plan", "user": {"login": "x"}}]}
    return cmd_sync(flags(root, **extra), Fake(snapshot), 0)


def attention(root, capsys, **extra):
    synced(root, **extra)
    return [a for a in json.loads(capsys.readouterr().out) if a["action"] == "needs-attention"]


@pytest.fixture
def token(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")


# -- the signal -----------------------------------------------------------------------------

def test_needs_attention_names_the_step_goal_criterion_and_proof_when_a_proved_step_leaves_the_criterion_unmet(
        tmp_path, token, capsys):
    [action] = attention(write_repo(tmp_path), capsys)
    assert (action["plan"], action["step"], action["goal"], action["criterion"]) == (
        "demo", "first", "demo-goal", "AC1")
    assert "Read the diff." in action["proof"]
    synced(tmp_path)
    err = capsys.readouterr().err
    assert "needs attention: step demo/first" in err and "demo-goal AC1" in err


def test_needs_attention_is_silent_when_the_criterion_is_held(tmp_path, token, capsys):
    for number, held in enumerate((MET, DEFERRED)):
        root = tmp_path / str(number)
        root.mkdir()
        assert attention(write_repo(root, held), capsys) == []


def test_passing_checks_hold_a_criterion_and_a_failing_one_does_not(tmp_path, token, capsys):
    cited = tmp_path / "cited"
    cited.mkdir()
    write_repo(cited, CITED, CHECKED)
    assert attention(cited, capsys, results=results_file(tmp_path, "passed")) == []
    assert attention(cited, capsys, results=results_file(tmp_path, "failed")) == []  # the step is unproved too
    review = tmp_path / "review"
    review.mkdir()
    write_repo(review, CITED, REVIEWED)
    [action] = attention(review, capsys, results=results_file(tmp_path, "failed"))
    assert action["criterion"] == "AC1"


def test_needs_attention_is_silent_while_the_criterion_has_no_results(tmp_path, token, capsys):
    assert attention(write_repo(tmp_path, CITED, REVIEWED), capsys) == []


def test_needs_attention_counts_a_step_proved_by_passing_results(tmp_path, token, capsys):
    [action] = attention(write_repo(tmp_path, step=CHECKED), capsys, results=results_file(tmp_path, "passed"))
    assert TEST in action["proof"]


def test_needs_attention_is_silent_while_the_step_is_unproved(tmp_path, token, capsys):
    for number, step in enumerate(("", "    status: done\n", CHECKED)):
        root = tmp_path / str(number)
        root.mkdir()
        assert attention(write_repo(root, step=step), capsys) == []
    root = tmp_path / "failed"
    root.mkdir()
    assert attention(write_repo(root, step=CHECKED), capsys, results=results_file(tmp_path, "failed")) == []


def test_an_unknown_goal_or_criterion_makes_no_signal():
    review = {"by": "Lucas", "note": "ok", "at": SHA, "date": "2026-12-05"}
    plans = [{"name": "demo", "path": "plans/demo.md", "status": "active", "steps": {"first": {
        "status": "done", "review": review,
        "advances": [{"goal": "nowhere-goal", "criterion": "AC1"}, {"goal": "demo-goal", "criterion": "AC9"}]}}}]
    goals = [{"name": "demo-goal", "path": "goals/demo-goal.md", "criteria": {"AC1": {}}}]
    assert needs_attention(plans, goals, None) == []
    plans[0]["steps"]["first"]["advances"] = [{"goal": "demo-goal", "criterion": "AC1"}]
    [action] = needs_attention(plans, goals, None)
    assert action["proof"] == f"Review by Lucas at {SHA}: ok"
    goals[0]["criteria"]["AC1"] = {"assessment": "deferred"}
    assert needs_attention(plans, goals, None) == []
    goals[0]["criteria"]["AC1"] = {}
    del plans[0]["steps"]["first"]["review"]
    assert needs_attention(plans, goals, None) == []


# -- the signal is not drift ----------------------------------------------------------------

def test_drift_skips_needs_attention():
    assert drift([{"action": "needs-attention", "plan": "demo", "step": "first"}, {"action": "noop"}]) == []


def test_check_does_not_count_needs_attention_as_drift(tmp_path, token, capsys):
    root = write_repo(tmp_path)
    synced(root)
    listed = json.loads(capsys.readouterr().out)
    assert any(a["action"] == "needs-attention" for a in listed)
    code = synced(root, check=True)
    out = capsys.readouterr()
    assert json.loads(out.out) == drift(listed) and code == 1
    assert f"drift: {len(drift(listed))} difference(s)" in out.err and "needs attention: " in out.err


def test_the_baseline_comparison_does_not_count_needs_attention(tmp_path, token, capsys):
    root = write_repo(tmp_path)
    baseline = tmp_path / "base.json"
    for before in ("", json.dumps([{"action": "step-landed", "pr": 1}])):
        baseline.write_text(before)
        synced(root, check=True, baseline=str(baseline))
        out = capsys.readouterr()
        assert "needs-attention" not in out.out and "already on the base" not in out.err


def test_apply_does_not_exit_one_for_needs_attention(tmp_path, token, capsys, monkeypatch):
    monkeypatch.setattr("ubiq.tracking.github.GitHub.apply", lambda self, actions, done: None)
    code = synced(write_repo(tmp_path), apply=True)
    out = capsys.readouterr()
    assert code == 0 and "needs attention: " in out.err
    assert json.loads(out.out)["warnings"] == []


# -- integrity (E006) -----------------------------------------------------------------------

def check_repo(root, entry):
    for name in ("plan.yaml", "tracking.yaml", "primitives.yaml"):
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
        'schemas:\n  - schema: plan.yaml\n    files: ["plans/*.md"]\n    format: frontmatter\n')


def e006(root, capsys):
    status = main(["check", "--root", str(root), "--json"])
    found = json.loads(capsys.readouterr().out)["diagnostics"]
    return status, [d for d in found if d["code"] == "E006"]


def test_an_advances_entry_that_resolves_passes(tmp_path, capsys):
    check_repo(tmp_path, "      - goal: demo-goal\n        criterion: AC1\n")
    assert e006(tmp_path, capsys) == (0, [])


def test_a_missing_goal_is_e006_at_the_goal_field(tmp_path, capsys):
    check_repo(tmp_path, "      - criterion: AC1\n        goal: nowhere-goal\n")
    status, [error] = e006(tmp_path, capsys)
    assert status == 1 and error["file"].endswith("plans/demo.md")
    assert error["line"] == 11 and "nowhere-goal" in error["message"]


def test_a_missing_criterion_is_e006_at_the_entry(tmp_path, capsys):
    check_repo(tmp_path, "      - goal: demo-goal\n        criterion: AC9\n")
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
