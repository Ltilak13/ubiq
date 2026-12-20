"""The decision gate and the acceptance job name the pull request that proposes a decision the same way:
the plan step that tracks the decision, not the commit that first opted it in."""

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import decision_gate
from decision_pull import proposal_pull

PLANS = {"queue": {"steps": {
    "decide": {"pr": 663},
    "layer": {"pr": [689, 690]},
    "bare": {},
    "flag": {"pr": True}}}}


def test_the_by_line_names_the_step_and_its_pull_request_is_the_decisions():
    record = {"name": "d", "by": "proposed in a session, for step decide of plan queue"}
    assert proposal_pull(record, PLANS) == 663
    assert proposal_pull({**record, "by": "x, for step layer of plan queue."}, PLANS) == 689, "the first of a list"


@pytest.mark.parametrize("by", ["for step decide of plan elsewhere", "for step missing of plan queue",
                                "for step bare of plan queue", "for step flag of plan queue", "someone", None])
def test_a_step_that_is_missing_or_has_no_pull_request_gives_none(by):
    assert proposal_pull({"name": "unrelated", "by": by}, PLANS) is None


def test_a_decision_that_names_no_step_is_tracked_by_the_step_with_its_own_name_when_one_has_it():
    assert proposal_pull({"name": "decide", "by": "someone"}, PLANS) == 663
    twice = {**PLANS, "other": {"steps": {"decide": {"pr": 5}}}}
    assert proposal_pull({"name": "decide", "by": "someone"}, twice) is None, "two plans: no guess"


@pytest.mark.repo
def test_decision_first_stack_resolves_to_its_own_proposal_pull_request_in_the_repository_records():
    """Decision 0025 is proposed in 663. A layer that amends it, or rewrites the line that opts it in,
    is another pull request."""
    record = yaml.safe_load((ROOT / "docs/decisions/0025-decision-first-stack.md").read_text().split("---\n")[1])
    plans = {path.stem: decision_gate.frontmatter(path.read_text()) for path in (ROOT / "docs/plans").rglob("*.md")}
    assert record["name"] == "decision-first-stack"
    assert proposal_pull(record, plans) == 663
