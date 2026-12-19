"""The lint and type settings are stated: the rule set, the lint paths, and the typed marker."""
from __future__ import annotations

import re
import shlex
import subprocess
from pathlib import Path, PurePosixPath

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.repo


def _section(name: str) -> str:
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    found = re.search(rf"^\[{re.escape(name)}\]\n(.*?)(?=^\[|\Z)", text, re.MULTILINE | re.DOTALL)
    assert found, f"pyproject.toml has no [{name}] section"
    return found.group(1)


def test_ruff_states_its_rule_selection():
    """Without `select`, the rules are whatever the pinned ruff enables by default, which an upgrade changes."""
    assert re.search(r"^select = \[", _section("tool.ruff.lint"), re.MULTILINE)


def test_ci_lints_every_python_file_outside_the_research_prototypes_and_the_starter():
    """The quality job's `ruff check` paths cover each tracked Python file but the throwaway prototypes and the starter's sample code, which is copied into other repositories."""
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    [command] = re.findall(r"run: (ruff check[^\n]*)", ci)
    paths = [PurePosixPath(arg) for arg in shlex.split(command)[2:] if not arg.startswith("-")]
    tracked = subprocess.run(["git", "ls-files", "*.py"], cwd=ROOT, capture_output=True, text=True,
                             check=True).stdout.split()
    unlinted = [name for name in tracked
                if not name.startswith(("docs/research/", "examples/starter/"))
                and not any(PurePosixPath(name) == path or path in PurePosixPath(name).parents for path in paths)]
    assert unlinted == []


def test_the_package_ships_the_typed_marker():
    """`py.typed` tells type checkers of a project that imports ubiq to read its annotations (PEP 561)."""
    assert (ROOT / "src/ubiq/py.typed").is_file()
    assert '"py.typed"' in _section("tool.setuptools.package-data")
