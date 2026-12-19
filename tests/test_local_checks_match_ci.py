"""The commands AGENTS.md gives agents match what CI runs, and the recipe script leaves the ambient Python alone."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.repo


def _agents_commands():
    block = re.search(r"```sh\n(.*?)```", (ROOT / "AGENTS.md").read_text(), re.DOTALL).group(1)
    return block


def test_pytest_options_live_in_pyproject():
    text = (ROOT / "pyproject.toml").read_text()
    section = re.search(r"\[tool\.pytest\.ini_options\]\n(.*?)(?:\n\[|\Z)", text, re.DOTALL).group(1)
    assert 'testpaths = ["tests"]' in section
    assert "error::pytest.PytestUnknownMarkWarning" in section


@pytest.mark.parametrize("command", ["scripts/module_map.py --check", "ubiq maps", "ubiq check", "vulture",
                                     "mypy", "ruff check src tests"])
def test_agents_md_lists_each_quality_command_of_ci(command):
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    assert command in ci
    assert command in _agents_commands()


def test_recipe_script_installs_into_its_own_environment_with_the_pinned_pre_commit():
    script = (ROOT / "scripts/check_no_code_recipe.sh").read_text()
    assert "-m venv" in script
    pin = re.search(r'"(pre-commit==[\d.]+)"', (ROOT / "pyproject.toml").read_text()).group(1)
    assert pin in script


def _ci_commands():
    """The single-line `run:` commands of the `quality` and `test` jobs of ci.yml that are checks."""
    import yaml

    jobs = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())["jobs"]
    runs = [step["run"].strip() for job in ("quality", "test") for step in jobs[job]["steps"] if "run" in step]
    return [run for run in runs if "\n" not in run and "pip" not in run.split()[:3]]


def _check_prefix(command):
    """The program and its module or subcommand: the tokens before the first option or `tests/`."""
    tokens = command.split()
    prefix = []
    for i, token in enumerate(tokens):
        if token == "tests/":
            continue
        if token.startswith("-") and not (token == "-m" and i == 1):
            break
        prefix.append(token)
    return prefix


def test_the_finish_script_runs_each_check_command_of_the_quality_and_test_jobs_of_ci():
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import finish_checks
    finally:
        sys.path.remove(str(ROOT / "scripts"))
    script = [list(command) for command in finish_checks.COMMANDS]
    ci = _ci_commands()
    assert len(ci) >= 6
    for command in ci:
        prefix = _check_prefix(command)
        assert any(run[: len(prefix)] == prefix for run in script), f"{command!r} is not run by finish_checks.py"


def test_agents_md_names_the_finish_script_and_lists_the_commands_it_runs():
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import finish_checks
    finally:
        sys.path.remove(str(ROOT / "scripts"))
    text = (ROOT / "AGENTS.md").read_text()
    assert "[finish_checks.py](scripts/finish_checks.py)" in text
    listed = _agents_commands().replace("&&", "\n").replace(".venv/bin/", "")
    for command in finish_checks.COMMANDS:
        assert " ".join(command) in listed
