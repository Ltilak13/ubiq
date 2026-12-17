"""The decision gate holds work stacked above a decision until the owner merges the decision."""

import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import decision_gate
from decision_pull import proposal_pull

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
    """The errors: what fails the check."""
    at = lambda rev: decision_gate.records_at(repo, rev)
    return decision_gate.problems(at(head), at(base), at(trunk), folded)


def notices(repo, head, base, trunk="main", pulls=None):
    """The prototype notices: what the check says and still passes."""
    at = lambda rev: decision_gate.records_at(repo, rev)
    return decision_gate.prototypes(at(base), at(trunk), pulls)


def test_a_pull_request_stacked_above_an_unmerged_decision_is_noticed_and_does_not_fail(tmp_path):
    repo = stack(tmp_path)
    found = notices(repo, "work", "decision")
    assert len(found) == 1 and NEW in found[0] and "stacked above" in found[0]
    assert verdict(repo, "work", "decision") == []


def test_the_decision_pull_request_passes_while_proposed_and_the_layer_passes_once_it_merges(tmp_path):
    repo = stack(tmp_path)
    assert verdict(repo, "decision", "main") == [] and notices(repo, "decision", "main") == []
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "-m", "merge the decision", "decision")
    # The record on main is still `proposed` until the job records the acceptance; the merge is what counts.
    assert notices(repo, "work", "decision") == []
    assert notices(repo, "work", "main") == []


def test_a_decision_on_the_old_route_holds_nothing(tmp_path):
    repo = tmp_path
    git(repo, "init", "-q", "-b", "main")
    commit(repo, {OLD: record("old")}, "old")
    git(repo, "checkout", "-q", "-b", "decision")
    commit(repo, {NEW: record("new", accept_on_merge=False)}, "propose without the field")
    git(repo, "checkout", "-q", "-b", "work")
    commit(repo, {"src/code.py": "x = 1\n"}, "work")
    assert notices(repo, "work", "decision") == []


def test_opting_in_a_decision_already_on_main_holds_the_layers_above_it(tmp_path):
    repo = tmp_path
    git(repo, "init", "-q", "-b", "main")
    commit(repo, {OLD: record("old")}, "old")
    git(repo, "checkout", "-q", "-b", "accept-old")
    commit(repo, {OLD: record("old", accept_on_merge=True)}, "opt in")
    git(repo, "checkout", "-q", "-b", "work")
    commit(repo, {"src/code.py": "x = 1\n"}, "work")
    assert notices(repo, "accept-old", "main") == []
    assert len(notices(repo, "work", "accept-old")) == 1


def test_a_decision_pull_request_still_fails_when_work_was_merged_into_its_branch(tmp_path):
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


def test_a_layer_is_a_prototype_of_the_decision_and_the_notice_names_the_decision_and_its_pull_request(tmp_path):
    repo = stack(tmp_path)
    git(repo, "checkout", "-q", "decision")
    commit(repo, {"docs/plans/p.md": PLAN}, "track the decision and its layer")
    git(repo, "checkout", "-q", "work")
    git(repo, "rebase", "-q", "decision")
    at = lambda rev: decision_gate.records_at(repo, rev)
    assert proposal_pull(at("decision")[NEW], decision_gate.plans_at(repo, "decision")) == 663
    found = decision_gate.prototypes(at("decision"), at("main"), pulls={NEW: 663})
    assert len(found) == 1
    assert found[0].startswith("Prototype of decision new, not accepted (PR #663): ")
    assert "pull request #663" in found[0] and "No layer is accepted on its own" in found[0]
    # Without the plan record that names the pull request, the notice still names the decision.
    assert decision_gate.prototypes(at("decision"), at("main"))[0].startswith("Prototype of decision new, not accepted:")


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


def run_gate(repo, monkeypatch, capsys, tmp_path, head="work", base="decision", **env):
    """Run main() the way the workflow does, on a checkout whose branches are also `origin/` refs."""
    for branch in ("main", "decision", "work"):
        git(repo, "update-ref", f"refs/remotes/origin/{branch}", branch)
    summary = tmp_path.parent / f"{tmp_path.name}-summary.md"
    monkeypatch.chdir(repo)
    for key, value in {"TRUNK": "main", "BASE_REF": base, "HEAD_REF": head, "HEAD_SHA": git(repo, "rev-parse", head),
                       "GH_REPO": "o/r", "GITHUB_STEP_SUMMARY": str(summary), **env}.items():
        monkeypatch.setenv(key, value)
    code = decision_gate.main()
    return code, capsys.readouterr().out, summary.read_text() if summary.exists() else ""


