"""The action table in docs/github-sync.md is pinned to the classes in `ubiq.tracking.sync`."""

import ast
import re
from pathlib import Path

import pytest

from ubiq.tracking import sync

pytestmark = pytest.mark.repo

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "github-sync.md"


def table() -> dict[str, str]:
    """Each row of the Action table: the action name and its `Counts as` cell."""
    text = DOC.read_text(encoding="utf-8")
    section = text.split("## How it plans", 1)[1].split("\n## ", 1)[0]
    rows = [line for line in section.splitlines() if line.startswith("|")]
    header = [c.strip() for c in rows[0].strip("|").split("|")]
    assert header[:3] == ["Action", "Counts as", "Meaning"], header
    found: dict[str, str] = {}
    for line in rows[2:]:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        name = re.fullmatch(r"`([a-z-]+)`", cells[0])
        assert name, line
        assert name[1] not in found, f"duplicate row: {name[1]}"
        found[name[1]] = cells[1]
    return found


def emitted() -> set[str]:
    """Every action name a dict literal in `src/ubiq` builds under the `action` key."""
    names: set[str] = set()
    for path in (ROOT / "src" / "ubiq").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Dict):
                for key, value in zip(node.keys, node.values):
                    if (isinstance(key, ast.Constant) and key.value == "action"
                            and isinstance(value, ast.Constant) and isinstance(value.value, str)):
                        names.add(value.value)
    return names


def test_every_emitted_action_has_a_class():
    assert emitted() <= set(sync.ACTIONS), sorted(emitted() - set(sync.ACTIONS))
    assert set(sync.ACTIONS) <= emitted(), sorted(set(sync.ACTIONS) - emitted())


def test_table_rows_are_the_actions_of_the_code():
    rows = set(table())
    assert rows == set(sync.ACTIONS), (sorted(set(sync.ACTIONS) - rows), sorted(rows - set(sync.ACTIONS)))


def test_table_classes_are_the_classes_of_the_code():
    assert table() == sync.ACTIONS


def test_the_drift_check_reads_the_classes():
    for name, counts_as in sync.ACTIONS.items():
        found = sync.drift([{"action": name, "drift": False}])
        assert bool(found) == (counts_as in (sync.DRIFT, sync.REPORT)), name
    assert sync.drift([{"action": "unbacked", "drift": True}])
