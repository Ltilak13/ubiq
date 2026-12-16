"""Pull request checks run once per stack: at the top pull request, whose branch holds every lower layer."""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
GATE = "needs.stack.outputs.top == 'true'"
# A pull request title belongs to that pull request alone, so every layer checks its own. The decision
# gate marks each layer above an unaccepted decision, so it must run on the layers the top gate skips.
PER_PULL_REQUEST = {("pr-title.yml", "pr-title"), ("decision-gate.yml", "decision-gate")}


def _pull_request_jobs():
    for path in sorted(WORKFLOWS.glob("*.yml")):
        workflow = yaml.safe_load(path.read_text())
        triggers = workflow.get("on", workflow.get(True)) or {}
        if "pull_request" not in triggers:
            continue
        for name, job in workflow["jobs"].items():
            condition = str(job.get("if", ""))
            scheduled_only = condition == "github.event_name == 'schedule'"
            if name != "stack" and not scheduled_only and (path.name, name) not in PER_PULL_REQUEST:
                yield pytest.param(path.name, workflow, name, job, id=f"{path.name}:{name}")


@pytest.mark.parametrize("workflow_file, workflow, name, job", list(_pull_request_jobs()))
def test_every_pull_request_job_runs_only_at_the_top_of_a_stack(workflow_file, workflow, name, job):
    needs = job.get("needs")
    assert needs == "stack" or "stack" in (needs or []), f"{workflow_file} job {name} does not wait for the stack gate"
    # A matrix job gates each step instead, so its required checks still report by name.
    gated = GATE in str(job.get("if", "")) or all(GATE in str(step.get("if", "")) for step in job["steps"])
    assert gated, f"{workflow_file} job {name} runs below the top of a stack"
    assert workflow["jobs"]["stack"]["uses"] == "./.github/workflows/stack-top.yml"


def test_the_sync_still_applies_when_a_lower_pull_request_closes():
    job = yaml.safe_load((WORKFLOWS / "github-sync.yml").read_text())["jobs"]["apply"]
    assert f"({GATE} || github.event.action == 'closed')" in job["if"]
