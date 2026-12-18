"""How ubiq ships: the Gherkin parser is an optional extra, `ubiq[gherkin]`."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HINT = "pip install 'ubiq[gherkin]'"

GOAL = """---
name: demo-goal
status: active
criteria:
  AC1:
    scenario: true
---

1. AC1: First.
"""
CONFIG = ('glossary:\n  - {glob: "goals/*-goal.md", term_field: name, ns: goal}\ndocs: ["goals/*.md"]\n'
          'sync:\n  repo: o/r\n  records:\n    - {glob: "goals/*-goal.md", kind: goal}\n')


def without_gherkin(root, *argv):
    """Run `ubiq ARGV` in a process where `import gherkin` fails, as in an install without the extra."""
    code = ("import sys; sys.modules['gherkin'] = None\n"
            "from ubiq.cli import main\n"
            "sys.exit(main(sys.argv[1:]))")
    return subprocess.run([sys.executable, "-c", code, *argv, "--root", str(root)],
                          capture_output=True, text=True, check=False)


def project(root, feature):
    (root / "goals").mkdir()
    (root / "goals/demo-goal.md").write_text(GOAL)
    if feature:
        (root / "goals/demo-goal.feature").write_text("Feature: Demo\n  @AC1\n  Scenario: first\n    Given x\n")
    (root / "ubiq.yaml").write_text(CONFIG)
    return root


def test_scenario_commands_name_the_gherkin_extra_when_missing(tmp_path):
    project(tmp_path, feature=True)
    run = without_gherkin(tmp_path, "check", "--json")
    assert run.returncode != 0
    messages = [d["message"] for d in json.loads(run.stdout)["diagnostics"]]
    assert any(HINT in m for m in messages), run.stdout + run.stderr
    assert "Traceback" not in run.stderr


def test_check_runs_without_gherkin(tmp_path):
    project(tmp_path, feature=False)
    run = without_gherkin(tmp_path, "check", "--json")
    diagnostics = json.loads(run.stdout)["diagnostics"]
    assert not any(HINT in d["message"] for d in diagnostics), run.stdout
    assert "Traceback" not in run.stderr


ROOT = Path(__file__).resolve().parents[1]


def _pyproject():
    tomllib = pytest.importorskip("tomllib")  # Python 3.11 and later
    return tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]


def test_core_install_has_no_gherkin_dependency():
    project = _pyproject()
    assert not [d for d in project["dependencies"] if d.startswith("gherkin")]
    assert any(d.startswith("gherkin-official") for d in project["optional-dependencies"]["gherkin"])


def test_dev_extra_includes_the_gherkin_extra():
    project = _pyproject()
    gherkin = project["optional-dependencies"]["gherkin"]
    dev = project["optional-dependencies"]["dev"]
    assert "ubiq[gherkin]" in dev or all(d in dev for d in gherkin)


def test_ci_jobs_that_run_ubiq_check_install_the_gherkin_extra():
    for name in ("ci.yml", "github-sync.yml", "decision-gate.yml", "inventory-example.yml"):
        for line in (ROOT / ".github/workflows" / name).read_text().splitlines():
            if "pip install" in line and ("-e ." in line or "-e '.'" in line or '-e "."' in line):
                raise AssertionError(f"{name}: installs the core package only: {line.strip()}")


def test_action_installs_the_gherkin_extra():
    """The action runs `ubiq check` on adopters' repositories, which may hold scenarios."""
    install = [line for line in (ROOT / "action.yml").read_text().splitlines() if "pip install" in line]
    assert install and all("[gherkin]" in line for line in install), install


def test_package_job_installs_the_wheel_without_the_extra():
    text = (ROOT / ".github/workflows/ci.yml").read_text()
    package = text.split("\n  package:\n", 1)[1].split("\n  action:\n", 1)[0]
    assert "pip install dist/*.whl" in package or "-m pip install dist/*.whl 'pytest" in package
    assert "ubiq[gherkin]" not in package.split("pip check", 1)[0]
