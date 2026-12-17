"""Adoption budgets: what a contributor touches to add one record to this repository."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
BUDGET = json.loads((ROOT / "tests/fixtures/adoption-budget.json").read_text(encoding="utf-8"))
SKILL = """---
name: budget-probe
description: Probes how many files adding a skill touches.
readme: root
routes: [skill:maintain-ubiq]
---

# Budget probe

Hands failing checks to [maintain-ubiq](../maintain-ubiq/SKILL.md).
"""
README_ENTRY = ("- **budget-probe**: [Probes how many files adding a skill touches.]"
                "(skills/budget-probe/SKILL.md#description)\n")


def copy_tree(destination: Path) -> None:
    """Copy the tracked files of this checkout, as they are on disk, without git history."""
    names = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True,
                           text=True).stdout.split("\0")
    for name in filter(None, names):
        source = ROOT / name
        if source.is_file():
            (destination / name).parent.mkdir(parents=True, exist_ok=True)
            (destination / name).write_bytes(source.read_bytes())


def snapshot(root: Path) -> dict[str, str]:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and ".git" not in p.parts
            and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts}


@pytest.mark.repo
def test_adding_a_skill_touches_at_most_two_files(tmp_path, capsys):
    budget = BUDGET["files_per_added_skill"]
    copy_tree(tmp_path)
    assert main(["check", "--root", str(tmp_path)]) == 0, capsys.readouterr().out
    before = snapshot(tmp_path)

    # What a contributor does: the skill file, and one README entry that its `readme:` requires.
    skill = tmp_path / "skills/budget-probe/SKILL.md"
    skill.parent.mkdir()
    skill.write_text(SKILL, encoding="utf-8")
    readme = tmp_path / "README.md"
    text = readme.read_text(encoding="utf-8")
    marker = "<!-- ubiq:readme:end -->\n"
    readme.write_text(text.replace(marker, README_ENTRY + marker, 1), encoding="utf-8")
    contributor = {name for name, digest in snapshot(tmp_path).items() if before.get(name) != digest}
    assert contributor == {"skills/budget-probe/SKILL.md", "README.md"}

    capsys.readouterr()
    assert main(["check", "--root", str(tmp_path)]) == 0, capsys.readouterr().out
    # The skill tests that read the tree: the glob lists the new skill, and its docs install.
    done = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", "repo",
         "tests/test_skill_install.py"],
        cwd=tmp_path, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout + done.stderr

    touched = {name for name, digest in snapshot(tmp_path).items() if before.get(name) != digest}
    assert len(touched) <= budget, sorted(touched)
    assert touched == contributor, sorted(touched ^ contributor)
