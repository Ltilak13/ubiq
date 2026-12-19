"""Derived `status: in progress` (a branch exists) and the priority of a plan's own issue."""
from dataclasses import replace

from ubiq.tracking.github import GitHub
from ubiq.tracking.sync import Snapshot, drift, plan, plan_desired, plan_issue_desired

BRANCH = "claude/work-step"


def record(status="active", priority="", **steps):
    return {"name": "demo", "path": "docs/plans/demo.md", "status": status, "issue": 1,
            "priority": priority, "steps": steps or {"step": {"issue": 7, "branch": BRANCH}}}


def issue(number, *labels, state="open"):
    return {"number": number, "state": state, "body": "", "user": {"login": "someone"},
            "labels": [{"name": n} for n in labels]}


def label_actions(plan_record, issues, **kwargs):
    return [a for a in plan(plan_issue_desired(plan_record) + plan_desired(plan_record), Snapshot(issues, **kwargs)) if a["action"] == "label"]


def test_a_pushed_step_branch_marks_its_open_issue_in_progress():
    [action] = label_actions(record(), [issue(1), issue(7)], branches=[BRANCH])
    assert action["issue"] == 7 and action["add"] == ["status: in progress"] and action["remove"] == []
    assert drift([action]) == [action]


def test_the_label_goes_when_the_branch_is_gone_or_the_issue_closed():
    [stale] = label_actions(record(), [issue(1), issue(7, "status: in progress")], branches=["other"])
    assert stale["add"] == [] and stale["remove"] == ["status: in progress"]
    [closed] = label_actions(record(), [issue(1), issue(7, "status: in progress", state="closed")], branches=[BRANCH])
    assert closed["remove"] == ["status: in progress"]
    assert label_actions(record(), [issue(1), issue(7, "status: in progress")], branches=[BRANCH]) == []


def test_an_open_pull_request_replaces_in_progress_with_in_review_in_one_action():
    pull = {"number": 30, "head": BRANCH, "base": "main", "closes": (7,)}
    [action] = label_actions(record(), [issue(1), issue(7, "status: in progress", "bug")], pulls=[pull], branches=[BRANCH])
    assert action["add"] == ["status: in review"] and action["remove"] == ["status: in progress"]


def test_an_issue_branch_marks_an_issue_no_record_tracks():
    [action] = plan([], Snapshot([issue(9)], branches=["fix/issue-9-typo"]))[0:1]
    assert action["add"] == ["status: in progress"] and action["issue"] == 9


def test_a_plans_own_issue_follows_the_plans_priority_even_when_proposed():
    for status in ("proposed", "active"):
        [action] = label_actions(record(status, "P2"), [issue(1, "priority: P1"), issue(7, "priority: P2")])
        assert action["issue"] == 1 and action["add"] == ["priority: P2"] and action["remove"] == ["priority: P1"]
        assert label_actions(record(status, "P2"), [issue(1, "priority: P2"), issue(7, "priority: P2")]) == []
    assert label_actions(record("proposed"), [issue(1, "priority: P1")]) == []


def test_branches_pages():
    calls = []

    def transport(method, url, token, payload=None):
        calls.append(url.rsplit("?", 1)[-1])
        return [{"name": f"b{n}"} for n in range(100)] if url.endswith("&page=1") else [{"name": "last"}]

    names = GitHub("o/r", "t", transport, 0).branches()
    assert len(names) == 101 and names[-1] == "last"
    assert calls == ["per_page=100&page=1", "per_page=100&page=2"]


def test_an_issue_two_records_track_gets_one_status_label_action():
    shared = {"first": {"issue": 7, "branch": BRANCH}, "second": {"issue": 7}}
    [action] = label_actions(record(**shared), [issue(1), issue(7)], branches=[BRANCH])
    assert action["issue"] == 7 and action["add"] == ["status: in progress"]


def test_a_steps_open_pull_request_puts_its_issue_in_review_not_in_progress():
    pull = {"number": 30, "head": BRANCH, "base": "main", "closes": ()}
    steps = {"step": {"issue": 7, "branch": BRANCH, "pr": 30}}
    [action] = label_actions(record(**steps), [issue(1), issue(7)], pulls=[pull], branches=[BRANCH])
    assert action["issue"] == 7 and action["add"] == ["status: in review"] and action["remove"] == []


def test_a_hand_added_status_on_an_issue_no_record_tracks_survives_unless_it_is_closed():
    assert plan([], Snapshot([issue(9, "status: in progress")], branches=[])) == []
    assert plan([], Snapshot([issue(9, "status: in review")], branches=[])) == []
    [closed] = plan([], Snapshot([issue(9, "status: in progress", state="closed")], branches=[]))
    assert closed["remove"] == ["status: in progress"]
    pull = {"number": 30, "head": "x", "base": "main", "closes": (9,)}
    [swap] = plan([], Snapshot([issue(9, "status: in progress")], pulls=[pull]))
    assert swap["add"] == ["status: in review"] and swap["remove"] == ["status: in progress"]


def conflicting(first, second, **kwargs):
    one = {"name": "one", "path": "a.md", "status": "active", "issue": 1, "steps": {"s": {"issue": 7, **first}}, **kwargs}
    two = {"name": "two", "path": "b.md", "status": "active", "issue": 2, "steps": {"s": {"issue": 7, **second}}}
    return [*plan_desired(one), *plan_desired(two)]


def findings(actions):
    return [a for a in actions if a["action"] != "noop" and "parent" not in a]  # not the sub-issue links


def test_records_that_disagree_on_priority_warn_and_leave_the_issue_alone():
    items = conflicting({}, {})
    items = [replace(items[0], priority="P1"), replace(items[1], priority="P2")]
    actions = plan(items, Snapshot([issue(1), issue(2), issue(7, "priority: P3")]))
    [warn] = findings(actions)
    assert warn["action"] == "warn" and warn["issue"] == 7
    assert "priority: P1" in warn["reason"] and "priority: P2" in warn["reason"] and "one/s" in warn["reason"]


def test_records_that_disagree_on_requires_warn_and_records_that_agree_act_once():
    items = conflicting({}, {})
    items = [replace(items[0], requires=(8,)), replace(items[1], requires=(9,))]
    snapshot = [issue(1), issue(2), issue(7), {**issue(8), "id": 80}, {**issue(9), "id": 90}]
    [warn] = findings(plan(items, Snapshot(snapshot)))
    assert warn["action"] == "warn" and "requires" in warn["reason"] and "(8,)" in warn["reason"] and "(9,)" in warn["reason"]
    agree = [replace(i, requires=(8,), priority="P1") for i in items]
    acted = [a["action"] for a in findings(plan(agree, Snapshot(snapshot)))]
    assert sorted(acted) == ["label", "link"]


def test_records_that_disagree_on_state_warn_instead_of_closing_or_reporting_closed_unproved():
    open_step, step = conflicting({}, {})
    done = replace(step, state="closed", close_comment="done")
    for state in ("open", "closed"):
        [warn] = findings(plan([open_step, done], Snapshot([issue(1), issue(2), issue(7, state=state)])))
        assert warn["action"] == "warn" and warn["issue"] == 7
        assert "state" in warn["reason"] and "one/s say open" in warn["reason"] and "two/s say closed" in warn["reason"]
    closed = [a["action"] for a in findings(plan([replace(open_step, state="closed", close_comment="done"), done], Snapshot([issue(1), issue(2), issue(7)])))]
    assert "close" in closed and "warn" not in closed
