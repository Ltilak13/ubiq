"""Features and plan steps proved by tagged scenarios, as goal criteria are (issue 234)."""

import json
from pathlib import Path

import pytest

from ubiq.cli import main
from ubiq.scenarios import load_results
from ubiq.tracking.sync import (
    Snapshot,
    drift,
    feature_desired,
    plan,
    plan_desired,
    plan_issue_desired,
)

SHA = "a" * 40
REVIEW = {"by": "Lucas", "note": "Read the diff.", "at": SHA, "date": "2026-11-30"}
FEATURE_MARK = "<!-- ubiq-feature: demo -->"
FEATURE_PATH = "features/demo.feature"
PLAN_PATH = "docs/plans/p.feature"


def feature(**extra):
    return {"name": "demo", "path": "features/demo.md", "summary": "A demo.", "docs": "docs/x.md",
            "status": "planned", "issue": 5, **extra}


def gh(number, state="open", marker=FEATURE_MARK):
    return {"number": number, "state": state, "body": f"x\n{marker}", "user": {"login": "github-actions[bot]"}}


def actions(items, snapshot):
    return [(a["action"], a.get("issue"), a.get("title", "")) for a in plan(items, Snapshot(snapshot)) if a["action"] not in ("noop", "warn")]


# -- features ------------------------------------------------------------------------

def test_a_feature_ships_when_its_scenarios_pass_on_main():
    items = feature_desired(feature(scenario=True), "abc123", results={(FEATURE_PATH, "demo"): "passed"})
    assert actions(items, [gh(5)]) == [("close", 5, "")]
    assert f"Every scenario tagged `@demo` in `{FEATURE_PATH}` passed at abc123." in items[0].close_comment


@pytest.mark.parametrize("results", [None, {}, {(FEATURE_PATH, "demo"): "failed"}])
def test_one_failing_scenario_keeps_the_issue_open(results):
    assert actions(feature_desired(feature(scenario=True, status="shipped"), results=results), [gh(5)]) == []


def test_a_failing_scenario_after_the_issue_closed_opens_a_regression():
    items = feature_desired(feature(scenario=True), results={(FEATURE_PATH, "demo"): "failed"})
    [(action, _, title)] = actions(items, [gh(5, state="closed")])
    assert action == "create" and title.startswith("Regression: ")


def test_a_hand_shipped_feature_with_a_review_closes_with_it():
    items = feature_desired(feature(status="shipped", review=REVIEW), "abc")
    assert actions(items, [gh(5)]) == [("close", 5, "")]
    assert "Review by Lucas" in items[0].close_comment


def test_a_hand_shipped_feature_still_closes_without_one():
    assert actions(feature_desired(feature(status="shipped")), [gh(5)]) == [("close", 5, "")]


# -- plan steps ----------------------------------------------------------------------

def plan_record():
    return {"name": "p", "path": "docs/plans/p.md", "status": "active", "issue": 1, "trunk": "main",
            "steps": {"a": {"issue": 6, "requires": [], "scenario": True},
                      "b": {"issue": 7, "requires": []}}}


def step_issue(number, step, state="open"):
    return gh(number, state, marker=f"<!-- ubiq-plan: p {step} -->")


def test_a_plan_step_closes_on_its_own_scenarios():
    items = plan_desired(plan_record(), results={(PLAN_PATH, "a"): "passed"})
    assert actions(items, [step_issue(6, "a"), step_issue(7, "b")]) == [("close", 6, "")]


def test_a_failing_step_scenario_after_its_issue_closed_opens_a_regression():
    items = plan_desired(plan_record(), results={(PLAN_PATH, "a"): "failed"})
    [(action, _, title)] = actions(items, [step_issue(6, "a", "closed"), step_issue(7, "b")])
    assert action == "create" and title.startswith("Regression: ")


# -- check ---------------------------------------------------------------------------

def repo(root, *, feature_record="", feature_file=None, plan_text=None, plan_file=None):
    (root / "features").mkdir()
    (root / "features/demo.md").write_text(
        f"---\nname: demo\nstatus: planned\nsummary: A demo.\n{feature_record}---\n")
    if feature_file is not None:
        (root / "features/demo.feature").write_text(feature_file)
    (root / "plans").mkdir()
    if plan_text is not None:
        (root / "plans/p.md").write_text(plan_text)
    if plan_file is not None:
        (root / "plans/p.feature").write_text(plan_file)
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "features/*.md", term_field: name, ns: feature}\ndocs: ["features/*.md"]\n'
        'sync:\n  repo: o/r\n  records:\n    - {glob: "features/*.md", kind: feature}\n'
        '    - {glob: "plans/*.md", kind: plan}\n')
    return root


