"""Plan records: the schema, step `requires` (x-ubiq-ref `within`), and the step sync."""
import json
import textwrap
from pathlib import Path

import pytest
import yaml
from test_sync import READ, Fake, flags, issue
from test_unrouted_steps import untracked_diagnostics

from ubiq import xref
from ubiq.cli import main
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.schemas import RecordError, RecordFile, read_frontmatter
from ubiq.tracking.github import GitHub
from ubiq.tracking.sync import (
    Snapshot,
    cmd_sync,
    desired_from_config,
    drift,
    load_plan,
    plan,
    plan_desired,
)

ROOT = Path(__file__).resolve().parents[1]
PLAN_SCHEMA = (ROOT / ".ubiq/schemas/plan.yaml").read_text()

# -- the schema and the two repository plans ---------------------------------------


TRACKING = (ROOT / ".ubiq/schemas/tracking.yaml").read_text()


def test_plan_schema_references_the_tracking_fields_instead_of_copying_them():
    schema = yaml.safe_load(PLAN_SCHEMA)
    step = schema["properties"]["steps"]["patternProperties"]["^[a-z0-9]+(-[a-z0-9]+)*$"]
    assert schema["properties"]["status"] == {"$ref": "tracking.yaml#/properties/status"}
    assert step["properties"]["pr"] == {"$ref": "tracking.yaml#/properties/pr"}
    assert "$defs" not in schema


def test_step_requires_is_annotated_within_steps():
    found = [a for a in xref.collect(yaml.safe_load(PLAN_SCHEMA)) if a.ref.edge == "requires"]
    assert [a.ref for a in found] == [xref.XRef("plan-step", "requires", True, False, "steps")]
    assert found[0].steps[0] == ("key", "steps") and found[0].steps[-1] == ("key", "requires")


def test_within_must_be_a_name():
    with pytest.raises(TypeError):
        xref.parse({"ns": "plan-step", "edge": "requires", "within": 3})


@pytest.mark.repo
def test_repository_plans_validate(repo_check):
    status, report = repo_check
    assert status == 0
    assert untracked_diagnostics(report["diagnostics"]) == []


@pytest.mark.repo
def test_repository_plans_are_in_the_glossary_namespace_and_sync_records():
    cfg = load_config(ROOT)
    assert any(r.kind == "plan" for r in cfg.sync.records)
    mirrored = {d.ident["plan"] for d in desired_from_config(Index(cfg)) if d.kind == "plan-step"}
    index = Index(cfg)
    statuses = {front.get("name"): front.get("status")
                for front, _ in (read_frontmatter(path, index) for path in sorted((ROOT / "docs/plans").rglob("*.md")) if path.name != "README.md")}
    active = {name for name, status in statuses.items() if name and status != "proposed"}
    assert {"simplification-2", "checked-evidence"} <= active
    assert active <= mirrored and not any(
        d.creates for d in desired_from_config(Index(cfg)) if d.kind == "plan-step" and d.ident["plan"] not in active)


def sync_repo(root, *plans):
    (root / "plans").mkdir()
    for name, text in plans:
        (root / f"plans/{name}.md").write_text(text)
    (root / "ubiq.yaml").write_text('sync:\n  repo: o/r\n  records:\n    - {glob: "plans/*.md", kind: plan}\n')
    return load_config(root)


def plan_text(name, issue, steps):
    return f"---\nname: {name}\nstatus: active\nissue: {issue}\ntrunk: main\nsteps:\n{steps}---\n"


def test_step_requires_resolve_to_issue_numbers_through_other_plans(tmp_path):
    cfg = sync_repo(tmp_path,
                    ("one", plan_text("one", 1, "  a:\n    issue: 11\n    requires: [b]\n  b:\n    issue: 12\n    requires: [two/c]\n"
                                      "  d:\n    issue: 13\n    requires: [two/e]\n")),
                    ("two", plan_text("two", 2, "  c:\n    issue: 21\n    requires: []\n  e:\n    pr: 9\n    requires: []\n")))
    steps = {(d.ident["plan"], d.ident["step"]): d for d in desired_from_config(Index(cfg)) if d.kind == "plan-step"}
    assert steps["one", "a"].requires == (12,) and steps["one", "b"].requires == (21,)
    assert steps["one", "d"].requires == ()  # `two/e` has a pr and no issue


