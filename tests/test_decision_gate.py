"""The decision gate holds work stacked above a decision until the owner merges the decision."""

import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import decision_gate

OLD = "docs/decisions/0001-old.md"
NEW = "docs/decisions/0002-new.md"


def record(name, status="proposed", accept_on_merge=None):
    field = "" if accept_on_merge is None else f"accept_on_merge: {str(accept_on_merge).lower()}\n"
    return f"---\nname: {name}\nquestion: 1\nstatus: {status}\n{field}decided: 2026-12-13\nby: me\n---\n\nWhy.\n"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(repo, files, message):
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
    git(repo, "add", "-A")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def stack(tmp_path):
    """main has a proposed decision on the old route; `decision` proposes a merge-accept one; `work` is on it."""
    repo = tmp_path
    git(repo, "init", "-q", "-b", "main")
    commit(repo, {OLD: record("old")}, "old")
    git(repo, "checkout", "-q", "-b", "decision")
    commit(repo, {NEW: record("new", accept_on_merge=True)}, "propose")
    git(repo, "checkout", "-q", "-b", "work")
    commit(repo, {"src/code.py": "x = 1\n"}, "work")
    return repo


def verdict(repo, head, base, trunk="main", folded=()):
    at = lambda rev: decision_gate.records_at(repo, rev)
    return decision_gate.problems(at(head), at(base), at(trunk), folded)


def test_a_pull_request_stacked_above_an_unmerged_decision_fails(tmp_path):
    repo = stack(tmp_path)
    found = verdict(repo, "work", "decision")
    assert len(found) == 1 and NEW in found[0] and "stacked above" in found[0]


def test_the_decision_pull_request_passes_while_proposed_and_the_layer_passes_once_it_merges(tmp_path):
    repo = stack(tmp_path)
    assert verdict(repo, "decision", "main") == []
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge the decision", "decision")
    # The record on main is still `proposed` until the job records the acceptance; the merge is what counts.
    assert verdict(repo, "work", "decision") == []
    assert verdict(repo, "work", "main") == []


def test_a_decision_on_the_old_route_holds_nothing(tmp_path):
    repo = tmp_path
    git(repo, "init", "-q", "-b", "main")
    commit(repo, {OLD: record("old")}, "old")
    git(repo, "checkout", "-q", "-b", "decision")
    commit(repo, {NEW: record("new", accept_on_merge=False)}, "propose without the field")
    git(repo, "checkout", "-q", "-b", "work")
    commit(repo, {"src/code.py": "x = 1\n"}, "work")
    assert verdict(repo, "work", "decision") == []


def test_opting_in_a_decision_already_on_main_holds_the_layers_above_it(tmp_path):
    repo = tmp_path
    git(repo, "init", "-q", "-b", "main")
    commit(repo, {OLD: record("old")}, "old")
    git(repo, "checkout", "-q", "-b", "accept-old")
    commit(repo, {OLD: record("old", accept_on_merge=True)}, "opt in")
    git(repo, "checkout", "-q", "-b", "work")
    commit(repo, {"src/code.py": "x = 1\n"}, "work")
    assert verdict(repo, "accept-old", "main") == []
    assert len(verdict(repo, "work", "accept-old")) == 1


def test_a_decision_pull_request_fails_when_work_was_merged_into_its_branch(tmp_path):
    repo = stack(tmp_path)
    work_head = git(repo, "rev-parse", "work")
    git(repo, "checkout", "-q", "decision")
    git(repo, "merge", "-q", "--no-ff", "-m", "fold the layer", "work")
    merged = [{"number": 7, "merged_at": "2026-12-13T00:00:00Z", "head": {"sha": work_head}},
              {"number": 8, "merged_at": None, "head": {"sha": work_head}}]
    folded = decision_gate.folded_pulls(merged, lambda sha: decision_gate.is_ancestor(repo, sha, "decision"))
    assert folded == [7]
    found = verdict(repo, "decision", "main", folded=folded)
    assert len(found) == 1 and "#7" in found[0] and NEW in found[0]
    # Dropping the merge from the branch clears it: the merged head is no longer in its history.
    git(repo, "reset", "-q", "--hard", "HEAD^1")
    assert decision_gate.folded_pulls(merged, lambda sha: decision_gate.is_ancestor(repo, sha, "decision")) == []


def test_the_gate_runs_on_every_pull_request_and_reruns_when_its_base_changes():
    workflow = yaml.safe_load((ROOT / ".github/workflows/decision-gate.yml").read_text())
    triggers = workflow.get("on", workflow.get(True))
    assert {"opened", "edited", "synchronize", "reopened"} <= set(triggers["pull_request"]["types"])
    job = workflow["jobs"]["decision-gate"]
    assert "needs" not in job, "every layer checks itself; the stack-top gate would skip the layers it holds"
    steps = [step.get("run", "") for step in job["steps"]]
    assert any("scripts/decision_gate.py" in run for run in steps)
    checkout = job["steps"][0]
    assert checkout["with"]["fetch-depth"] == 0


PLAN = """---
name: p
status: active
issue: 1
steps:
  new:
    requires: []
    branch: decision
    base: main
    pr: 663
  build:
    requires: [new]
    branch: work
    base: decision
    pr: 664
---
"""


def test_a_layer_is_a_prototype_of_the_decision_and_names_the_decision_and_its_pull_request(tmp_path):
    repo = stack(tmp_path)
    git(repo, "checkout", "-q", "decision")
    commit(repo, {"docs/plans/p.md": PLAN}, "track the decision and its layer")
    git(repo, "checkout", "-q", "work")
    git(repo, "rebase", "-q", "decision")
    assert decision_gate.decision_pull(repo, "decision", NEW, ref=lambda branch: branch) == 663
    at = lambda rev: decision_gate.records_at(repo, rev)
    found = decision_gate.problems(at("work"), at("decision"), at("main"), pulls={NEW: 663})
    assert len(found) == 1
    assert found[0].startswith("Prototype of decision new, not accepted: ")
    assert "pull request #663" in found[0] and "No layer is accepted on its own" in found[0]
    # Without the plan record that names the pull request, the failure still names the decision.
    assert decision_gate.problems(at("work"), at("decision"), at("main"))[0].startswith("Prototype of decision new")


def test_the_gate_runs_again_when_a_layers_base_changes_and_never_reports_a_skip():
    """A retarget sends `edited` with `changes.base`, and the gate must run on the new base. A skipped
    run reads as passing, so no event the workflow listens to may skip the job on a pull request."""
    workflow = yaml.safe_load((ROOT / ".github/workflows/decision-gate.yml").read_text())
    triggers = workflow.get("on", workflow.get(True))
    assert "edited" in triggers["pull_request"]["types"]
    job = workflow["jobs"]["decision-gate"]
    assert job.get("if") == "github.event_name == 'pull_request'"
    assert "continue-on-error" not in job
    checkout = job["steps"][0]
    # After a retarget the merge ref may not exist yet; the gate reads the head commit and the branches.
    assert checkout["with"]["ref"] == "${{ github.event.pull_request.head.sha }}"
