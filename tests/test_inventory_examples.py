"""The inventory example runs the examples of a Markdown table against its service, with no agent.

Step `inventory-change-from-markdown` of plan no-code-dogfood (decision 0033) proves itself in
the example's own scripts, which these tests run. They need Node and network access for
`npm ci`, so they run only where UBIQ_RUN_RECIPE=1, the jobs that prove records for the sync. A
skip withholds the proof; it never counts as a pass.
"""
import fcntl
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[1] / "examples/inventory"

pytestmark = pytest.mark.repo


@pytest.fixture(scope="session")
def example():
    """The example with its dependencies installed once, even when workers start together."""
    if os.environ.get("UBIQ_RUN_RECIPE") != "1":
        pytest.skip("set UBIQ_RUN_RECIPE=1 to run the inventory example")
    if shutil.which("npm") is None or shutil.which("node") is None:
        pytest.skip("the inventory example needs node and npm")
    # The example's `npm run check` calls `python3 -m ubiq.cli`, so python3 must be the interpreter under test.
    env = {**os.environ, "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}"}
    with open(EXAMPLE / ".npm-ci.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (EXAMPLE / "node_modules/.bin/tsx").exists():
            done = subprocess.run(["npm", "ci"], cwd=EXAMPLE, env=env, capture_output=True, text=True, timeout=600, check=False)
            assert done.returncode == 0, (done.stdout + done.stderr)[-4000:]
    return env


def run(env, *command):
    done = subprocess.run(command, cwd=EXAMPLE, env=env, capture_output=True, text=True, timeout=600, check=False)
    return done.returncode, done.stdout + done.stderr


def test_the_table_runs_against_the_service_and_agrees_with_its_requirement(example):
    status, output = run(example, "node", "--import", "tsx", "scripts/examples.ts")
    assert status == 0, output[-4000:]
    assert "Examples passed: 3 run against the service" in output


def test_the_unit_tests_of_the_runner_and_the_generator_pass(example):
    status, output = run(example, "node", "--import", "tsx", "--test", "tests/examples.test.ts")
    assert status == 0, output[-4000:]


def test_the_generated_feature_is_parsed_and_run_by_cucumber_with_every_step_passing(example):
    status, output = run(example, "npm", "run", "check")
    assert status == 0, output[-4000:]
    assert "generated example scenarios" in output


def test_a_changed_requirement_sentence_and_a_faulty_rewrite_fail_the_examples(example):
    status, output = run(example, "npm", "run", "test:mutations")
    assert status == 0, output[-4000:]
    assert "Detected: changed requirement sentence" in output
    assert "Detected: double release against the examples" in output
    assert "Detected: requirement with no rows" in output
    assert "Detected: wrong row in a second table" in output
