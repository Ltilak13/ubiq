"""A scheduled job reads CI health numbers and fails when one passes a limit that the workflow states."""

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ci_health


def run(conclusion, event="push", minutes=10):
    return {"conclusion": conclusion, "event": event, "run_started_at": "2026-12-12T10:00:00Z",
            "updated_at": f"2026-12-12T{10 + minutes // 60:02d}:{minutes % 60:02d}:00Z"}


def test_failure_rate_counts_failures_and_timeouts_but_not_superseded_pull_request_runs():
    runs = [run("success"), run("failure"), run("cancelled", "push"), run("cancelled", "pull_request")]
    assert ci_health.failure_rate(runs) == 0.5
    assert ci_health.failure_rate([]) == 0.0


def test_p90_is_the_nearest_rank_of_the_run_times():
    runs = [run("success", minutes=m) for m in range(1, 11)]
    assert ci_health.p90_minutes(runs) == 9
    assert ci_health.p90_minutes([]) == 0.0


def test_evaluate_names_only_the_metrics_over_their_limit():
    limits = {"a": 1.0, "b": 5.0}
    assert ci_health.evaluate({"a": 1.0, "b": 6.0}, limits) == ["b"]
    assert "over" in ci_health.summary({"a": 2.0}, {"a": 1.0})


@pytest.mark.repo
def test_workflow_is_scheduled_states_every_limit_and_writes_no_issue():
    workflow = yaml.safe_load((ROOT / ".github/workflows/ci-health.yml").read_text())
    assert "schedule" in workflow[True]
    job = workflow["jobs"]["ci-health"]
    assert "issues" not in workflow["permissions"]
    limits = [name for name in job["env"] if name.startswith("MAX_")]
    assert sorted(limits) == sorted([
        "MAX_FAILURE_RATE", "MAX_CI_P90_MINUTES", "MAX_SYNC_P90_MINUTES", "MAX_WAITING_RUNS",
        "MAX_COMMITS_SINCE_RELEASE", "MAX_DAYS_SINCE_RELEASE"])
    assert any("scripts/ci_health.py" in step.get("run", "") for step in job["steps"])
