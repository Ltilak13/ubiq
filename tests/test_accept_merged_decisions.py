"""The owner's merge of a decision's pull request is recorded on main as the decision's acceptance."""

import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import accept_merged_decisions as accept

DECISION = "docs/decisions/0002-new.md"
PLAN = "docs/plans/queue.md"
MERGE_SHA = "a" * 40

RECORD = """---
name: new
question: 1
status: proposed
accept_on_merge: true
decided: 2026-12-01
by: proposed in a session,
  for step decide of plan queue
options: [a, b]
outcome:
  - Use a.
---

Why.
"""

PLAN_TEXT = """---
name: queue
status: active
issue: 1
steps:
  decide:
    requires: []
    branch: d/decide
    pr: 7
  build:
    requires: [decide]
    pr: 7
    checks:
      - tests/test_x.py::test_x
  other:
    requires: []
    pr: [6]
---

# Plan
"""


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def repo_with(tmp_path, record=RECORD):
    git(tmp_path, "init", "-q", "-b", "main")
    for path, text in {DECISION: record, PLAN: PLAN_TEXT}.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text)
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "propose")
    return tmp_path, git(tmp_path, "rev-parse", "HEAD")


def fake_api(sha, merged_by="Owner", base="main"):
    pulls = {f"repos/o/r/commits/{sha}/pulls": [
        {"number": 7, "merged_at": "2026-12-13T10:00:00Z", "base": {"ref": base}},
        {"number": 5, "merged_at": None, "base": {"ref": "main"}}],
        "repos/o/r/pulls/7": {"number": 7, "merged_at": "2026-12-13T10:00:00Z", "merge_commit_sha": MERGE_SHA,
                              "merged_by": {"login": merged_by}}}
    return pulls.__getitem__


def front(path):
    return yaml.safe_load(path.read_text().split("---\n")[1])


def test_a_decision_merged_by_the_owner_is_accepted_with_who_merged_it_and_where(tmp_path):
    root, sha = repo_with(tmp_path)
    report = accept.run(root, fake_api(sha), "o/r", "main", "owner")
    record = front(root / DECISION)
    assert record["status"] == "accepted" and str(record["decided"]) == "2026-12-13"
    assert record["by"] == "Owner accepted it by merging pull request 7"
    assert record["accept_on_merge"] is True and record["outcome"] == ["Use a."]
    assert report["accepted"] == [{"decision": DECISION, "pr": 7, "by": record["by"], "steps": ["queue/decide"]}]


def test_the_step_that_tracks_the_decision_is_done_with_a_review_and_tested_steps_are_left_alone(tmp_path):
    root, sha = repo_with(tmp_path)
    accept.run(root, fake_api(sha), "o/r", "main", "Owner")
    steps = front(root / PLAN)["steps"]
    assert steps["decide"]["status"] == "done"
    review = steps["decide"]["review"]
    assert review["by"] == "Owner" and review["at"] == MERGE_SHA and str(review["date"]) == "2026-12-13"
    assert "merging pull request 7" in review["note"] and review["untestable"]
    assert "status" not in steps["build"] and "status" not in steps["other"]


def test_a_merge_by_anyone_but_the_owner_accepts_nothing(tmp_path):
    root, sha = repo_with(tmp_path)
    report = accept.run(root, fake_api(sha, merged_by="someone-else"), "o/r", "main", "Owner")
    assert (root / DECISION).read_text() == RECORD and (root / PLAN).read_text() == PLAN_TEXT
    assert report["accepted"] == [] and report["skipped"][0]["merged_by"] == "someone-else"


def test_a_decision_whose_pull_request_did_not_merge_into_the_trunk_stays_proposed(tmp_path):
    root, sha = repo_with(tmp_path)
    report = accept.run(root, fake_api(sha, base="d/decide"), "o/r", "main", "Owner")
    assert (root / DECISION).read_text() == RECORD
    assert "no pull request merged into main" in report["skipped"][0]["reason"]


def test_a_decision_without_accept_on_merge_is_left_alone(tmp_path):
    root, sha = repo_with(tmp_path, RECORD.replace("accept_on_merge: true\n", ""))
    report = accept.run(root, fake_api(sha), "o/r", "main", "Owner")
    assert report == {"accepted": [], "skipped": []}


def test_the_sync_workflow_records_acceptances_on_main_after_the_checks_pass():
    workflow = yaml.safe_load((ROOT / ".github/workflows/github-sync.yml").read_text())
    job = workflow["jobs"]["accept-decisions"]
    assert "github.event_name != 'pull_request'" in job["if"] and "refs/heads/main" in job["if"]
    assert job["permissions"]["contents"] == "write"
    runs = "\n".join(step.get("run", "") for step in job["steps"])
    assert "scripts/accept_merged_decisions.py" in runs and "ubiq maps --write" in runs
    assert "scripts/push_after_checks.py" in runs
    checkout = job["steps"][0]["with"]
    assert checkout["fetch-depth"] == 0  # the commit that added accept_on_merge is in the history


