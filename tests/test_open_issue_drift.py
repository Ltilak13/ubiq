"""Open issues with no record, criteria with no route to proof, and stale tracked issues (issues 235, 242)."""

from datetime import datetime, timezone
from pathlib import Path

import pytest

from ubiq.config import InvalidConfig, load_config
from ubiq.proof import unrouted_diagnostics
from ubiq.schemas import RecordFile
from ubiq.tracking.sync import PlanOptions, Snapshot, drift, feature_desired, plan

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)


def issue(number, labels=(), updated="2026-11-30T00:00:00Z"):
    return {"number": number, "state": "open", "labels": [{"name": x} for x in labels], "updated_at": updated}


def unbacked(**kw):
    return plan([], Snapshot([issue(30), issue(31, ["question"])], backed=set()), PlanOptions(**kw))


def test_the_default_only_reports_an_unbacked_issue():
    found = unbacked(unbacked_ignore_labels=["question"])
    assert [(a["action"], a["issue"]) for a in found] == [("unbacked", 30)]
    assert drift(found) == []


def test_a_configured_unbacked_issue_is_drift_naming_the_issue_and_record_kinds():
    [a] = drift(unbacked(unbacked_drift=True, unbacked_ignore_labels=["question"]))
    assert a["issue"] == 30 and "plan step" in a["reason"] and "criterion" in a["reason"]


def test_an_ignored_label_exempts_the_issue():
    assert {a["issue"] for a in unbacked(unbacked_drift=True)} == {30, 31}


def test_a_tracked_issue_idle_past_the_limit_is_listed_but_not_drift():
    tracked = {**issue(41, updated="2026-11-11T00:00:00Z"), "body": "<!-- ubiq-feature: demo -->",
               "user": {"login": "github-actions[bot]"}}
    items = feature_desired({"name": "demo", "path": "f/demo.md", "summary": "s", "docs": "d", "status": "planned"})
    found = plan(items, Snapshot([tracked]), PlanOptions(stale_after_days=14, now=NOW))
    assert [(a["issue"], a["idle_days"]) for a in found if a["action"] == "stale"] == [(41, 20)]
    assert drift(found) == []
    assert not [a for a in plan(items, Snapshot([tracked]), PlanOptions(stale_after_days=30, now=NOW)) if a["action"] == "stale"]


def goal(**criterion):
    return [RecordFile("goal", Path("g.md"), "g.md", {"name": "g", "criteria": {"AC1": criterion}}, "", "")]


@pytest.mark.parametrize("criterion", [
    {"issue": 40}, {"issue": 40, "assessment": "unassessed", "gap": "needs review"}])
def test_an_unassessed_criterion_with_an_issue_warns_naming_goal_and_label(criterion):
    [d] = unrouted_diagnostics(goal(**criterion), "prioritized")
    assert d.code == "W012" and "goal g criterion AC1" in d.message


@pytest.mark.parametrize("criterion", [
    {"scenario": True}, {"assessment": "deferred", "gap": "later"}, {"assessment": "partial", "gap": "why not"},
    {"assessed_in": {"goal": "h", "criterion": "AC1"}}, {"assessment": "met"}])
def test_a_criterion_with_a_route_to_proof_does_not_warn(criterion):
    assert unrouted_diagnostics(goal(issue=40, **criterion), "prioritized") == []


def test_a_criterion_with_no_issue_does_not_warn_under_prioritized_creation():
    assert unrouted_diagnostics(goal(), "prioritized") == []
    assert len(unrouted_diagnostics(goal(), "always")) == 1


def test_the_settings_are_validated(tmp_path):
    def sync(extra):
        (tmp_path / "ubiq.yaml").write_text("sync:\n  records: [{glob: 'r/*.md', kind: plan}]\n" + extra)
        return load_config(tmp_path).sync
    spec = sync("  unbacked: drift\n  unbacked_ignore_labels: [question]\n  stale_after_days: 14\n")
    assert (spec.unbacked, spec.unbacked_ignore_labels, spec.stale_after_days) == ("drift", ("question",), 14)
    assert sync("").unbacked == "report"
    for bad in ("  unbacked: fail\n", "  stale_after_days: 0\n", "  unbacked_ignore_labels: question\n"):
        with pytest.raises(InvalidConfig):
            sync(bad)
