"""The issue the sync opens for an active plan that names none, and its steps' sub-issue links."""
import json

import pytest
from test_plan_records import ROOT, plan_text, sync_repo
from test_sync import READ, Fake, flags

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.tracking.github import GitHub
from ubiq.tracking.sync import (
    Snapshot,
    cmd_sync,
    desired_from_config,
    drift,
    plan,
    plan_desired,
    plan_issue_desired,
)

BOT = {"login": "github-actions[bot]"}
SUB_ISSUES = ("GET", "/50/sub_issues?per_page=100&page=1")


def record(status="active", issue=0):
    return {"name": "demo", "path": "plans/demo.md", "status": status, "issue": issue, "title": "Demo plan",
            "steps": {"first": {"issue": 11, "requires": []}, "second": {"requires": []}}}


def desired(plan_record):
    return plan_issue_desired(plan_record) + plan_desired(plan_record)


def opened(number, marker, **extra):
    return {"number": number, "id": 1000 + number, "state": "open", "body": f"x\n<!-- {marker} -->",
            "user": BOT, **extra}


def test_an_active_plan_without_an_issue_opens_one_with_its_marker():
    [create] = [a for a in plan(plan_issue_desired(record()), Snapshot([])) if a["action"] == "create"]
    assert create["plan"] == "demo" and "step" not in create
    assert create["title"] == "demo: Demo plan"
    assert "`plans/demo.md`" in create["body"] and create["body"].endswith("<!-- ubiq-plan: demo -->\n")
    held = [{"number": 10, "state": "open", "body": "", "user": BOT}]
    for other in (record(status="proposed"), record(status="done"), record(issue=10)):
        assert [a for a in plan(plan_issue_desired(other), Snapshot(held)) if a["action"] == "create"] == []


def test_a_step_becomes_a_sub_issue_of_the_issue_that_carries_the_plan_marker():
    issues = [opened(50, "ubiq-plan: demo", sub_issues=[]), opened(11, "ubiq-plan: demo first"),
              opened(12, "ubiq-plan: demo second")]
    actions = plan(desired(record()), Snapshot(issues))
    assert [(a["issue"], a["parent"]) for a in actions if a["action"] == "link"] == [(11, 50), (12, 50)]
    assert [a for a in actions if a["action"] in ("create", "warn", "orphan")] == []
    issues[0]["sub_issues"] = [11, 12]
    assert drift(plan(desired(record()), Snapshot(issues))) == []


def test_the_step_links_wait_as_pending_while_the_same_run_opens_the_plan_issue():
    actions = plan(desired(record()), Snapshot([opened(11, "ubiq-plan: demo first")]))
    assert [a.get("step") for a in actions if a["action"] == "create"] == [None, "second"]
    assert all("parent_issue" not in a for a in actions if a["action"] == "create")
    waits = [a for a in actions if a["action"] == "warn"]
    assert [(w["step"], w.get("pending")) for w in waits] == [("first", True), ("second", True)]


def test_the_plan_issue_is_created_before_the_steps_that_wait_on_it():
    actions = plan(desired(record()), Snapshot([opened(11, "ubiq-plan: demo first")]))
    fake = Fake({("POST", ""): {"number": 50, "id": 1050}})
    GitHub("o/r", "t", fake, 0).apply([a for a in actions if a["action"] == "create"], [])
    assert [c[3]["title"] for c in fake.calls if c[0] == "POST"] == ["demo: Demo plan", "demo: second"]


def without_issue(status="active"):
    return plan_text("demo", 10, "  first:\n    issue: 11\n    requires: []\n").replace("issue: 10\n", "").replace(
        "status: active", f"status: {status}") + "\n# Demo plan\n"


def test_the_sync_reads_the_sub_issues_of_the_plan_issue_it_found_by_its_marker(tmp_path, capsys):
    cfg = sync_repo(tmp_path, ("demo", without_issue()))
    fake = Fake({READ: [opened(50, "ubiq-plan: demo"), opened(11, "ubiq-plan: demo first")],
                 SUB_ISSUES: [{"number": 11}]})
    assert cmd_sync(flags(cfg.root), fake, 0) == 0
    assert drift(json.loads(capsys.readouterr().out)) == []
    assert SUB_ISSUES in [c[:2] for c in fake.calls]


def test_the_marker_of_a_plan_that_mirrors_no_issue_is_no_orphan(tmp_path, capsys):
    cfg = sync_repo(tmp_path, ("demo", without_issue("abandoned")))
    assert cmd_sync(flags(cfg.root), Fake({READ: [opened(50, "ubiq-plan: demo")]}), 0) == 0
    assert [a for a in json.loads(capsys.readouterr().out) if a["action"] == "orphan"] == []


def assert_plan_owns_its_issue(name, borrowed):
    """The plan mirrors an issue of its own, never `borrowed`, whether or not the sync has opened it yet."""
    desired = [d for d in desired_from_config(Index(load_config(ROOT))) if d.ident.get("plan") == name]
    [own] = [d for d in desired if d.kind == "plan"]
    steps = [d for d in desired if d.kind == "plan-step"]
    assert own.marker == f"ubiq-plan: {name}" and borrowed not in own.listed and len(own.listed) <= 1
    assert own.creates == (own.listed == ())
    if own.creates:  # not opened yet: the steps find their parent by the marker
        assert steps and all(d.parent_issue == 0 for d in steps)
        assert all(d.parent_marker == own.marker for d in steps if d.marker)
    else:  # opened and recorded: the steps hang under that issue
        assert steps and all(d.parent_issue == own.listed[0] for d in steps if d.marker)


@pytest.mark.repo
def test_plan_fewer_commands_never_borrows_issue_460():
    assert_plan_owns_its_issue("fewer-commands", 460)


@pytest.mark.repo
def test_plan_decision_queue_never_borrows_issue_118():
    assert_plan_owns_its_issue("decision-queue", 118)