def test_the_prototype_outcome_exits_zero_and_says_so_in_a_notice_the_log_and_the_summary(tmp_path, monkeypatch, capsys):
    repo = stack(tmp_path)
    git(repo, "checkout", "-q", "decision")
    commit(repo, {"docs/plans/p.md": PLAN}, "track the decision and its layer")
    git(repo, "checkout", "-q", "work")
    git(repo, "rebase", "-q", "decision")
    code, out, summary = run_gate(repo, monkeypatch, capsys, tmp_path)
    assert code == 0
    said = "Prototype of decision new, not accepted (PR #663)"
    assert f"::notice title=Prototype of decision new, not accepted::{said}: " in out
    assert f"\n{said}: " in out, "the log carries the plain line too"
    assert said in summary
    assert "::error" not in out


def test_a_real_error_still_fails_the_gate(tmp_path, monkeypatch, capsys):
    repo = stack(tmp_path)
    # A base branch that does not exist: the gate cannot read its records.
    code, out, _ = run_gate(repo, monkeypatch, capsys, tmp_path, BASE_REF="no-such-branch")
    assert code == 1 and "::error title=Decision gate::the gate could not read the records" in out
    # A malformed environment is an error too, not a pass.
    monkeypatch.delenv("TRUNK")
    assert decision_gate.main() == 1


def test_work_merged_into_a_decision_branch_still_exits_nonzero(tmp_path, monkeypatch, capsys):
    repo = stack(tmp_path)
    work_head = git(repo, "rev-parse", "work")
    git(repo, "checkout", "-q", "decision")
    git(repo, "merge", "-q", "--no-ff", "-m", "fold the layer", "work")
    merged = [{"number": 7, "merged_at": "2026-12-13T00:00:00Z", "head": {"sha": work_head}}]
    monkeypatch.setattr(decision_gate, "merged_into", lambda slug, branch: merged)
    code, out, summary = run_gate(repo, monkeypatch, capsys, tmp_path, head="decision", base="main")
    assert code == 1 and "::error title=Decision gate::pull request #7 merged" in out and "#7" in summary


def test_the_workflow_does_not_describe_the_gate_as_failing_or_required():
    text = (ROOT / ".github/workflows/decision-gate.yml").read_text()
    assert "stays a failing check" not in text
    assert "passes" in text and "not a required check" in text


def test_the_notice_names_the_pull_request_of_the_step_that_tracks_the_decision_not_the_layer_that_opted_it_in(
        tmp_path, monkeypatch, capsys):
    """The decision is proposed in 663 without the opt-in. Layer 689 sets `accept_on_merge`: the commit that
    first opted the decision in is on 689, and the notice must still name 663."""
    repo = tmp_path
    tracked = record("new").replace("by: me", "by: proposed for step propose of plan p")
    plan = ("---\nname: p\nstatus: active\nissue: 1\nsteps:\n  propose:\n    requires: []\n    branch: decision\n"
            "    base: main\n    pr: 663\n  amend:\n    requires: [propose]\n    branch: amend\n"
            "    base: decision\n    pr: 689\n  build:\n    requires: [propose]\n    branch: work\n"
            "    base: amend\n    pr: 690\n---\n")
    git(repo, "init", "-q", "-b", "main")
    commit(repo, {OLD: record("old")}, "old")
    git(repo, "checkout", "-q", "-b", "decision")
    commit(repo, {NEW: tracked, "docs/plans/p.md": plan}, "propose without the opt-in")
    git(repo, "checkout", "-q", "-b", "amend")
    commit(repo, {NEW: tracked.replace("status: proposed\n", "status: proposed\naccept_on_merge: true\n")}, "opt in")
    git(repo, "checkout", "-q", "-b", "work")
    commit(repo, {"src/code.py": "x = 1\n"}, "work")
    git(repo, "update-ref", "refs/remotes/origin/amend", "amend")
    code, out, summary = run_gate(repo, monkeypatch, capsys, tmp_path, base="amend")
    assert code == 0
    assert "Prototype of decision new, not accepted (PR #663)" in out and "#689" not in out
    assert "pull request #663" in summary