def test_two_plans_with_one_name_are_a_warning(tmp_path, capsys):
    steps = "  a:\n    issue: 11\n    requires: []\n"
    cfg = sync_repo(tmp_path, ("one", plan_text("same", 1, steps)), ("two", plan_text("same", 2, steps)))
    desired_from_config(Index(cfg))
    assert "warning: plan name 'same' is used by" in capsys.readouterr().err


# -- ubiq check over a plan --------------------------------------------------------

PLAN = """---
name: demo
status: active
issue: 10
trunk: main
steps:
  first:
    issue: 11
    requires: []
  second:
    requires: [first]
---

Demo.
"""


def repo(root, text, schema=PLAN_SCHEMA, others=()):
    (root / "schema.yaml").write_text(schema)
    (root / "tracking.yaml").write_text(TRACKING)
    (root / "primitives.yaml").write_bytes((ROOT / ".ubiq/schemas/primitives.yaml").read_bytes())
    (root / "plans").mkdir()
    (root / "plans/demo.md").write_text(text)
    for index, other in enumerate(others):
        (root / f"plans/other-{index}.md").write_text(other)
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "plans/*.md", term_field: name, ns: plan}\ndocs: ["plans/*.md"]\n'
        'schemas:\n  - schema: schema.yaml\n    files: ["plans/*.md"]\n    format: frontmatter\n')


def check(root, capsys):
    status = main(["check", "--root", str(root), "--json"])
    return status, json.loads(capsys.readouterr().out)["diagnostics"]


def test_valid_plan_passes(tmp_path, capsys):
    repo(tmp_path, PLAN)
    status, found = check(tmp_path, capsys)
    assert status == 0 and [d for d in found if d["severity"] == "error"] == []


def test_plan_schema_accepts_step_proof(tmp_path, capsys):
    proof = """    status: done
    review:
      by: Lucas
      note: Verified both criteria.
      at: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
      date: '2026-11-30'
"""
    text = PLAN.replace("    issue: 11\n", "    issue: 11\n" + proof)
    repo(tmp_path, text.replace("    requires: [first]", "    requires: [first]\n    scenario: true"))
    status, _ = check(tmp_path, capsys)
    assert status == 0


def test_unknown_step_in_requires_is_e006_at_the_field(tmp_path, capsys):
    repo(tmp_path, PLAN.replace("[first]", "[first, third]"))
    status, found = check(tmp_path, capsys)
    [error] = [d for d in found if d["code"] == "E006"]
    assert status == 1 and "'third'" in error["message"] and error["line"] == 11


def test_requires_does_not_resolve_to_another_plans_step_or_plan_name(tmp_path, capsys):
    repo(tmp_path, PLAN.replace("[first]", "[demo]"))
    _status, found = check(tmp_path, capsys)
    assert [d["code"] for d in found if d["severity"] == "error"] == ["E006"]


OTHER = "---\nname: shared\nstatus: proposed\nissue: 20\ntrunk: main\nsteps:\n  base-step:\n    requires: []\n---\n"


def test_requires_resolves_a_step_of_another_plan_by_its_qualified_name(tmp_path, capsys):
    repo(tmp_path, PLAN.replace("[first]", "[shared/base-step]"), others=[OTHER])
    status, found = check(tmp_path, capsys)
    assert status == 0, found


@pytest.mark.parametrize("value", ["shared/missing", "missing/base-step", "demo/first"])
def test_a_qualified_name_must_name_a_step_of_another_plan(tmp_path, capsys, value):
    repo(tmp_path, PLAN.replace("[first]", f"[{value}]"), others=[OTHER])
    _status, found = check(tmp_path, capsys)
    assert [d["code"] for d in found if d["severity"] == "error"] == ["E006"]


def test_a_step_pr_may_be_one_number_or_a_list(tmp_path, capsys):
    repo(tmp_path, PLAN.replace("    requires: [first]", "    requires: [first]\n    pr: [3, 4]"))
    status, found = check(tmp_path, capsys)
    assert status == 0, found


