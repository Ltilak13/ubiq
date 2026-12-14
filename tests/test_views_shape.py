"""Shared code has one home: the check wait, the adoption report, the arrow table, the candidate state and the query filters."""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import push_after_checks


def _defined(path: Path) -> set[str]:
    return {node.name for node in ast.walk(ast.parse(path.read_text()))
            if isinstance(node, (ast.FunctionDef, ast.ClassDef))}


def test_the_release_script_waits_for_checks_with_the_push_script_loop():
    """The release script keeps no copy of the ruleset reader or the check-run poll."""
    release = ROOT / "scripts/release_version.py"
    assert {"latest", "required_checks"} & _defined(release) == set()
    assert "check-runs" not in release.read_text()


def test_a_failed_check_names_the_failure_text_the_caller_gives(monkeypatch):
    runs = {"check_runs": [{"id": 1, "name": "quality", "app": {"id": 7}, "status": "completed",
                            "conclusion": "failure"}]}

    class Done:
        stdout = json.dumps(runs)

    monkeypatch.setenv("GH_REPO", "example/ubiq")
    monkeypatch.setattr(push_after_checks.subprocess, "run", lambda *args, **kwargs: Done())
    with pytest.raises(SystemExit, match="^Required checks failed on the release commit: quality \\(failure\\)$"):
        push_after_checks.wait_for_checks("abc", [("quality", 7)], 0, 0, "Required checks failed on the release commit")
    with pytest.raises(SystemExit, match="^Required checks failed: quality \\(failure\\)$"):
        push_after_checks.wait_for_checks("abc", [("quality", 7)], 0, 0)
