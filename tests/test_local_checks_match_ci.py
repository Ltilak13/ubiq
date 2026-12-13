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