@pytest.mark.parametrize("old, new", [("status: active", "status: wip"), ("trunk: main\n", "trunk: ''\n"),
                                      ("    requires: [first]", "    branch: x"),
                                      ("issue: 11", "issue: 0"), ("  first:", "  First:")])
def test_schema_rejects_bad_plans(tmp_path, capsys, old, new):
    repo(tmp_path, PLAN.replace(old, new))
    status, found = check(tmp_path, capsys)
    assert status == 1 and any(d["code"] == "E009" for d in found)


def test_a_plan_may_omit_its_trunk_and_defaults_to_main(tmp_path, capsys):
    repo(tmp_path, PLAN.replace("trunk: main\n", ""))
    status, found = check(tmp_path, capsys)
    assert status == 0, found


# -- the step sync -----------------------------------------------------------------


def record(**overrides):
    base = {"name": "demo", "path": "plans/demo.md", "status": "active", "issue": 10,
            "steps": {"first": {"issue": 11, "requires": []},
                      "second": {"requires": ["first"], "branch": "b", "base": "a"},
                      "shipped": {"requires": [], "pr": 9}}}
    return {**base, **overrides}


def bot_issue(number, step, state="open"):
    return {**issue(number, state), "body": f"x\n<!-- ubiq-plan: demo {step} -->"}


def plan_parent(*children):
    return {**issue(10), "sub_issues": list(children)}


def test_each_step_is_an_item_with_its_links():
    first, second, *_ = plan_desired(record())
    assert (first.kind, first.ident) == ("plan-step", {"plan": "demo", "step": "first"})
    assert first.listed == (11,) and first.parent_issue == 10 and first.requires_markers == ()
    assert second.requires_markers == () and second.marker == "ubiq-plan: demo second"
    assert "`b`" in second.body and "<!-- ubiq-plan: demo second -->" in second.body


def test_step_with_only_a_pr_is_tracked_by_the_pr():
    assert [d.ident["step"] for d in plan_desired(record()) if d.creates] == ["first", "second"]
    steps = record()["steps"] | {"after": {"requires": ["shipped"]}}
    [after] = [d for d in plan_desired(record(steps=steps)) if d.ident["step"] == "after"]
    assert after.requires_markers == ()


def test_pr_only_step_reports_landing_without_reconciling_issues():
    steps = {"only": {"requires": ["other/prepare"], "pr": 40}}
    desired = plan_desired(record(steps=steps, trunk="main"))
    snapshot = [plan_parent(11), issue(11)]
    assert plan(desired, Snapshot(snapshot)) == []
    [action] = plan(desired, Snapshot(snapshot, merged_pulls={40: "main"}))
    assert (action["action"], action["step"], action["pr"]) == ("step-landed", "only", 40)


def test_pr_only_step_with_a_marked_open_issue_is_one_warn_not_an_orphan():
    desired = plan_desired(record(steps={"only": {"requires": [], "pr": [9]}}))
    assert plan(desired, Snapshot([plan_parent(), bot_issue(6, "only")])) == [
        {"action": "warn", "plan": "demo", "step": "only", "issue": 6,
         "reason": "the step names a pr and no issue, so open issue #6 that carries its marker "
                   "would never close; add issue: 6 to the step"}]


MOVED = {"plan": "old-plan", "step": "first", "reason": "split", "description": "The plan was split."}


def marked(number, marker):
    return {**issue(number), "body": f"x\n<!-- {marker} -->"}


def test_a_moved_step_adopts_its_issue_and_rewrites_the_old_marker_without_an_orphan():
    steps = record()["steps"] | {"first": {"issue": 11, "requires": [], "moved_from": MOVED}}
    desired = plan_desired(record(steps=steps))
    actions = plan(desired, Snapshot([plan_parent(11), marked(11, "ubiq-plan: old-plan first")]))
    assert [a for a in actions if a["action"] == "orphan"] == []
    [body] = [a for a in actions if a["action"] == "body"]
    assert (body["issue"], body["body"]) == (11, "x\n<!-- ubiq-plan: demo first -->")
    rewritten = plan(desired, Snapshot([plan_parent(11), marked(11, "ubiq-plan: demo first")]))
    assert [a for a in rewritten if a["action"] in ("orphan", "body")] == []


