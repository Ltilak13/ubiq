"""The sync closes a criterion on a fresh passing trial result, and `ubiq next` names a trial that needs a run."""
import json

import pytest
from test_sync import READ, Fake, flags
from test_trial_results import index, runs, trial_repo, write_result

from ubiq.build import load_check_results
from ubiq.cli import main
from ubiq.proof import TRIALS
from ubiq.tracking.sync import cmd_sync
from ubiq.trial_results import with_trials

MARK = "<!-- ubiq-goal: demo-goal AC2 -->"


@pytest.fixture
def token(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "t")


def repo(root, result=None):
    """A repository whose criterion AC2 has issue 5 and names trial `demo`."""
    trial_repo(root)
    goal = root / "goals/demo-goal.md"
    goal.write_text(goal.read_text().replace("    trial: demo\n", "    trial: demo\n    issue: 5\n")
                    + "\n1. AC1: First.\n2. AC2: Second.\n")
    if result is not None:
        write_result(root, result)
    (root / "results.json").write_text(json.dumps({"version": 1, "results": [], "checks": []}))
    return root


def actions(root, capsys, state="open"):
    issue = {"number": 5, "state": state, "body": f"x\n{MARK}", "user": {"login": "github-actions[bot]"}}
    assert cmd_sync(flags(root, dry_run=True, results=str(root / "results.json")), Fake({READ: [issue]}), 0) == 0
    return [a for a in json.loads(capsys.readouterr().out)
            if a["action"] not in ("noop", "warn") and a.get("criterion", "AC2") == "AC2"]


def test_a_fresh_passing_result_closes_the_criterions_issue_with_the_commit(tmp_path, token, capsys):
    [action] = actions(repo(tmp_path, runs("pass", "pass")), capsys)
    assert action["action"] == "close" and action["issue"] == 5
    assert "trial `demo`" in action["comment"] and "fresh and passes" in action["comment"]


def test_a_missing_or_stale_result_leaves_the_issue_open(tmp_path, token, capsys):
    root = repo(tmp_path)
    assert actions(root, capsys) == []
    write_result(root, runs("pass", "pass"))
    (root / "docs/page.md").write_text("Changed.\n")
    assert actions(root, capsys) == []


def test_a_fresh_failing_result_after_the_issue_closed_opens_a_regression(tmp_path, token, capsys):
    root = repo(tmp_path)
    bad = {"files": {"records/new.md": "---\nnick: x\n---\n"}}
    write_result(root, runs("fail", "fail", output=bad))
    [action] = actions(root, capsys, state="closed")
    assert action["action"] == "create" and action["title"].startswith("Regression: ")
    assert "recorded result of the trial fails" in action["body"]


def test_a_failing_result_before_the_issue_closed_changes_nothing(tmp_path, token, capsys):
    root = repo(tmp_path)
    bad = {"files": {"records/new.md": "---\nnick: x\n---\n"}}
    write_result(root, runs("fail", "fail", output=bad))
    assert actions(root, capsys) == []


def test_without_a_results_file_the_trial_stays_undecided(tmp_path, token, capsys):
    root = repo(tmp_path, runs("pass", "pass"))
    assert with_trials(None, index(root)) is None
    assert with_trials({}, index(root)) == {(TRIALS, "demo"): "passed"}


def test_the_check_command_reads_a_fresh_trial_outcome_with_the_results_file(tmp_path):
    root = repo(tmp_path, runs("pass", "pass"))
    assert load_check_results(root / "results.json", root) == {(TRIALS, "demo"): "passed"}
    write_result(root, runs("fail", "fail", output={"files": {"records/new.md": "---\nnick: x\n---\n"}}))
    assert load_check_results(root / "results.json", root) == {(TRIALS, "demo"): "failed"}


def test_ubiq_next_says_which_criterion_needs_a_run_of_its_trial(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    root = repo(tmp_path)
    (root / "plans").mkdir()
    (root / "ubiq.yaml").write_text((root / "ubiq.yaml").read_text() + '    - {glob: "plans/*.md", kind: plan}\n')
    (root / "plans/p.md").write_text("---\nname: p\nstatus: active\nissue: 1\ntrunk: main\nsteps:\n"
                                     "  a: {issue: 2, requires: []}\n---\n")
    assert main(["next", "--root", str(root)]) == 0
    assert "note: trial demo needs a run: it has no result, so demo-goal AC2 is not met" in capsys.readouterr().err
    write_result(root, runs("pass", "pass"))
    assert main(["next", "--root", str(root)]) == 0
    assert "needs a run" not in capsys.readouterr().err


def test_a_trial_with_a_missing_input_is_still_reported_by_ubiq_next(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    root = repo(tmp_path, runs("pass", "pass"))
    (root / "plans").mkdir()
    (root / "ubiq.yaml").write_text((root / "ubiq.yaml").read_text() + '    - {glob: "plans/*.md", kind: plan}\n')
    (root / "plans/p.md").write_text("---\nname: p\nstatus: active\nissue: 1\ntrunk: main\nsteps:\n"
                                     "  a: {issue: 2, requires: []}\n---\n")
    (root / "personas/reader.md").unlink()
    assert main(["next", "--root", str(root)]) == 0
    assert "note: trial demo has an input that is missing" in capsys.readouterr().err
