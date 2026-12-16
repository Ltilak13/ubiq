"""The scenario results of a commit can be cached by one job and read by another checkout.

The `apply` job of github-sync.yml saves the results of each commit of `main`. The `sync-check`
job of ci.yml restores them for a pull request's base, which it checks out in another directory.
"""
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from ubiq.scenarios import load_results

ROOT = Path(__file__).resolve().parents[1]
FEATURE = "Feature: demo\n\n  @AC1\n  Scenario: s\n    Given a thing\n"


def _runner():
    spec = importlib.util.spec_from_file_location("runner", ROOT / "scripts/run_sync_scenarios.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _report(feature):
    return {"version": 1, "results": [{"feature": str(feature), "scenario": "s", "line": 4, "example_index": None,
                                       "example": {}, "labels": ["AC1"], "test": "t", "outcome": "passed"}]}


def test_results_written_in_one_checkout_are_read_in_another(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    for root in (first, second):
        root.mkdir()
        (root / "demo.feature").write_text(FEATURE)
    results = tmp_path / "results.json"

    results.write_text(json.dumps(_report(first / "demo.feature")))
    assert load_results(results, first) and not load_results(results, second)

    report = _runner().portable(_report(first / "demo.feature"), first)
    assert report["results"][0]["feature"] == "demo.feature"
    results.write_text(json.dumps(report))
    assert load_results(results, second) == load_results(results, first) != {}


def test_a_feature_outside_the_checkout_keeps_its_path(tmp_path):
    outside = tmp_path / "elsewhere" / "demo.feature"
    report = _runner().portable(_report(outside), tmp_path / "repo")
    assert report["results"][0]["feature"] == str(outside)


@pytest.mark.parametrize("feature, reused", [("tests/demo.feature", True), ("{base}/tests/demo.feature", True),
                                             ("/another/checkout/tests/demo.feature", False)])
def test_the_base_reuses_restored_results_only_when_it_can_read_their_paths(tmp_path, feature, reused):
    temp = tmp_path / "runner"
    base = temp / "ubiq-sync-base"
    base.mkdir(parents=True)
    restored = json.dumps(_report(feature.format(base=base)))
    (temp / "results.json").write_text(restored)
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    python = stubs / "python"
    python.write_text('#!/usr/bin/env bash\n'
                      'if [[ "$1" == *run_sync_scenarios.py ]]; then echo \'{"version": 1, "results": []}\' > "$2"; exit 0; fi\n'
                      'exec "$TEST_PYTHON" "$@"\n')
    python.chmod(0o755)
    env = {**os.environ, "RUNNER_TEMP": str(temp), "TEST_PYTHON": sys.executable,
           "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}"}
    run = subprocess.run(["bash", str(ROOT / "scripts/sync_check.sh"), "base-scenarios"],
                         cwd=tmp_path, env=env, text=True, capture_output=True, check=False)
    assert run.returncode == 0, run.stderr
    assert ((temp / "results.json").read_text() == restored) is reused
    assert run.stdout.startswith("reusing the cached scenario results") is reused


@pytest.mark.repo
def test_sync_check_restores_the_scenario_results_that_the_sync_on_main_saves():
    """A pull request restores a cache that `main` saved, never one that another pull request saved."""
    saved = {step["id"]: step for step in yaml.safe_load(
        (ROOT / ".github/workflows/github-sync.yml").read_text())["jobs"]["apply"]["steps"] if "id" in step}
    steps = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())["jobs"]["sync-check"]["steps"]
    [restored] = [step for step in steps if str(step.get("uses", "")).startswith("actions/cache@")]
    assert restored["with"]["path"] == saved["scenarios"]["with"]["path"]
    assert restored["with"]["key"] == saved["scenarios"]["with"]["key"].replace("steps.main.", "steps.base.")
    assert "git rev-parse HEAD" in saved["main"]["run"]


def _sync_jobs():
    return yaml.safe_load((ROOT / ".github/workflows/github-sync.yml").read_text())["jobs"]


@pytest.mark.repo
def test_apply_saves_the_scenario_results_before_a_sync_that_can_fail():
    """A sync with findings exits 1, and a cache that a job saves at its end is lost when the job fails."""
    steps = _sync_jobs()["apply"]["steps"]
    named = {step.get("name"): step for step in steps}
    by_id = {step["id"]: step for step in steps if "id" in step}
    save = named["Save the scenario results"]
    assert by_id["scenarios"]["uses"].startswith("actions/cache/restore@")
    assert save["uses"].startswith("actions/cache/save@")
    assert save["with"] == by_id["scenarios"]["with"]
    assert steps.index(named["Run goal scenarios"]) < steps.index(save) < steps.index(named["Create and close issues"])
    # A pull request's cache is out of reach of every other ref.
    assert "github.event_name != 'pull_request'" in save["if"] and "cache-hit != 'true'" in save["if"]


@pytest.mark.repo
@pytest.mark.parametrize("job", ["scenarios", "record-prs", "drift"])
def test_jobs_on_main_reuse_the_scenario_results_of_their_commit(job):
    jobs = _sync_jobs()
    saved = {step["id"]: step for step in jobs["apply"]["steps"] if "id" in step}["scenarios"]
    steps = jobs[job]["steps"]
    by_id = {step["id"]: step for step in steps if "id" in step}
    assert "git rev-parse HEAD" in by_id["main"]["run"]
    assert by_id["scenarios"]["uses"].startswith("actions/cache/restore@")
    assert by_id["scenarios"]["with"] == saved["with"]
    run = next(step for step in steps if step.get("name") == "Run goal scenarios")
    assert run["if"] == "steps.scenarios.outputs.cache-hit != 'true'"


@pytest.mark.repo
def test_record_prs_waits_for_the_scenarios_whatever_their_result():
    """`scenarios` saves the results that `record-prs` restores, and `record-prs` does not wait in
    `apply`'s queue; a failed run must not skip the record."""
    job = _sync_jobs()["record-prs"]
    assert job["needs"] == ["stack", "scenarios"]
    assert job["if"].startswith("!cancelled() && ")


@pytest.mark.repo
def test_the_scenarios_run_outside_the_queue_that_apply_waits_in():
    """Only the GitHub writes need the `goal-issues` queue; the scenarios fill the cache before it."""
    jobs = _sync_jobs()
    job = jobs["scenarios"]
    assert "concurrency" not in job and job["needs"] == "stack"
    assert jobs["apply"]["needs"] == ["stack", "scenarios"]
    # Whenever `apply` runs, `scenarios` runs: its condition is `apply`'s and one more clause.
    assert job["if"].startswith(jobs["apply"]["if"] + " ||")
    steps = job["steps"]
    named = {step.get("name"): step for step in steps}
    by_id = {step["id"]: step for step in steps if "id" in step}
    save = named["Save the scenario results"]
    assert save["uses"].startswith("actions/cache/save@") and save["with"] == by_id["scenarios"]["with"]
    # A pull request run saves under its own ref, which this run's `apply` shares.
    assert save["if"] == "steps.scenarios.outputs.cache-hit != 'true'"
    assert steps.index(named["Run goal scenarios"]) < steps.index(save)
