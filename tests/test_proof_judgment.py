"""One judgment of "is this record proved" (`ubiq.proof.judge`), shared by the sync and the check."""

from test_record_scenarios import REVIEW, SHA, STEPS, codes, repo

from ubiq.proof import Judgment, judge
from ubiq.sync import feature_desired, goal_desired, plan_desired

FEATURE = "docs/x.feature"


def test_judge_returns_the_outcome_and_a_text_that_says_cited_check_and_example():
    scenario, cited = {"scenario": True}, {"checks": ["tests/test_x.py::test_x"]}
    passed = {(FEATURE, "a"): "passed", ("::checks", "tests/test_x.py::test_x"): "passed"}
    assert judge(scenario, "a", FEATURE, passed, SHA) == Judgment(
        "passed", f"Every scenario tagged `@a` in `{FEATURE}` passed at {SHA}.")
    assert judge({**scenario, **cited}, "a", FEATURE, passed, SHA).text == (
        f"Every scenario tagged `@a` in `{FEATURE}` passed at {SHA}. "
        f"Every cited check passed at {SHA}: `tests/test_x.py::test_x` (example).")
    assert judge(scenario, "a", FEATURE, {(FEATURE, "a"): "failed"}) == Judgment("failed")
    assert judge(scenario, "a", FEATURE, None) == Judgment(None)
    # A review cannot stand in for a declared executable proof.
    assert judge({**cited, "review": REVIEW}, "a", FEATURE, None, claimed=True) == Judgment(None)
    assert judge({"review": REVIEW}, "a", FEATURE, None, claimed=True) == Judgment(
        "passed", f"Review by Lucas at {SHA}: Read the diff.")
    assert judge({"review": REVIEW}, "a", FEATURE, None) == Judgment(None)
    assert judge({"review": {**REVIEW, "at": "abc"}}, "a", FEATURE, None, claimed=True) == Judgment(None)


def test_one_scenario_proof_reads_the_same_for_a_criterion_a_step_and_a_feature():
    goal = {"name": "g", "path": "docs/g.md", "text": {}, "criteria": {"t": {"scenario": True}}}
    step = {"name": "p", "path": "docs/p.md", "status": "active", "issue": 9, "trunk": "main",
            "steps": {"t": {"issue": 6, "requires": [], "scenario": True}}}
    feature = {"name": "t", "path": "docs/t.md", "summary": "S.", "status": "planned", "issue": 5,
               "scenario": True}
    comments = [goal_desired(goal, SHA, results={("docs/g.feature", "t"): "passed"})[0].close_comment,
                plan_desired(step, sha=SHA, results={("docs/p.feature", "t"): "passed"})[0].close_comment,
                feature_desired(feature, SHA, results={("docs/t.feature", "t"): "passed"})[0].close_comment]
    for comment, where in zip(comments, ("docs/g.feature", "docs/p.feature", "docs/t.feature"), strict=True):
        assert f" Every scenario tagged `@t` in `{where}` passed at {SHA}.\n\n" in comment


def test_e019_reports_a_done_step_whose_review_the_sync_does_not_accept(tmp_path, capsys):
    """The check and the sync share the judgment: a review the sync cannot quote proves nothing."""
    text = STEPS.format(b=", status: done, review: {by: L, note: n, at: abc, date: 2026-11-30}")
    repo(tmp_path, plan_text=text.replace("status: active", "status: done"),
         plan_file="Feature: P\n  @a\n  Scenario: ok\n    Given x\n")
    [(name, message)] = codes(tmp_path, capsys, "E019")
    assert name == "p.md" and "step b has no proof" in message