def codes(root, capsys, code):
    main(["check", "--root", str(root), "--json"])
    out = json.loads(capsys.readouterr().out)
    return [(Path(d["file"]).name, d["message"]) for d in out["diagnostics"] if d["code"] == code]


def test_a_scenario_feature_without_a_scenario_is_e016(tmp_path, capsys):
    repo(tmp_path, feature_record="scenario: true\n")
    [(name, message)] = codes(tmp_path, capsys, "E016")
    assert name == "demo.md" and "demo.feature does not exist" in message
    (tmp_path / "features/demo.feature").write_text("Feature: Demo\n  Scenario: untagged\n    Given x\n")
    [(_, message)] = codes(tmp_path, capsys, "E016")
    assert "tagged @demo" in message


def test_a_tagged_feature_scenario_passes_and_a_stray_tag_is_e016(tmp_path, capsys):
    repo(tmp_path, feature_record="scenario: true\n",
         feature_file="Feature: Demo\n  @demo\n  Scenario: ok\n    Given x\n\n"
                      "  @other\n  Scenario: stray\n    Given x\n")
    [(name, message)] = codes(tmp_path, capsys, "E016")
    assert name == "demo.feature" and "tagged @other, which names no feature of demo.md" in message


STEPS = ("---\nname: p\nstatus: active\nissue: 1\ntrunk: main\nsteps:\n"
         "  a: {{issue: 6, requires: [], scenario: true}}\n  b: {{issue: 7, requires: []{b}}}\n---\n")


def test_plan_step_scenarios_are_checked(tmp_path, capsys):
    repo(tmp_path, plan_text=STEPS.format(b=""),
         plan_file="Feature: P\n  @a\n  Scenario: ok\n    Given x\n\n  @b\n  Scenario: not bound\n    Given x\n")
    [(name, message)] = codes(tmp_path, capsys, "E016")
    assert name == "p.feature" and "@b, which names a step without scenario: true in p.md" in message


def test_a_plan_step_without_a_scenario_is_e016(tmp_path, capsys):
    repo(tmp_path, plan_text=STEPS.format(b=""), plan_file="Feature: P\n")
    assert any("no scenario in p.feature is tagged @a" in m for _, m in codes(tmp_path, capsys, "E016"))


def test_a_hand_shipped_feature_needs_a_review(tmp_path, capsys):
    repo(tmp_path)
    (tmp_path / "features/demo.md").write_text("---\nname: demo\nstatus: shipped\nsummary: A demo.\n---\n")
    [(name, message)] = codes(tmp_path, capsys, "W011")
    assert name == "demo.md" and "cite tests (checks:), tag scenarios (scenario: true), or add a review" in message


def test_a_done_step_needs_scenarios_or_a_review(tmp_path, capsys):
    repo(tmp_path, plan_text=STEPS.format(b=", status: done"),
         plan_file="Feature: P\n  @a\n  Scenario: ok\n    Given x\n")
    [(_, message)] = codes(tmp_path, capsys, "W011")
    assert message.startswith("step b is done")


@pytest.mark.parametrize("record", ["scenario: true\n", f"review: {{by: L, note: n, at: {SHA}, date: 2026-11-30}}\n"])
def test_scenario_and_review_satisfy_the_hand_route_check(tmp_path, capsys, record):
    repo(tmp_path, feature_record=record, feature_file="Feature: Demo\n  @demo\n  Scenario: ok\n    Given x\n")
    path = tmp_path / "features/demo.md"
    path.write_text(path.read_text().replace("status: planned", "status: shipped"))
    assert codes(tmp_path, capsys, "W011") == []


def test_results_read_the_record_name_tag(tmp_path):
    (tmp_path / "features").mkdir()
    (tmp_path / "features/demo.feature").write_text("Feature: D\n  @demo\n  Scenario: ok\n    Given x\n")
    (tmp_path / "r.json").write_text(json.dumps({"version": 1, "results": [
        {"feature": "features/demo.feature", "line": 3, "example": {}, "outcome": "passed"}]}))
    assert load_results(tmp_path / "r.json", tmp_path, plan_tags=True) == {(FEATURE_PATH, "demo"): "passed"}


# -- closed issues carry proof (issues 190, 241) -------------------------------------

def test_an_issue_closed_by_hand_while_its_record_is_open_is_closed_unproved():
    found = plan(feature_desired(feature()), Snapshot([gh(5, "closed")]))
    [a] = [a for a in found if a["action"] == "closed-unproved"]
    assert (a["issue"], a["feature"]) == (5, "demo")
    assert [a["action"] for a in drift(found)] == ["closed-unproved"]


