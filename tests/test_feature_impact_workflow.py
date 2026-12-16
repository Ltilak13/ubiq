"""CI shows the failing scenarios of a pull request under the feature that owns them."""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def steps(job):
    workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    return workflow["jobs"][job]["steps"]


@pytest.mark.repo
def test_feature_impact_reads_the_head_results_that_an_earlier_step_wrote():
    found = steps("sync-check")
    [impact] = [s for s in found if "ubiq impact" in s.get("run", "")]
    assert "--features" in impact["run"]
    assert '--results "$RUNNER_TEMP/head-results.json"' in impact["run"]
    writer = next(i for i, s in enumerate(found) if "head-scenarios" in s.get("run", ""))
    assert writer < found.index(impact)
    assert impact.get("continue-on-error") is True
    assert "!cancelled()" in impact["if"]  # an earlier failing step must not hide the report


@pytest.mark.repo
def test_feature_impact_adds_no_api_read():
    [impact] = [s for s in steps("sync-check") if "ubiq impact" in s.get("run", "")]
    assert "GITHUB_TOKEN" not in impact.get("env", {})
    assert not [s for s in steps("coverage") if "--features" in s.get("run", "")]
