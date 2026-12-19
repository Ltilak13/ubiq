"""The goal and feature starter passes `ubiq check` after it is copied, and the check can fail it."""
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
STARTER = ROOT / "examples/starter"
SYNC = ROOT / "scripts/sync_starter_schemas.py"


def instantiate(tmp_path: Path) -> Path:
    copy = tmp_path / "adopter"
    shutil.copytree(STARTER, copy)
    return copy


def test_a_copy_of_the_starter_passes_check_with_every_map_current(tmp_path, capsys):
    copy = instantiate(tmp_path)
    assert main(["check", "--root", str(copy)]) == 0
    assert "0 errors, 0 warnings" in capsys.readouterr().out
    assert main(["maps", "--root", str(copy)]) == 0
    assert "current" in capsys.readouterr().out


def test_an_edited_criterion_leaves_the_map_stale_until_maps_writes_it(tmp_path, capsys):
    copy = instantiate(tmp_path)
    goal = copy / "docs/goals/greeting-goal.md"
    text = goal.read_text().replace("assessment: partial", "assessment: unassessed", 1)
    goal.write_text(text.replace("    missing_checks: A test that covers a blank name.\n", "", 1))  # only a partial criterion has it
    main(["check", "--root", str(copy)])
    assert "W016" in capsys.readouterr().out
    assert main(["maps", "--root", str(copy), "--write"]) == 0
    capsys.readouterr()
    assert main(["check", "--root", str(copy)]) == 0


def test_a_criterion_whose_cited_test_is_gone_is_reported_at_its_map(tmp_path, capsys):
    copy = instantiate(tmp_path)
    (copy / "tests/test_greeting.py").write_text("")
    main(["check", "--root", str(copy)])
    out = capsys.readouterr().out
    assert "W016" in out and "anchor not found" in out


def test_a_goal_with_an_unknown_assessment_fails_check(tmp_path, capsys):
    copy = instantiate(tmp_path)
    goal = copy / "docs/goals/greeting-goal.md"
    goal.write_text(goal.read_text().replace("assessment: partial", "assessment: finished", 1))
    assert main(["check", "--root", str(copy)]) == 1
    assert "greeting-goal.md" in capsys.readouterr().out


def test_the_starter_schemas_match_the_schemas_of_this_repository():
    result = subprocess.run([sys.executable, str(SYNC), "--check"], check=False, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout


def test_the_starter_schemas_name_no_reader_symbols():
    spec = importlib.util.spec_from_file_location("sync_starter_schemas", SYNC)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for name in module.SCHEMAS:
        assert "x-ubiq:" not in (STARTER / ".ubiq/schemas" / name).read_text()
