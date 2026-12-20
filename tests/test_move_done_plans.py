"""`scripts/move_done_plans.py` moves a `done` plan to `docs/plans/done/` and keeps its links working."""
import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import move_done_plans

PLAN = "---\nname: {name}\nstatus: {status}\nissue: 1\nsteps: {{}}\n---\n\n# {name}\n\n{body}\n"
FENCE = "```"


def repository(root: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)


def run(root: Path, capsys) -> tuple[list[dict[str, str]], str]:
    assert move_done_plans.main([str(root)]) == 0
    captured = capsys.readouterr()
    return json.loads(captured.out), captured.err


def test_a_done_plan_and_its_feature_file_move_and_a_plan_with_work_stays(tmp_path, capsys):
    repository(tmp_path, {
        "docs/plans/old.md": PLAN.format(name="old", status="done", body="x"),
        "docs/plans/old.feature": "Feature: old\n",
        "docs/plans/live.md": PLAN.format(name="live", status="active", body="x"),
        "docs/plans/README.md": "# Plans\n",
    })
    moved, _ = run(tmp_path, capsys)
    assert moved == [{"from": "docs/plans/old.md", "to": "docs/plans/done/old.md"},
                     {"from": "docs/plans/old.feature", "to": "docs/plans/done/old.feature"}]
    assert sorted(p.name for p in (tmp_path / "docs/plans").glob("*.*")) == ["README.md", "live.md"]
    assert sorted(p.name for p in (tmp_path / "docs/plans/done").iterdir()) == ["old.feature", "old.md"]
    # git sees a rename, so the job's commit carries both sides.
    status = subprocess.run(["git", "status", "--porcelain"], cwd=tmp_path, check=True, capture_output=True, text=True).stdout
    assert "A  docs/plans/done/old.md" in status and "docs/plans/old.md" not in status.replace("done/old.md", "")


def test_links_to_a_moved_plan_and_links_inside_it_reach_the_same_files(tmp_path, capsys):
    repository(tmp_path, {
        "docs/plans/old.md": PLAN.format(
            name="old", status="done",
            body="See [live](live.md#steps), [the goal](../goals/g.md), [a peer](other.md), and [here](#old)."),
        "docs/plans/other.md": PLAN.format(name="other", status="done", body="Back to [old](old.md)."),
        "docs/plans/live.md": PLAN.format(name="live", status="active", body="After [old](old.md#old) and [web](https://example.com/old.md)."),
        "docs/goals/g.md": "# G\n\n[old](../plans/old.md) and [live](../plans/live.md)\n",
        "README.md": "[plans](docs/plans/) and [old](docs/plans/old.md)\n",
    })
    run(tmp_path, capsys)
    old = (tmp_path / "docs/plans/done/old.md").read_text()
    assert "[live](../live.md#steps), [the goal](../../goals/g.md), [a peer](other.md), and [here](#old)." in old
    assert "Back to [old](old.md)." in (tmp_path / "docs/plans/done/other.md").read_text()
    assert "After [old](done/old.md#old) and [web](https://example.com/old.md)." in (tmp_path / "docs/plans/live.md").read_text()
    assert (tmp_path / "docs/goals/g.md").read_text() == "# G\n\n[old](../plans/done/old.md) and [live](../plans/live.md)\n"
    assert (tmp_path / "README.md").read_text() == "[plans](docs/plans/) and [old](docs/plans/done/old.md)\n"


def test_a_link_in_code_is_left_alone_and_a_file_that_is_not_markdown_is_reported(tmp_path, capsys):
    example = f"{FENCE}md\n[old](old.md)\n{FENCE}\n\nInline `[old](old.md)` too.\n"
    repository(tmp_path, {
        "docs/plans/old.md": PLAN.format(name="old", status="done", body="x"),
        "docs/plans/live.md": PLAN.format(name="live", status="active", body=example),
        "tests/test_x.py": 'PLAN = "docs/plans/old.md"\n',
    })
    _, err = run(tmp_path, capsys)
    assert example in (tmp_path / "docs/plans/live.md").read_text()
    assert err.splitlines() == ["tests/test_x.py still names docs/plans/old.md; fix it by hand"]


def test_a_second_run_moves_nothing(tmp_path, capsys):
    repository(tmp_path, {"docs/plans/old.md": PLAN.format(name="old", status="done", body="x")})
    run(tmp_path, capsys)
    before = (tmp_path / "docs/plans/done/old.md").read_text()
    assert run(tmp_path, capsys) == ([], "")
    assert (tmp_path / "docs/plans/done/old.md").read_text() == before


@pytest.mark.repo
def test_the_record_prs_job_moves_done_plans_before_the_maps_and_commits_both_sides_of_a_move():
    job = yaml.safe_load((ROOT / ".github/workflows/github-sync.yml").read_text())["jobs"]["record-prs"]
    runs = [step.get("run", "") for step in job["steps"]]
    record = next(run for run in runs if "--record-prs" in run)
    assert record.index("--record-prs") < record.index("scripts/move_done_plans.py") < record.index("ubiq maps --write")
    push = next(run for run in runs if "push_after_checks.py" in run)
    # A move is staged, so the file list is read against HEAD, with a rename as its two paths.
    assert "git diff --name-only --no-renames HEAD" in push


@pytest.mark.repo
def test_a_plan_in_the_plans_folder_is_not_done():
    """The `record-prs` job moves a plan in the commit that sets `status: done`, and an author who sets
    it by hand runs the same script, so no `done` plan stays in `docs/plans/`."""
    assert move_done_plans.moves(ROOT) == {}
