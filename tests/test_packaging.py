"""How ubiq ships: the Gherkin parser is an optional extra, `ubiq[gherkin]`."""

import json
import subprocess
import sys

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