def test_an_old_step_marker_stays_an_orphan_unless_moved_from_names_it_on_that_issue():
    steps = record()["steps"] | {"first": {"issue": 11, "requires": [], "moved_from": MOVED}}
    snapshot = [plan_parent(11), marked(11, "ubiq-plan: old-plan first"),
                marked(6, "ubiq-plan: old-plan first"), marked(7, "ubiq-plan: old-plan second")]
    orphans = [(a["issue"], a["marker"]) for a in plan(plan_desired(record(steps=steps)), Snapshot(snapshot))
               if a["action"] == "orphan"]
    assert orphans == [(6, "ubiq-plan: old-plan first"), (7, "ubiq-plan: old-plan second")]
    unmoved = [plan_parent(11), marked(11, "ubiq-plan: old-plan first")]
    assert [a["action"] for a in plan(plan_desired(record()), Snapshot(unmoved)) if a["action"] == "orphan"] == ["orphan"]


def test_an_orphan_step_marker_on_an_issue_a_step_lists_points_to_moved_from():
    snapshot = [plan_parent(11), marked(11, "ubiq-plan: old-plan first")]
    [orphan] = [a for a in plan(plan_desired(record()), Snapshot(snapshot)) if a["action"] == "orphan"]
    assert orphan == {"action": "orphan", "issue": 11, "marker": "ubiq-plan: old-plan first",
                      "plan": "demo", "step": "first",
                      "reason": "marker has no current record; step demo/first lists this issue, so if it "
                                "moved from old-plan/first, add moved_from to it"}


def test_an_orphan_marker_no_step_lists_keeps_the_plain_reason():
    snapshot = [plan_parent(11), issue(11), marked(6, "ubiq-plan: old-plan first"),
                marked(11, "ubiq-plan: old-plan")]
    orphans = [a for a in plan(plan_desired(record()), Snapshot(snapshot)) if a["action"] == "orphan"]
    assert orphans == [
        {"action": "orphan", "issue": 6, "marker": "ubiq-plan: old-plan first",
         "reason": "marker has no current record"},
        {"action": "orphan", "issue": 11, "marker": "ubiq-plan: old-plan",
         "reason": "marker has no current record"}]


def blocked_step(number, *links):
    return {**bot_issue(number, "second" if number == 12 else "first"), "id": 1000 + number,
            "blocked_by": [{"number": n, "id": 1000 + n} for n in links]}


def test_step_requires_become_blocked_by_links_through_fact_requires():
    first, second, *_ = plan_desired(record())
    assert first.requires == () and second.requires == (11,)
    issues = [plan_parent(11, 12), {**issue(11), "id": 1011}, {**bot_issue(12, "second"), "id": 1012}]
    [link] = [a for a in plan([first, second], Snapshot(issues)) if a["action"] == "link"]
    assert link == {"action": "link", "plan": "demo", "step": "second", "issue": 12,
                    "blocked_by": 11, "issue_id": 1011}
    synced = [plan_parent(11, 12), {**issue(11), "id": 1011}, blocked_step(12, 11)]
    assert {a["action"] for a in plan([first, second], Snapshot(synced))} == {"noop"}


def test_a_hand_added_blocked_by_link_on_a_step_is_drift():
    first, second, *_ = plan_desired(record())
    synced = [plan_parent(11, 12), {**issue(11), "id": 1011}, blocked_step(12, 11, 99)]
    [unlink] = [a for a in plan([first, second], Snapshot(synced)) if a["action"] == "unlink"]
    assert (unlink["step"], unlink["blocked_by"]) == ("second", 99) and drift([unlink])


def test_a_step_requiring_a_step_of_another_plan_resolves_its_issue():
    steps = {"only": {"issue": 11, "requires": ["other/done"]}}
    [step] = plan_desired(record(steps=steps), step_issues={"other/done": 42, "other/x": 43})
    assert step.requires == (42,)
    [unresolved] = plan_desired(record(steps=steps))
    assert unresolved.requires == ()