def test_the_acceptance_job_runs_only_commands_that_ubiq_has():
    from ubiq.cli import parser

    commands = set(parser()._subparsers._group_actions[0].choices)  # type: ignore[union-attr]
    workflow = yaml.safe_load((ROOT / ".github/workflows/github-sync.yml").read_text())
    runs = "\n".join(step.get("run", "") for step in workflow["jobs"]["accept-decisions"]["steps"])
    used = {line.split()[1] for line in runs.splitlines() if line.strip().startswith("ubiq ")}
    assert used and used <= commands, f"the job runs {sorted(used - commands)}, which ubiq does not have"


def test_a_decision_inside_a_stack_merged_in_one_action_is_accepted_by_its_own_pull_request(tmp_path):
    """GitHub's one-action stack merge marks every layer merged and ties the decision's commit to the
    bottom pull request (here 6, below the decision); the acceptance names the decision's pull request, 7."""
    root, sha = repo_with(tmp_path)
    below = git(root, "rev-parse", "HEAD~0^{tree}")  # any object that is not a commit holding the opt-in
    answers = {
        f"repos/o/r/commits/{sha}/pulls": [{"number": 6, "merged_at": "2026-12-13T10:00:00Z", "base": {"ref": "main"}}],
        "repos/o/r/stacks?pull_request=6": [{"number": 1, "pull_requests": [
            {"number": 6, "merged_at": "2026-12-13T10:00:00Z", "head": {"sha": below}},
            {"number": 7, "merged_at": "2026-12-13T10:00:01Z", "head": {"sha": sha}},
            {"number": 8, "merged_at": "2026-12-13T10:00:02Z", "head": {"sha": sha}}]}],
        "repos/o/r/pulls/7": {"number": 7, "merged_at": "2026-12-13T10:00:01Z", "merge_commit_sha": MERGE_SHA,
                              "merged_by": {"login": "Owner"}}}
    report = accept.run(root, answers.__getitem__, "o/r", "main", "Owner")
    assert [(a["pr"], a["steps"]) for a in report["accepted"]] == [(7, ["queue/decide"])]
    assert front(root / DECISION)["by"] == "Owner accepted it by merging pull request 7"


def test_a_decision_opted_in_by_a_later_layer_is_accepted_by_the_pull_request_that_proposes_it(tmp_path):
    """The record is proposed in 7 without the opt-in, and layer 8 sets it. The opt-in commit is on 8, but the
    pull request the owner merged to accept the decision is 7, the step that tracks it."""
    git(tmp_path, "init", "-q", "-b", "main")
    for path, text in {DECISION: RECORD.replace("accept_on_merge: true\n", ""), PLAN: PLAN_TEXT}.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text)
    git(tmp_path, "add", "-A")
    git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "propose")
    proposal = git(tmp_path, "rev-parse", "HEAD")
    (tmp_path / DECISION).write_text(RECORD)
    git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-am", "opt in")
    sha = git(tmp_path, "rev-parse", "HEAD")
    layer = lambda number, head: {"number": number, "merged_at": "2026-12-13T10:00:00Z", "head": {"sha": head}}
    answers = {
        f"repos/o/r/commits/{sha}/pulls": [{"number": 8, "merged_at": "2026-12-13T10:00:00Z", "base": {"ref": "main"}}],
        "repos/o/r/stacks?pull_request=8": [{"number": 1, "pull_requests": [layer(7, proposal), layer(8, sha)]}],
        "repos/o/r/pulls/7": {"number": 7, "merged_at": "2026-12-13T10:00:00Z", "merge_commit_sha": MERGE_SHA,
                              "merged_by": {"login": "Owner"}}}
    report = accept.run(tmp_path, answers.__getitem__, "o/r", "main", "Owner")
    assert [(a["pr"], a["steps"]) for a in report["accepted"]] == [(7, ["queue/decide"])]
    assert front(tmp_path / DECISION)["by"] == "Owner accepted it by merging pull request 7"


def test_a_layer_that_kept_its_stack_base_is_accepted_when_its_merge_commit_is_on_the_trunk(tmp_path):
    """A one-action stack merge can leave a layer with its stack branch as its base. The layer's merge commit
    is in the trunk's history, so the decision is accepted; a merge commit outside that history accepts nothing."""
    root, sha = repo_with(tmp_path)
    layer = {"number": 7, "merged_at": "2026-12-13T10:00:00Z", "base": {"ref": "d/plan"}}
    answers = {f"repos/o/r/commits/{sha}/pulls": [{**layer, "merge_commit_sha": MERGE_SHA}],
               "repos/o/r/pulls/7": {**layer, "merge_commit_sha": sha, "merged_by": {"login": "Owner"}}}
    report = accept.run(root, answers.__getitem__, "o/r", "main", "Owner")
    assert "no pull request merged into main" in report["skipped"][0]["reason"]
    answers[f"repos/o/r/commits/{sha}/pulls"] = [{**layer, "merge_commit_sha": sha}]
    report = accept.run(root, answers.__getitem__, "o/r", "main", "Owner")
    assert [(a["pr"], a["steps"]) for a in report["accepted"]] == [(7, ["queue/decide"])]
    assert front(root / DECISION)["status"] == "accepted"
