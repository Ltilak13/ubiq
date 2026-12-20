"""The scripts that read plan steps see a plan in `docs/plans/done/` as well as one in `docs/plans/`."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import accept_merged_decisions
import decision_gate
import prototype_section

PLAN = "---\nname: {name}\nstatus: {status}\nissue: 1\nsteps:\n  s:\n    requires: []\n    pr: {pr}\n---\n\n# P\n"


def write_plans(root: Path) -> None:
    for where, name, status, pr in (("docs/plans", "live", "active", 5), ("docs/plans/done", "old", "done", 6)):
        (root / where).mkdir(parents=True, exist_ok=True)
        (root / where / f"{name}.md").write_text(PLAN.format(name=name, status=status, pr=pr))


def test_the_acceptance_script_reads_the_plans_in_both_folders(tmp_path):
    write_plans(tmp_path)
    assert set(accept_merged_decisions.plans(tmp_path)) >= {"live", "old"}


def test_the_prototype_section_script_finds_a_step_of_a_done_plan_by_its_pull_request(tmp_path):
    write_plans(tmp_path)
    assert prototype_section.steps_by_pull(tmp_path)[6] == ["old/s"]


def test_the_decision_gate_reads_the_plans_of_a_revision_in_both_folders(tmp_path):
    write_plans(tmp_path)
    run = lambda *a: subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                                    check=True, capture_output=True)
    run("init", "-q", "-b", "main")
    run("add", "-A")
    run("commit", "-q", "-m", "plans")
    assert set(decision_gate.plans_at(tmp_path, "main")) == {"live", "old"}
