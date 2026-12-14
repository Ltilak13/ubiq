"""A plan step's `moved_from`: checked from both ends, and navigable from the plan it left."""
import json
from pathlib import Path

import pytest

from ubiq.cli import main

SCHEMA_BINDING = '    - {files: ["plans/*.md"], schema: plan.yaml, format: frontmatter}\n'


def plan_file(name, steps, status="active"):
    return f"---\nname: {name}\nstatus: {status}\nissue: 1\ntrunk: main\nsteps:\n{steps}---\n\nPlan.\n"


def moved(plan="old-plan", step="index", reason="split", indent="    "):
    return (f"{indent}moved_from:\n{indent}  plan: {plan}\n{indent}  step: {step}\n"
            f"{indent}  reason: {reason}\n{indent}  description: The plan was split.\n")


def write_repo(root, new_steps, old_steps="  other:\n    requires: []\n", old_status="active"):
    repo_schemas = Path(__file__).resolve().parents[1] / ".ubiq/schemas"
    for name in ("plan.yaml", "tracking.yaml", "primitives.yaml"):
        (root / name).write_text((repo_schemas / name).read_text())
    (root / "plans").mkdir()
    (root / "plans/old-plan.md").write_text(plan_file("old-plan", old_steps, old_status))
    (root / "plans/new-plan.md").write_text(plan_file("new-plan", new_steps))
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "plans/*.md", term_field: name, ns: plan}\ndocs: ["plans/*.md"]\n'
        "schemas:\n" + SCHEMA_BINDING +
        'sync:\n  repo: o/r\n  records:\n    - {glob: "plans/*.md", kind: plan}\n')
    return root


def check(root, capsys):
    status = main(["check", "--root", str(root), "--json"])
    diagnostics = json.loads(capsys.readouterr().out)["diagnostics"]
    return status, [(d["code"], d["message"]) for d in diagnostics if d["code"].startswith("E")]


def test_a_step_moved_from_another_plan_passes_and_graph_edge_lists_it_from_the_old_plan(tmp_path, capsys):
    root = write_repo(tmp_path, "  index:\n    issue: 5\n    requires: []\n" + moved())
    assert check(root, capsys) == (0, [])
    assert main(["graph", "plan:old-plan", "--edge", "moved_from", "--root", str(root), "--json"]) == 0
    related = json.loads(capsys.readouterr().out)
    assert [r["record"] for r in related["related"]] == ["plan:new plan"]


def test_moved_from_an_unknown_plan_is_e006(tmp_path, capsys):
    root = write_repo(tmp_path, "  index:\n    issue: 5\n    requires: []\n" + moved(plan="no-plan"))
    status, errors = check(root, capsys)
    assert status == 1 and [code for code, _ in errors] == ["E006"]


def test_moved_from_needs_the_steps_own_issue_a_reason_code_and_a_description(tmp_path, capsys):
    steps = ("  index:\n    requires: []\n" + moved(reason="tidied") +
             "  other-index:\n    issue: 6\n    requires: []\n    moved_from: {plan: old-plan, step: x, "
             "reason: split, description: ' '}\n")
    status, errors = check(write_repo(tmp_path, steps), capsys)
    assert status == 1 and {code for code, _ in errors} == {"E009"}
    text = " ".join(message for _, message in errors)
    assert "issue" in text and "tidied" in text and "description" in text


def test_a_step_the_old_plan_still_has_did_not_move(tmp_path, capsys):
    root = write_repo(tmp_path, "  index:\n    issue: 5\n    requires: []\n" + moved(),
                      old_steps="  index:\n    requires: []\n")
    status, errors = check(root, capsys)
    assert status == 1 and errors == [
        ("E009", "step new-plan/index moved from old-plan/index, which plan old-plan still has; remove it there")]


@pytest.mark.parametrize(("plan", "reason", "expected"), [
    ("old-plan", "renamed", "a rename stays in its own plan"),
    ("new-plan", "split", "is split from its own plan"),
])
def test_renamed_stays_in_its_plan_and_the_other_reasons_leave_it(tmp_path, capsys, plan, reason, expected):
    root = write_repo(tmp_path, "  index:\n    issue: 5\n    requires: []\n" + moved(plan=plan, step="old-index",
                                                                                   reason=reason))
    status, errors = check(root, capsys)
    assert status == 1 and [code for code, _ in errors] == ["E009"] and expected in errors[0][1]


def test_a_rename_within_the_plan_passes(tmp_path, capsys):
    root = write_repo(tmp_path, "  index:\n    issue: 5\n    requires: []\n" +
                      moved(plan="new-plan", step="old-index", reason="renamed"))
    assert check(root, capsys) == (0, [])


def test_a_plan_merged_into_another_is_done_or_abandoned(tmp_path, capsys):
    root = write_repo(tmp_path, "  index:\n    issue: 5\n    requires: []\n" + moved(reason="merged"),
                      old_status="active")
    status, errors = check(root, capsys)
    assert status == 1 and errors == [
        ("E009", ("step new-plan/index is merged from plan old-plan, whose status is 'active'; a plan merged "
                 "into another is done or abandoned"))]


def test_two_steps_cannot_move_from_the_same_old_step(tmp_path, capsys):
    steps = ("  index:\n    issue: 5\n    requires: []\n" + moved() +
             "  index-again:\n    issue: 6\n    requires: []\n" + moved())
    status, errors = check(write_repo(tmp_path, steps), capsys)
    assert status == 1 and errors == [
        ("E009", ("steps new-plan/index and new-plan/index-again both moved from old-plan/index; "
                 "one step takes its issue"))]
