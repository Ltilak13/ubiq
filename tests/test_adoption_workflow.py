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
            "minimum-dependencies", "pr-title"} <= set(contexts)
