"""The required adoption check must run for every proposed change."""
import json
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.repo
def test_adoption_check_is_unfiltered_and_required():
    workflow = yaml.load(
        (ROOT / ".github/workflows/no-code-checks.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    events = workflow["on"]
    assert events["pull_request"] == ""
    assert events["push"] == {"branches": ["main"]}

    job = workflow["jobs"]["self-adoption-proof"]
    # It runs at the top of each pull request stack, whose branch holds every lower layer,
    # and on every push to main: the gate counts a pull request as lower only when another
    # open pull request targets its head branch.
    assert workflow["jobs"]["stack"]["uses"] == "./.github/workflows/stack-top.yml"
    assert job["needs"] == "stack" and job["if"] == "needs.stack.outputs.top == 'true'"
    assert "continue-on-error" not in job
    commands = [step.get("run", "") for step in job["steps"]]
    assert any("pytest tests/scenarios" in command for command in commands)
    assert any("scripts/check_no_code_recipe.sh" in command for command in commands)
    assert any("scripts/check_self_adoption.py" in command for command in commands)
    assert all("if" not in step and "continue-on-error" not in step for step in job["steps"])

    ruleset = json.loads((ROOT / ".github/rulesets/main-required-checks.json").read_text())
    # Nothing bypasses main's rules; the release runs the checks on its own commit.
    assert ruleset["bypass_actors"] == []
    [required] = [rule for rule in ruleset["rules"] if rule["type"] == "required_status_checks"]
    contexts = [check["context"] for check in required["parameters"]["required_status_checks"]]
    assert contexts.count("self-adoption-proof") == 1
    assert {"action", "inventory", "coverage", "package", "quality", "test (macos-15-intel, 3.14)",
            "minimum-dependencies", "pr-title", "markdownlint", "cited-test-edits",
            "cited-checks-fail-on-base"} <= set(contexts)
    assert len(contexts) == len(set(contexts))
    # The owner decided these stay advisory: a failure shows on the pull request but does not block a merge.
    assert not {"sync-check", "decision-gate"} & set(contexts)


@pytest.mark.repo
def test_the_macos_test_cell_has_room_for_its_slowest_run():
    """Its pytest step takes up to 404 s, and a 10-minute job timeout cancelled the required cell."""
    workflow = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)
    assert int(workflow["jobs"]["test"]["timeout-minutes"]) >= 20


@pytest.mark.repo
def test_each_required_ci_job_reports_on_every_pull_request_and_skips_below_the_stack_top():
    """A required check that is absent blocks a merge; one that is skipped does not."""
    workflow = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)
    assert workflow["on"]["pull_request"] == ""  # no branch or path filter
    for name in ("markdownlint", "cited-test-edits", "cited-checks-fail-on-base"):
        job = workflow["jobs"][name]
        assert "name" not in job, f"{name} would report under another name than its context"
        assert job["needs"] == "stack"
        assert job["if"].startswith("needs.stack.outputs.top == 'true'")


@pytest.mark.repo
def test_ci_runs_the_first_finding_demo():
    workflow = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)
    job = workflow["jobs"]["first-finding-demo"]
    assert job["needs"] == "stack" and job["if"] == "needs.stack.outputs.top == 'true'"
    assert "continue-on-error" not in job
    commands = [step.get("run", "") for step in job["steps"]]
    assert any("pip install" in command for command in commands)
    assert any("scripts/demo_first_finding.sh" in command for command in commands)
    assert all("continue-on-error" not in step and "if" not in step for step in job["steps"])
