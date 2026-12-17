"""Map sync and the query each state a concept once: the candidate's data and state, and the query filters."""
from __future__ import annotations

import ast
import inspect
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _defined(path: Path) -> set[str]:
    return {node.name for node in ast.walk(ast.parse(path.read_text()))
            if isinstance(node, (ast.FunctionDef, ast.ClassDef))}



def test_map_sync_reads_no_record_again_and_keeps_no_one_entry_tables():
    assert {"CARRIED", "_requires", "_record_data"} & _defined(ROOT / "src/ubiq/view_edits.py") == set()
    assert "CARRIED" not in (ROOT / "src/ubiq/view_edits.py").read_text()
    assert "load_data" not in (ROOT / "src/ubiq/view_edits.py").read_text()

def test_the_state_of_a_map_candidate_is_decided_once_on_the_candidate():
    """The commands read `Candidate.state` instead of testing the view, the blocks and the preset again."""
    from ubiq import cli, record_maps, view_edits

    assert not hasattr(record_maps.Candidate, "missing")
    assert isinstance(record_maps.Candidate.state, property)
    maps = inspect.getsource(cli.cmd_maps)
    assert "stale(" not in maps and "prospective" not in maps and ".missing" not in maps
    assert ".empty" not in inspect.getsource(view_edits)
