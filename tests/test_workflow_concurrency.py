"""A push to a pull request cancels the superseded run of the workflows it triggers."""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOWS = ["ci.yml", "no-code-checks.yml", "inventory-example.yml"]


@pytest.mark.repo
@pytest.mark.parametrize("name", WORKFLOWS)
def test_pull_request_runs_are_grouped_per_pull_request_and_cancelled_when_superseded(name):
    text = (ROOT / ".github/workflows" / name).read_text()
    concurrency = yaml.safe_load(text)["concurrency"]
    assert "${{ github.workflow }}" in concurrency["group"]
    assert "github.event.pull_request.number" in concurrency["group"]
    # Only pull request runs are cancelled: a push to main must finish.
    assert concurrency["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}"
