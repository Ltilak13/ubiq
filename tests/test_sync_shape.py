"""The sync keeps one definition of each idea: structural checks on its modules."""
from __future__ import annotations

import ast
import dataclasses
from pathlib import Path

import ubiq.sync
from ubiq.sync import Desired

SRC = Path(ubiq.sync.__file__).parent


def _names(module: str) -> set[str]:
    """The names a module defines at its top level: functions, classes, and assignments."""
    tree = ast.parse((SRC / f"{module}.py").read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            found.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            found.update(t.id for t in targets if isinstance(t, ast.Name))
    return found


def test_the_sync_has_no_one_line_wrappers_for_attention_stacks_printing_or_feature_paths():
    assert not {"_attention", "_stack_of", "_print_plan", "_feature_path", "FIRST_ONLY"} & _names("sync")


def test_a_desired_item_derives_its_close_reason_from_deferred():
    assert "close_reason" not in {f.name for f in dataclasses.fields(Desired)}
