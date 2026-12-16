"""The Markdown specs in docs/specs keep their scenarios in fenced blocks, and each one runs in CI."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("pytest_bdd")  # the minimum-dependency and wheel jobs install pytest only

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "specs" / "readme-membership.md"
BINDING = ROOT / "tests" / "scenarios" / "test_spec_scenarios.py"


def test_every_scenario_of_the_readme_membership_spec_passes():
    written = re.findall(r"^\s*Scenario: (.+)$", SPEC.read_text(encoding="utf-8"), re.MULTILINE)
    assert len(written) >= 5
    done = subprocess.run([sys.executable, "-m", "pytest", str(BINDING), "-q", "-p", "no:cacheprovider"],
                          cwd=ROOT, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
    # The binding loads every spec in docs/specs, so the count covers more than this one spec.
    passed = re.search(r"(\d+) passed", done.stdout)
    assert passed and int(passed.group(1)) >= len(written), done.stdout
    assert "skipped" not in done.stdout and "failed" not in done.stdout, done.stdout


def test_the_authoring_proof_scenarios_are_in_the_spec_and_the_proof_page_names_them():
    spec = SPEC.read_text(encoding="utf-8")
    proof = " ".join((ROOT / "docs" / "proofs" / "spec-first-authoring.md").read_text(encoding="utf-8").split())
    for scenario in ("A README with no managed section is reported as missing the section",
                     "A configured field name declares membership"):
        assert f"Scenario: {scenario}" in spec
        assert scenario in proof