def test_a_step_that_omits_requires_leaves_links_alone_and_an_empty_list_means_no_blockers():
    steps = {"first": {"issue": 11}, "second": {"issue": 12, "requires": []}}
    first, second = plan_desired(record(steps=steps))
    assert first.requires is None and second.requires == ()
    held = {**blocked_step(12, 99), "body": "x\n<!-- ubiq-plan: demo second -->"}
    issues = [plan_parent(11, 12), issue(11), held]
    assert [a for a in plan([first], Snapshot(issues)) if "blocked_by" in a] == []
    [unlink] = [a for a in plan([second], Snapshot(issues)) if "blocked_by" in a]
    assert unlink["blocked_by"] == 99


def required_without_issue():
    steps = {"first": {"requires": []}, "second": {"issue": 12, "requires": ["first"]}}
    return plan_desired(record(steps=steps))


def test_a_required_step_without_an_issue_resolves_through_its_marker():
    first, second = required_without_issue()
    assert second.requires_markers == (first.marker,) and second.requires == ()
    linked = {**blocked_step(12, 99)}
    issues = [plan_parent(12), {**issue(8), "id": 1008, "body": "x\n<!-- ubiq-plan: demo first -->",
                                "user": {"login": "github-actions[bot]"}}, linked]
    found = plan([first, second], Snapshot(issues))
    assert [(a["action"], a["blocked_by"]) for a in found if "blocked_by" in a] == [
        ("link", 8), ("unlink", 99)]
    after = [plan_parent(12), issues[1], {**blocked_step(12, 8)}]
    assert [a for a in plan([first, second], Snapshot(after)) if "blocked_by" in a] == []


def test_a_required_step_that_cannot_be_resolved_warns_and_unlinks_nothing():
    first, second = required_without_issue()
    found = plan([first, second], Snapshot([plan_parent(12), blocked_step(12, 99)]))
    assert [a for a in found if a["action"] == "unlink"] == []
    [warn] = [a for a in found if a["action"] == "warn" and a.get("step") == "second"]
    assert "first" in warn["reason"]


@pytest.mark.parametrize("first, code", [
    ({"requires": []}, 0),  # this run creates its issue and the next run links it
    ({"requires": [], "status": "done", "review": {"by": "Lucas", "note": "Checked by hand.", "at": "a" * 40,
                                                   "date": "2026-11-30"}}, 1),  # no run creates one
])
def test_a_required_step_without_an_issue_fails_the_check_only_when_no_run_creates_one(
        tmp_path, monkeypatch, capsys, first, code):
    steps = {"first": first, "second": {"issue": 12, "requires": ["first"]}}
    cfg = sync_repo(tmp_path, ("demo", plan_text("demo", 10, textwrap.indent(yaml.safe_dump(steps), "  "))))
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    (tmp_path / "base.json").write_text("[]")
    fake = Fake({READ: [plan_parent(12), bot_issue(12, "second")],
                 ("GET", "/10/sub_issues?per_page=100&page=1"): [{"number": 12}]})
    assert cmd_sync(flags(cfg.root, check=True, baseline=str(tmp_path / "base.json")), fake, 0) == code
    out = capsys.readouterr()
    assert "required step has no issue yet" in (out.err if code == 0 else out.out)


def test_step_without_an_issue_is_created_once():
    [noop, create] = plan(plan_desired(record()), Snapshot([plan_parent(11), issue(11)]))
    assert create["action"] == "create" and create["step"] == "second"
    assert "<!-- ubiq-plan: demo second -->" in create["body"] and noop["action"] == "noop"
    assert [a["action"] for a in plan(plan_desired(record()), Snapshot([plan_parent(11, 12), {**issue(11), "id": 1011},
                                                        blocked_step(12, 11)]))] == ["noop", "noop"]


def test_an_abandoned_plan_mirrors_nothing():
    assert plan_desired(record(status="abandoned")) == []