def test_a_done_record_with_a_closed_issue_is_not_closed_unproved():
    items = feature_desired(feature(status="shipped", review=REVIEW), "abc")
    assert not [a for a in plan(items, Snapshot([gh(5, "closed")])) if a["action"] == "closed-unproved"]


def test_an_open_step_whose_issue_closed_is_closed_unproved_but_the_plan_issue_is_not():
    items = [*plan_desired(plan_record()), *plan_issue_desired(plan_record())]
    snapshot = [step_issue(6, "a", "closed"), step_issue(7, "b"), {"number": 1, "state": "closed"}]
    found = [a for a in plan(items, Snapshot(snapshot)) if a["action"] == "closed-unproved"]
    assert [a["issue"] for a in found] == [6]


def test_a_proved_step_whose_issue_closed_first_gets_its_comment_once():
    items = plan_desired(plan_record(), sha="abc123", results={(PLAN_PATH, "a"): "passed"})
    closed = {**step_issue(6, "a", "closed"), "ubiq_comments": []}
    [comment] = [a for a in plan(items, Snapshot([closed, step_issue(7, "b")])) if a["action"] == "comment"]
    assert comment["issue"] == 6 and "abc123" in comment["comment"] and PLAN_PATH in comment["comment"]
    posted = {**closed, "ubiq_comments": [{"body": comment["comment"], "user": {"login": "github-actions[bot]"}}]}
    assert not [a for a in plan(items, Snapshot([posted, step_issue(7, "b")])) if a["action"] == "comment"]


# -- a step closes on its own proof (issue 236) ----------------------------------------

def test_a_proved_step_closes_while_the_plan_stays_active():
    record = plan_record()
    record["steps"] = {"a": {"issue": 6, "requires": [], "status": "done", "review": REVIEW},
                       "b": {"issue": 7, "requires": []}}
    snapshot = [step_issue(6, "a"), step_issue(7, "b")]
    assert actions(plan_desired(record), snapshot) == [("close", 6, "")]
    [closing] = [a for a in plan(plan_desired(record), Snapshot(snapshot)) if a["action"] == "close"]
    assert "Review by Lucas" in closing["comment"]


def test_a_merged_pull_request_alone_is_not_proof():
    record = plan_record()
    record["steps"] = {"a": {"issue": 6, "requires": [], "pr": [40]}}
    found = plan(plan_desired(record), Snapshot([step_issue(6, "a")], merged_pulls={40: "main"}))
    landed = [a for a in found if a["action"] == "step-landed"]
    assert [(a["step"], a["pr"]) for a in landed] == [("a", 40)]
    assert not [a for a in found if a["action"] == "close"]


# -- a closing keyword never closes an unproved step (claim rule 2) --------------------

def keyword_warnings(items, snapshot):
    pulls = [{"number": 9, "head": "b", "base": "main", "closes": (6,), "keyword_closes": (6,), "refs": ()}]
    return [a for a in plan(items, Snapshot(snapshot, pulls)) if a["action"] == "warn" and "pr" in a]


def test_a_closing_keyword_on_an_unproved_steps_issue_warns_and_fails_the_check():
    snapshot = [step_issue(6, "a"), step_issue(7, "b")]
    [warn] = keyword_warnings(plan_desired(plan_record()), snapshot)
    assert (warn["plan"], warn["step"], warn["issue"], warn["pr"]) == ("p", "a", 6, 9)
    assert "Refs #6" in warn["reason"] and "proved" in warn["reason"]
    assert drift([warn]) == [warn]
    # A step that names no `issue` owns the issue that carries its marker.
    record = plan_record()
    del record["steps"]["a"]["issue"]
    assert [w["issue"] for w in keyword_warnings(plan_desired(record), snapshot)] == [6]


def test_a_closing_keyword_on_a_proved_steps_issue_is_quiet():
    items = plan_desired(plan_record(), sha="abc123", results={(PLAN_PATH, "a"): "passed"})
    assert keyword_warnings(items, [step_issue(6, "a"), step_issue(7, "b")]) == []


def test_a_partial_step_whose_pull_request_merged_reports_no_landing():
    """Decision 0044: `remaining` says the merged pull requests delivered part of the step."""
    record = plan_record()
    record["steps"] = {"a": {"issue": 6, "requires": [], "pr": [40], "remaining": "Rule 3."}}
    found = plan(plan_desired(record), Snapshot([step_issue(6, "a")], merged_pulls={40: "main"}))
    assert not [a for a in found if a["action"] in ("step-landed", "close")]
    # Without the issue, the step is tracked by its pull request alone, and stays quiet too.
    del record["steps"]["a"]["issue"]
    found = plan(plan_desired(record), Snapshot([], merged_pulls={40: "main"}))
    assert not [a for a in found if a["action"] == "step-landed"]
