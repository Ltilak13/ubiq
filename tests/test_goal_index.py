"""The generated list of goal records in the goals README."""
from pathlib import Path

import pytest
import yaml

from ubiq.cli import main
from ubiq.config import load_config
from ubiq.goal_index import INDEX_END, INDEX_START, index_rows, load_goals
from ubiq.index import Index

ROOT = Path(__file__).resolve().parents[1]
GOALS = ROOT / "docs/goals"
CONFIG = "docs: ['**/*.md']\nsync:\n  repo: o/r\n  records:\n    - {glob: 'goals/*-goal.md', kind: goal}\n"


def goal(root, stem, title, status="active", summary="What it owns", prefix="Goal: "):
    (root / "goals").mkdir(exist_ok=True)
    (root / f"goals/{stem}-goal.md").write_text(
        f"---\nname: {stem}-goal\nstatus: {status}\nsummary: {summary}\ncriteria:\n  AC1:\n    assessment: unassessed\n"
        f"---\n\n# {prefix}{title}\n\nBody.\n")


def repo(root, readme="# Goals\n\n<!-- ubiq-goals:start -->\nold\n<!-- ubiq-goals:end -->\n"):
    (root / "ubiq.yaml").write_text(CONFIG)
    goal(root, "beta", "second goal", status="proposed", summary="Second things")
    goal(root, "alpha", "first goal", summary="First things")
    if readme is not None:
        (root / "goals/README.md").write_text(readme)


def test_the_list_renders_each_goal_from_its_record(tmp_path):
    repo(tmp_path)
    goals = load_goals(Index(load_config(tmp_path)))
    assert index_rows(goals, tmp_path / "goals")[2:] == [
        "| Goal | Status | Owns |", "| --- | --- | --- |",
        "| [First goal](alpha-goal.md) | active | First things |",
        "| [Second goal](beta-goal.md) | proposed | Second things |"]
    assert INDEX_START == "<!-- ubiq-goals:start -->" and INDEX_END == "<!-- ubiq-goals:end -->"


def test_a_goal_without_a_heading_is_titled_by_its_name(tmp_path):
    repo(tmp_path)
    (tmp_path / "goals/alpha-goal.md").write_text(
        "---\nname: alpha-goal\nstatus: active\nsummary: x\ncriteria: {AC1: {assessment: unassessed}}\n---\n\nBody.\n")
    rows = index_rows(load_goals(Index(load_config(tmp_path))), tmp_path / "goals")
    assert "| [alpha-goal](alpha-goal.md) | active | x |" in rows


def test_a_stale_list_is_reported_and_maps_write_repairs_it(tmp_path, capsys):
    repo(tmp_path)
    assert main(["check", "--root", str(tmp_path)]) == 1
    assert "the generated goal list is out of date; run `ubiq maps --write`" in capsys.readouterr().out
    assert main(["maps", "--root", str(tmp_path), "--write"]) == 0
    assert "| [First goal](alpha-goal.md) | active | First things |" in (tmp_path / "goals/README.md").read_text()
    assert "the generated goal list" not in (main(["check", "--root", str(tmp_path)]), capsys.readouterr().out)[1]


def test_a_summary_edit_makes_the_list_stale(tmp_path, capsys):
    repo(tmp_path)
    assert main(["maps", "--root", str(tmp_path), "--write"]) == 0
    goal(tmp_path, "alpha", "first goal", summary="Changed")
    assert main(["maps", "--root", str(tmp_path)]) == 1
    assert "+| [First goal](alpha-goal.md) | active | Changed |" in capsys.readouterr().out


def test_without_goal_records_nothing_is_generated_or_reported(tmp_path, capsys):
    (tmp_path / "ubiq.yaml").write_text(CONFIG)
    (tmp_path / "goals").mkdir()
    (tmp_path / "goals/README.md").write_text("# Goals\n\n<!-- ubiq-goals:start -->\nkept\n<!-- ubiq-goals:end -->\n")
    assert main(["maps", "--root", str(tmp_path), "--write"]) == 2  # nothing in this repository is generated
    assert "kept" in (tmp_path / "goals/README.md").read_text()
    assert main(["check", "--root", str(tmp_path)]) == 0
    assert "goal list" not in capsys.readouterr().out


def test_a_readme_without_markers_opts_out(tmp_path, capsys):
    repo(tmp_path, readme="# Goals\n\nHand written.\n")
    assert main(["maps", "--root", str(tmp_path), "--write"]) == 2  # nothing in this repository is generated
    assert (tmp_path / "goals/README.md").read_text() == "# Goals\n\nHand written.\n"
    main(["check", "--root", str(tmp_path)])
    assert "goal list" not in capsys.readouterr().out


@pytest.mark.repo
def test_this_repositorys_goals_readme_is_current(capsys):
    assert main(["maps", "--root", str(ROOT)]) in (0, 1)
    assert "docs/goals/README.md" not in capsys.readouterr().out
    assert main(["check", "--root", str(ROOT), "--json"]) in (0, 1)
    assert "the generated goal list" not in capsys.readouterr().out


@pytest.mark.repo
def test_every_goal_has_a_summary_and_the_goal_schema_requires_it():
    schema = yaml.safe_load((ROOT / ".ubiq/schemas/goal.yaml").read_text())
    assert "summary" in schema["required"] and "summary" in schema["properties"]
    goals = load_goals(Index(load_config(ROOT)))
    assert len(goals) == len(list(GOALS.glob("*-goal.md")))
    assert [g["name"] for g in goals if not str(g["summary"]).strip() or g["summary"] == "-"] == []