def test_reviewed_step_closes_only_its_issue_and_records_proof():
    review = {"by": "Lucas", "note": "The checks cover both acceptance criteria.",
              "at": "a" * 40, "date": "2026-11-30"}
    steps = {"first": {"issue": 11, "status": "done", "review": review, "pr": 40},
             "second": {"issue": 12}}
    desired = plan_desired(record(steps=steps, trunk="main"))
    [close] = drift(plan(desired, Snapshot([plan_parent(11, 12), issue(11), issue(12)], merged_pulls={40: "main"})))
    assert (close["action"], close["issue"]) == ("close", 11)
    assert "Review by Lucas" in close["comment"] and review["note"] in close["comment"]
    closed = {**issue(11, "closed"), "ubiq_comments": []}
    [confirm] = drift(plan(desired, Snapshot([plan_parent(11, 12), closed, issue(12)])))
    assert (confirm["action"], confirm["issue"], confirm["comment"]) == ("comment", 11, close["comment"])
    # A person's comment that carries the proof marker does not confirm the step; the bot's does.
    marker = "<!-- ubiq-step-closed: demo first -->"
    closed["ubiq_comments"].append({"user": {"login": "someone"}, "body": marker})
    assert drift(plan(desired, Snapshot([plan_parent(11, 12), closed, issue(12)]))) == [confirm]
    closed["ubiq_comments"].append({"user": {"login": "github-actions[bot]"}, "body": marker})
    assert drift(plan(desired, Snapshot([plan_parent(11, 12), closed, issue(12)]))) == []


def test_cli_recognizes_a_proof_comment_posted_with_a_personal_token(tmp_path, capsys):
    review = {"by": "Lucas", "note": "The checks cover both criteria.", "at": "a" * 40, "date": "2026-11-30"}
    steps = {"first": {"issue": 11, "requires": [], "status": "done", "review": review},
             "second": {"issue": 12, "requires": []}}
    cfg = sync_repo(tmp_path, ("demo", plan_text("demo", 10, textwrap.indent(yaml.safe_dump(steps), "  "))))
    snapshot = {READ: [plan_parent(11, 12), issue(11, "closed"), issue(12)],
                ("GET", "/10/sub_issues?per_page=100&page=1"): [{"number": 11}, {"number": 12}]}
    assert cmd_sync(flags(cfg.root), Fake(snapshot), 0) == 0
    [proof] = drift(json.loads(capsys.readouterr().out))
    assert proof["action"] == "comment"
    snapshot[("GET", "/11/comments?per_page=100&page=1")] = [
        {"user": {"login": "someone"}, "body": proof["comment"]}]
    assert cmd_sync(flags(cfg.root), Fake(snapshot), 0) == 0
    assert drift(json.loads(capsys.readouterr().out)) == []


def test_done_plan_and_done_step_without_review_leave_issues_open():
    steps = {"first": {"issue": 11, "status": "done"}, "second": {"issue": 12}}
    desired = plan_desired(record(status="done", steps=steps))
    assert drift(plan(desired, Snapshot([plan_parent(11, 12), issue(11), issue(12)]))) == []


@pytest.mark.parametrize("review", ["pending", {"by": "Lucas"}, {"by": "Lucas", "note": "Checked."}])
def test_cli_does_not_close_on_invalid_review(tmp_path, capsys, review):
    steps = {"first": {"issue": 11, "requires": [], "status": "done", "review": review}}
    cfg = sync_repo(tmp_path, ("demo", plan_text("demo", 10, textwrap.indent(yaml.safe_dump(steps), "  "))))
    fake = Fake({READ: [plan_parent(11), issue(11)],
                 ("GET", "/10/sub_issues?per_page=100&page=1"): [{"number": 11}]})
    assert cmd_sync(flags(cfg.root), fake, 0) == 0
    assert drift(json.loads(capsys.readouterr().out)) == []


