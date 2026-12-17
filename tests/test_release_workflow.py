"""The release workflow's PyPI job: trusted publishing from the checked wheel, inert until the owner opts in."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = yaml.safe_load((ROOT / ".github/workflows/release-version.yml").read_text())
TEXT = (ROOT / ".github/workflows/release-version.yml").read_text()


def test_release_publishes_the_built_distribution_after_checks():
    jobs = WORKFLOW["jobs"]
    job = jobs["publish-pypi"]
    assert job["needs"] == "release"
    assert "PYPI_PUBLISH" in job["if"], "the job stays inert until the owner sets the variable"
    assert "needs.release.outputs.published == 'true'" in job["if"]
    assert job["environment"] == "pypi"
    run = "\n".join(step.get("run", "") for step in job["steps"])
    # It uploads the wheel that the release job validated, smoke-tested, and published.
    assert "gh release download" in run and "*.whl" in run
    publish = job["steps"][-1]
    assert publish["uses"] == "pypa/gh-action-pypi-publish@7245906fb61fa33a13554f9d5fb856fe61758086"
    assert "# v1.14.3" in TEXT.split("gh-action-pypi-publish@", 1)[1].splitlines()[0]
    assert publish["with"] == {"packages-dir": "dist"}, "no token input: the action uses trusted publishing"
    assert "twine upload" not in TEXT and "mint_pypi_token" not in TEXT
    assert "published" in jobs["release"]["outputs"]


def test_publish_job_uses_trusted_publishing_and_no_token():
    job = WORKFLOW["jobs"]["publish-pypi"]
    assert job["permissions"] == {"contents": "read", "id-token": "write"}
    assert "secrets." not in TEXT.split("publish-pypi:", 1)[1]
    assert "PYPI_API_TOKEN" not in TEXT
    # The other job gets no id-token permission.
    assert "id-token" not in (WORKFLOW["jobs"]["release"].get("permissions") or {})
    assert "id-token" not in (WORKFLOW.get("permissions") or {})
