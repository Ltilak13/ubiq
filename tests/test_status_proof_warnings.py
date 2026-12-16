"""A record whose `status` contradicts its proof is a warning: W022, W024, and the proposed-plan note."""
import json
from pathlib import Path

from test_advances import CHECKED, TEST, results_file, synced, token  # noqa: F401
from test_decision_records import repo, text
from test_record_scenarios import codes

from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]


def goal_repo(root, goal_status, plan_status, step_extra="    advances:\n      - goal: demo-goal\n        criterion: AC1\n"):
    (root / "goals").mkdir()
    (root / "plans").mkdir()
    (root / "goals/demo-goal.md").write_text(
        f"---\nname: demo-goal\nstatus: {goal_status}\ncriteria:\n  AC1:\n    assessment: unassessed\n    support: []\n    gap: g\n---\n\n1. AC1: First.\n")
    (root / "plans/demo.md").write_text(
        f"---\nname: demo\nstatus: {plan_status}\nissue: 10\nsteps:\n  first:\n    requires: []\n{step_extra}---\n\nPlan.\n")
    (root / "ubiq.yaml").write_text(
        'sync:\n  repo: o/r\n  records:\n    - {glob: "goals/*-goal.md", kind: goal}\n'
        '    - {glob: "plans/*.md", kind: plan}\n')
    return root


def test_a_proposed_goal_that_an_active_plan_advances_is_w024(tmp_path, capsys):
    goal_repo(tmp_path, "proposed", "active")
    [(name, message)] = codes(tmp_path, capsys, "W024")
    assert name == "demo-goal.md" and "plan demo is active" in message


def test_w024_is_silent_for_an_active_goal_or_a_proposed_plan(tmp_path, capsys):
    goal_repo(tmp_path / "a", "active", "active") if (tmp_path / "a").mkdir() is None else None
    goal_repo(tmp_path / "b", "proposed", "proposed") if (tmp_path / "b").mkdir() is None else None
    assert codes(tmp_path / "a", capsys, "W024") == [] and codes(tmp_path / "b", capsys, "W024") == []


def decision_repo(root, status, linked_from):
    repo(root, {"0001-alpha.md": text("alpha", status=status)})
    (root / "other.md").write_text("# Other\n\nSee [the rule](d/0001-alpha.md).\n" if linked_from else "# Other\n")
    config = root / "ubiq.yaml"
    config.write_text(config.read_text().replace('docs: ["d/*.md"]', 'docs: ["d/*.md", "other.md"]'))
    return root


def test_a_proposed_decision_that_a_document_cites_is_w022(tmp_path, capsys):
    decision_repo(tmp_path, "proposed", True)
    [(name, message)] = codes(tmp_path, capsys, "W022")
    assert name == "0001-alpha.md" and "other.md" in message


def test_w022_is_silent_for_an_accepted_or_an_uncited_decision(tmp_path, capsys):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    decision_repo(tmp_path / "a", "accepted", True)
    decision_repo(tmp_path / "b", "proposed", False)
    assert codes(tmp_path / "a", capsys, "W022") == [] and codes(tmp_path / "b", capsys, "W022") == []


def test_the_sync_and_next_note_a_proposed_plan_with_most_steps_proved(tmp_path, token, capsys):  # noqa: F811
    goal_repo(tmp_path, "active", "proposed", step_extra=CHECKED)
    results = results_file(tmp_path, "passed")
    synced(tmp_path, results=results)
    out = capsys.readouterr()
    [action] = [a for a in json.loads(out.out) if a["action"] == "proposed-plan-proved"]
    assert (action["plan"], action["proved"], action["steps"]) == ("demo", 1, 1)
    assert "proposed plan: demo" in out.err
    assert main(["next", "--root", str(tmp_path), "--results", results]) == 0
    assert "proposed plan: demo" in capsys.readouterr().err
    assert main(["next", "--root", str(tmp_path)]) == 0
    assert "proposed plan" not in capsys.readouterr().err