def test_merge_into_trunk_is_drift_without_step_proof(tmp_path, monkeypatch, capsys):
    cfg = sync_repo(tmp_path, ("demo", plan_text("demo", 10, """  first:
    issue: 11
    requires: []
    pr: [40, 41, 42]
""")))
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    fake = Fake({READ: [plan_parent(11), issue(11)],
                 ("GET", "/10/sub_issues?per_page=100&page=1"): [{"number": 11}],
                 ("GET", "https://api.github.com/repos/o/r/pulls/40"): {"merged": True, "base": {"ref": "main"}},
                 ("GET", "https://api.github.com/repos/o/r/pulls/41"): {"merged": True, "base": {"ref": "staging"}},
                 ("GET", "https://api.github.com/repos/o/r/pulls/42"): {"merged": False, "base": {"ref": "main"}}})
    assert cmd_sync(flags(cfg.root, apply=True), fake, 0) == 1
    report = json.loads(capsys.readouterr().out)
    assert report == {"completed": [], "warnings": [
        {"action": "step-landed", "plan": "demo", "step": "first", "pr": 40,
         "reason": "pull request merged into the plan trunk without step proof"}]}
    assert {call[0] for call in fake.calls} == {"GET"}


def test_sync_uses_verified_tagged_results_for_the_step(tmp_path, monkeypatch, capsys):
    cfg = sync_repo(tmp_path, ("demo", plan_text("demo", 10, """  first-step:
    issue: 11
    requires: []
    scenario: true
  second:
    issue: 12
    requires: []
""")))
    (tmp_path / "plans/demo.feature").write_text(
        "Feature: Demo\n  @first-step\n  Scenario: Check first step\n    Given evidence\n"
        "  @first-step\n  Scenario: Check another criterion\n    Given more evidence\n")
    results = tmp_path / "results.json"
    snapshot = {READ: [plan_parent(11, 12), issue(11), issue(12)],
                ("GET", "/10/sub_issues?per_page=100&page=1"): [{"number": 11}, {"number": 12}]}
    monkeypatch.setenv("GITHUB_SHA", "verified-sha")
    rows = [{"feature": "plans/demo.feature", "line": line, "outcome": "passed"} for line in (3, 6)]
    for evidence in (rows[:1], [rows[0], {**rows[1], "outcome": "failed"}]):
        results.write_text(json.dumps({"version": 1, "results": evidence}))
        assert cmd_sync(flags(cfg.root, results=str(results)), Fake(snapshot), 0) == 0
        assert drift(json.loads(capsys.readouterr().out)) == []
    results.write_text(json.dumps({"version": 1, "results": rows}))
    assert cmd_sync(flags(cfg.root, results=str(results)), Fake(snapshot), 0) == 0
    [close] = drift(json.loads(capsys.readouterr().out))
    assert (close["action"], close["issue"]) == ("close", 11)
    assert all(s in close["comment"] for s in ("verified-sha", "@first-step", "plans/demo.feature"))


def test_apply_creates_the_step_issue():
    fake = Fake({("POST", ""): {"number": 12, "id": 1012}})
    [create] = [a for a in plan(plan_desired(record()), Snapshot([plan_parent(11), issue(11)])) if a["action"] == "create"]
    GitHub("o/r", "t", fake, 0).apply([create], [])
    assert fake.calls[0][3]["title"] == "demo: second"
    assert fake.calls[1][1] == "/10/sub_issues"
    assert fake.calls[1][3]["sub_issue_id"] == 1012


def test_load_plan_reads_frontmatter_and_rejects_unreadable(tmp_path):
    (tmp_path / "demo.md").write_text(PLAN)
    loaded = load_plan(RecordFile.read("plan", tmp_path / "demo.md", Index(load_config(tmp_path))))
    assert loaded["path"] == "demo.md" and loaded["issue"] == 10 and set(loaded["steps"]) == {"first", "second"}
    (tmp_path / "bad.md").write_text("---\nname: bad\n---\n")
    with pytest.raises(RecordError, match="bad.md: not a readable plan .missing field 'status'."):
        load_plan(RecordFile.read("plan", tmp_path / "bad.md", Index(load_config(tmp_path))))


# -- a plan without an issue -------------------------------------------------------


def test_a_plan_may_omit_its_issue(tmp_path, capsys):
    repo(tmp_path, PLAN.replace("issue: 10\n", ""))
    status, found = check(tmp_path, capsys)
    assert status == 0 and [d for d in found if d["severity"] == "error"] == [], found


