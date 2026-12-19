"""A plan's own issue follows the plan (issue 238)."""

import json

import pytest
from test_advances import REVIEWED, synced, write_repo
from test_record_scenarios import REVIEW, SHA, STEPS, codes, repo

from ubiq.tracking.sync import Snapshot, drift, plan, plan_desired, plan_issue_desired

PATH = "docs/plans/p.feature"
PASSED = {(PATH, "a"): "passed"}


def plan_record(plan_status, **second):
    return {"name": "p", "path": "docs/plans/p.md", "status": plan_status, "issue": 9, "trunk": "main",
            "steps": {"a": {"issue": 6, "requires": [], "scenario": True},
                      "b": {"issue": 7, "requires": [], **second}}}


PROVED = {"status": "done", "review": REVIEW}


def umbrella(state="open"):
    return {"number": 9, "state": state, "body": "x", "user": {"login": "someone"}}


def run(record, results=None):
    return plan(plan_issue_desired(record, sha=SHA, results=results), Snapshot([umbrella()]))


def test_a_done_plan_closes_its_issue_with_each_step_and_its_proof():
    [close] = [a for a in run(plan_record("done", **PROVED), PASSED) if a["action"] == "close"]
    assert close["issue"] == 9
    assert f"- `a`: Every scenario tagged `@a` in `{PATH}` passed at {SHA}." in close["comment"]
    assert "- `b`: Review by Lucas at" in close["comment"]
    assert close["comment"].endswith("<!-- ubiq-plan-closed: p -->")


def test_a_done_plan_names_a_step_without_proof_in_its_comment():
    [close] = [a for a in run(plan_record("done")) if a["action"] == "close"]
    assert "- `a`: no proof" in close["comment"] and "- `b`: no proof" in close["comment"]


@pytest.mark.parametrize("status", ["active", "proposed"])
def test_an_unfinished_plan_keeps_its_issue_open(status):
    assert not [a for a in run(plan_record(status, **PROVED), {}) if a["action"] == "close"]


def test_a_finished_plan_left_active_is_a_note_and_not_drift():
    actions = run(plan_record("active", **PROVED), PASSED)
    assert [(a["action"], a["plan"]) for a in actions if a["action"] == "plan-complete"] == [("plan-complete", "p")]
    assert drift(actions) == []


def finished_repo(root):
    write_repo(root)
    path = root / "plans/demo.md"
    path.write_text(path.read_text().replace("  second:\n    requires: []\n", f"  second:\n    requires: []\n{REVIEWED}"))
    return root


@pytest.fixture
def token(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")


def test_check_names_a_finished_plan_left_active_without_counting_it(tmp_path, token, capsys):
    root = finished_repo(tmp_path)
    synced(root)
    assert any(a["action"] == "plan-complete" for a in json.loads(capsys.readouterr().out))
    synced(root, check=True)
    out = capsys.readouterr()
    assert all(a["action"] != "plan-complete" for a in json.loads(out.out))
    assert "plan complete: demo: every step is proved" in out.err


def test_apply_does_not_exit_one_for_a_finished_plan_left_active(tmp_path, token, capsys, monkeypatch):
    monkeypatch.setattr("ubiq.tracking.github.GitHub.apply", lambda self, actions, done: None)
    code = synced(finished_repo(tmp_path), apply=True)
    out = capsys.readouterr()
    assert code == 0 and json.loads(out.out)["warnings"] == []
    assert "plan complete: demo" in out.err


@pytest.mark.parametrize("results", [None, {(PATH, "a"): "failed"}])
def test_an_active_plan_with_an_unproved_step_is_not_drift(results):
    assert drift(run(plan_record("active", **PROVED), results)) == []


def test_a_done_plan_with_its_issue_closed_is_quiet():
    items = plan_issue_desired(plan_record("done", **PROVED), sha=SHA, results=PASSED)
    assert drift(plan(items, Snapshot([umbrella("closed")]))) == []


def test_step_proof_is_shared_with_the_steps():
    record = plan_record("active", **PROVED)
    step_comment = plan_desired(record, sha=SHA, results=PASSED)[0].close_comment
    assert f"passed at {SHA}." in step_comment


def test_a_done_plan_with_an_unproved_step_is_an_error(tmp_path, capsys):
    repo(tmp_path, plan_text=STEPS.format(b="").replace("status: active", "status: done"),
         plan_file="Feature: P\n  @a\n  Scenario: ok\n    Given x\n")
    [(name, message)] = codes(tmp_path, capsys, "E019")
    assert name == "p.md" and "step b has no proof" in message
    assert codes(tmp_path, capsys, "W011") == []


def test_a_done_plan_with_every_step_proved_passes(tmp_path, capsys):
    text = STEPS.format(b=f", status: done, review: {{by: L, note: n, at: {SHA}, date: 2026-11-30}}")
    repo(tmp_path, plan_text=text.replace("status: active", "status: done"),
         plan_file="Feature: P\n  @a\n  Scenario: ok\n    Given x\n")
    assert codes(tmp_path, capsys, "E019") == []


def proposed_step(**step):
    record = {"name": "p", "path": "docs/plans/p.md", "status": "proposed", "issue": 9, "trunk": "main",
              "steps": {"a": {"issue": 8, "requires": [], "priority": "P1", **step}, "b": {"requires": []}}}
    return plan(plan_desired(record, sha=SHA), Snapshot([umbrella(), {"number": 8, "state": "open", "body": "x",
                                                            "user": {"login": "someone"},
                                                            "labels": [{"name": "priority: P3"}]}]))


def test_a_proposed_plans_step_label_is_checked():
    assert [a["issue"] for a in proposed_step() if a["action"] == "label"] == [8]


def test_a_proved_step_of_a_proposed_plan_closes():
    assert [a["issue"] for a in proposed_step(status="done", review=REVIEW) if a["action"] == "close"] == [8]


def test_a_proposed_plan_still_creates_nothing():
    assert not [a for a in proposed_step() if a["action"] == "create"]


def test_a_proposed_plans_step_does_not_wait_on_a_step_that_can_get_no_issue():
    actions = proposed_step(requires=["b"])
    assert not [a for a in actions if a["action"] == "warn"]
