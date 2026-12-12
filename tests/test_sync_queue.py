"""A burst of pull request events runs one sync of `main`, and one commit of `main` runs its scenarios once."""

import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import sync_queue

APPLY_WAITING = [{"name": "stack", "status": "completed", "conclusion": "success"},
                 {"name": "apply", "status": "queued", "conclusion": None}]
APPLY_SKIPPED = [{"name": "apply", "status": "completed", "conclusion": "skipped"}]


def runs_and_jobs(*waiting):
    runs = [{"id": rid, "event": event} for rid, event, _ in waiting]
    jobs = {rid: job_list for rid, _, job_list in waiting}
    return runs, jobs.__getitem__


@pytest.mark.parametrize("event, waiting, expected", [
    ("pull_request", [(11, "pull_request", APPLY_WAITING)], True),
    ("pull_request", [(11, "push", APPLY_WAITING)], True),
    ("pull_request", [(9, "pull_request", APPLY_WAITING)], False),
    ("pull_request", [(11, "pull_request", APPLY_SKIPPED)], False),
    ("pull_request", [(11, "pull_request", [])], False),
    ("pull_request", [(11, "schedule", APPLY_WAITING)], False),
    ("pull_request", [], False),
    ("push", [(11, "pull_request", APPLY_WAITING)], False),
    ("workflow_dispatch", [(11, "push", APPLY_WAITING)], False),
])
def test_only_a_pull_request_run_gives_way_to_a_newer_run_that_will_apply(event, waiting, expected):
    runs, jobs_of = runs_and_jobs(*waiting)
    assert sync_queue.superseded(event, 10, runs, jobs_of) is expected


@pytest.mark.repo
def test_the_apply_job_skips_a_superseded_run_and_caches_scenarios_by_commit_of_main():
    steps = yaml.safe_load((ROOT / ".github/workflows/github-sync.yml").read_text())["jobs"]["apply"]["steps"]
    by_id = {step["id"]: step for step in steps if "id" in step}
    assert "sync_queue.py" in by_id["queue"]["run"]
    assert by_id["scenarios"]["with"]["key"] == "sync-scenarios-${{ steps.main.outputs.sha }}"
    named = {step.get("name"): step for step in steps}
    assert "cache-hit != 'true'" in named["Run goal scenarios"]["if"]
    for step in steps[steps.index(by_id["queue"]) + 1:]:
        assert "steps.queue.outputs.superseded != 'true'" in step["if"], step