def test_the_sync_reads_a_plan_without_an_issue(tmp_path, capsys):
    cfg = sync_repo(tmp_path, ("demo", plan_text("demo", 10, "  first:\n    requires: []\n")
                               .replace("issue: 10\n", "")))
    loaded = load_plan(RecordFile.read("plan", tmp_path / "plans/demo.md", Index(cfg)))
    assert loaded["issue"] == 0
    assert cmd_sync(flags(cfg.root), Fake({READ: []}), 0) == 0
    [create] = [a for a in json.loads(capsys.readouterr().out) if a["action"] == "create" and "step" in a]
    assert create["step"] == "first" and "parent_issue" not in create
    assert "- Plan: `plans/demo.md`\n" in create["body"]


def test_plan_without_status_is_a_schema_diagnostic_not_a_crash(tmp_path, capsys):
    repo(tmp_path, PLAN.replace("status: active\n", ""))
    status, found = check(tmp_path, capsys)
    [error] = [d for d in found if d["severity"] == "error"]
    assert status == 1 and error["code"] == "E009" and "'status'" in error["message"]


def test_sync_names_the_file_and_missing_field_of_a_plan_without_status(tmp_path, capsys):
    cfg = sync_repo(tmp_path, ("demo", plan_text("demo", 10, "  first:\n    issue: 11\n    requires: []\n")
                               .replace("status: active\n", "")))
    assert cmd_sync(flags(cfg.root), Fake({}), 0) == 2
    [line] = capsys.readouterr().err.splitlines()
    assert line.endswith("plans/demo.md: not a readable plan (missing field 'status')")


def front(path):
    return yaml.safe_load(Path(path).read_text().split("---")[1])


# schema-authoring is fully proved but stays proposed: its `issue` is the open AC2 criterion issue of the
# domain model goal, which a done plan would close. The owner decides whether it gets its own issue.
PROVED_BUT_PROPOSED = {"schema-authoring"}


def test_a_proposed_plan_has_no_step_with_proof():
    # `proposed` means no work started (docs/github-sync.md); a step with a pr, checks or scenario says it did.
    for path in sorted(Path("docs/plans").rglob("*.md")):
        record = front(path) if path.name != "README.md" else {}
        if record.get("status") != "proposed" or record["name"] in PROVED_BUT_PROPOSED:
            continue
        started = [s for s, v in record["steps"].items() if v.get("pr") or v.get("checks") or v.get("scenario")]
        assert not started, f"{path} is proposed but {started} carry proof"


def test_a_goal_that_an_active_plan_advances_is_not_proposed():
    goals = {front(p)["name"]: front(p)["status"] for p in Path("docs/goals").glob("*-goal.md")}
    for path in sorted(Path("docs/plans").rglob("*.md")):
        record = front(path) if path.name != "README.md" else {}
        if record.get("status") != "active":
            continue
        for step, spec in record["steps"].items():
            for adv in spec.get("advances") or []:
                if adv["goal"] == "work-tracking-goal":
                    assert goals[adv["goal"]] != "proposed", f"{path} step {step} advances a proposed goal"


# -- a partial step names what remains (decision 0044) -----------------------------------

PARTIAL = "    requires: [first]\n    pr: [3]\n    remaining: Rules 3 and 4.\n"


def test_a_partial_step_with_a_pr_and_what_remains_validates(tmp_path, capsys):
    repo(tmp_path, PLAN.replace("    requires: [first]\n", PARTIAL))
    status, found = check(tmp_path, capsys)
    assert status == 0, found


@pytest.mark.parametrize("step", [
    PARTIAL.replace("    pr: [3]\n", ""),
    PARTIAL.replace("Rules 3 and 4.", "''"),
    PARTIAL + "    checks: [tests/test_plan_records.py::test_valid_plan_passes]\n",
    PARTIAL + "    scenario: true\n",
    PARTIAL + "    status: done\n",
    PARTIAL + "    review: {by: L, note: n, at: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa, date: '2026-12-19'}\n",
], ids=["no-pr", "blank", "checks", "scenario", "status", "review"])
def test_a_partial_step_needs_a_pr_and_no_route_to_proof(tmp_path, capsys, step):
    repo(tmp_path, PLAN.replace("    requires: [first]\n", step))
    status, found = check(tmp_path, capsys)
    assert status == 1 and any(d["code"] == "E009" for d in found), found
