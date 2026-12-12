"""A plan step's issue has a route to closing: no step leaves its issue open without a warning.

The issue is the step's own `issue`, or one the sync opens for it (an active plan opens one for
a step with no `issue` and no `pr`, and tracks it by its marker), as W012 counts for a criterion.
"""

import re

import pytest
from test_record_scenarios import codes, repo

from ubiq.sync import drift, plan, plan_desired

PLAN = "---\nname: p\nstatus: {status}\nissue: 1\ntrunk: main\nsteps:\n  a: {{requires: []{step}}}\n---\n"


def w017(tmp_path, capsys, step, status="active"):
    repo(tmp_path, plan_text=PLAN.format(status=status, step=step), plan_file="Feature: P\n  @a\n  Scenario: ok\n    Given x\n")
    return codes(tmp_path, capsys, "W017")


@pytest.mark.parametrize("status", ["active", "proposed"])
def test_a_step_with_an_issue_and_no_proof_warns_naming_the_plan_step_and_issue(tmp_path, capsys, status):
    [(name, message)] = w017(tmp_path, capsys, ", issue: 6", status)
    assert name == "p.md" and "plan p step a" in message and "#6" in message and "checks:" in message


@pytest.mark.parametrize("step", [
    ", issue: 6, checks: [tests/test_unrouted_steps.py::test_a_step_with_no_issue_does_not_warn]",
    ", issue: 6, scenario: true",
    ", issue: 6, status: done, review: {by: L, note: n, at: 0123456789abcdef0123456789abcdef01234567, date: 2026-12-07, untestable: a judgment}",
])
def test_a_step_with_a_route_to_proof_does_not_warn(tmp_path, capsys, step):
    assert w017(tmp_path, capsys, step) == []


@pytest.mark.parametrize("step", ["", ", branch: b"])
def test_a_step_the_sync_opens_an_issue_for_and_no_proof_warns(tmp_path, capsys, step):
    [(name, message)] = w017(tmp_path, capsys, step)
    assert name == "p.md" and "plan p step a" in message and "<!-- ubiq-plan: p a -->" in message
    assert "checks:" in message


@pytest.mark.parametrize("step, status", [(", pr: 9", "active"), ("", "proposed"), (", branch: b", "proposed")])
def test_a_step_with_no_issue_that_the_sync_does_not_open_does_not_warn(tmp_path, capsys, step, status):
    assert w017(tmp_path, capsys, step, status) == []


@pytest.mark.parametrize("status", ["abandoned", "done"])
@pytest.mark.parametrize("step", [", issue: 6", ""])
def test_an_abandoned_or_done_plan_does_not_warn(tmp_path, capsys, status, step):
    assert w017(tmp_path, capsys, step, status) == []


def _record(**step):
    return {"name": "p", "path": "plans/p.md", "status": "active", "issue": 1, "trunk": "main",
            "steps": {"a": {"requires": [], "pr": [9], **step}}}


def _warns(record, issue):
    return [a for a in plan(plan_desired(record), [issue, {"number": 1, "state": "open"}]) if a["action"] == "warn"]


def _marked(state):
    return {"number": 6, "state": state, "body": "x\n<!-- ubiq-plan: p a -->", "user": {"login": "github-actions[bot]"},
            "labels": []}


def test_a_pull_request_step_with_an_open_marked_issue_is_drift_naming_the_issue():
    [warn] = _warns(_record(), _marked("open"))
    assert (warn["plan"], warn["step"], warn["issue"]) == ("p", "a", 6) and "issue: 6" in warn["reason"]
    assert warn in drift([warn])


def test_a_pull_request_step_with_a_closed_or_listed_issue_is_quiet():
    assert _warns(_record(), _marked("closed")) == []
    assert _warns(_record(issue=6), _marked("open")) == []


# The plan steps of this repository that W017 reports today. The unrouted-steps step in
# docs/plans/frontmatter-tracking.md tracks them: give a step proof and remove it here, and add a
# new unrouted step here only on purpose.
UNROUTED_STEPS = {
    ("feature-interactions", "derive-interactions"),
    ("feature-interactions", "report-change-impact"),
    ("feature-interactions", "detect-pr-collisions"),
    ("feature-interactions", "map-breaking-changes"),
    ("feature-interactions", "declare-feature-conflicts"),
    ("frontmatter-tracking", "workflow-records-rest"),
    ("no-code-dogfood", "restate-criteria"),
    ("no-code-dogfood", "readme-generation"),
    ("no-code-dogfood", "scoped-record-maps"),
    ("no-code-dogfood", "candidate-scope-review"),
    ("no-code-dogfood", "starter"),
    ("no-code-dogfood", "inventory-change-from-markdown"),
    ("no-code-dogfood", "reusable-issue-sync"),
    ("no-code-spec-views", "generate-record-diagrams"),
    ("no-code-spec-views", "diagnostic-table"),
    ("simplification", "file-helpers"),
    ("simplification", "glossary-module"),
    ("simplification", "dependency-load"),
    ("simplification-2", "record-index"),
    ("simplification", "module-map"),
    ("simplification", "bot-markers"),
    ("simplification-2", "unreferenced-symbols"),
    ("simplification", "schema-table"),
    ("simplification-2", "schema-check-once"),
    ("simplification-2", "index-frontmatter"),
    ("simplification-2", "index-vocabulary"),
    ("simplification-2", "index-documents"),
    ("simplification-2", "index-walk"),
    ("simplification-2", "index-schemas"),
    ("simplification-2", "index-query"),
    ("simplification-2", "malformed-record-crash"),
    ("simplification-2", "sync-root-flag"),
    ("simplification-2", "results-and-apply-errors"),
    ("simplification-2", "github-paging"),
    ("simplification-2", "symbols-once"),
    ("simplification-2", "check-hot-paths"),
    ("simplification-2", "self-check-fixture"),
    ("simplification-2", "hoist-lazy-imports"),
    ("simplification-2", "leaf-types-module"),
    ("simplification-2", "index-only-reads"),
    ("simplification-2", "load-config-sections"),
    ("simplification-2", "one-fence-reader"),
    ("simplification-2", "frontmatter-key-lines"),
    ("simplification-2", "module-jobs"),
    ("simplification-2", "proof-judgment"),
    ("simplification-2", "sync-plan-shape"),
    ("simplification-2", "split-sync-module"),
    ("simplification-2", "cli-shared-setup"),
    ("simplification-2", "cli-error-contract"),
    ("simplification-2", "dead-code-sweep"),
    ("simplification-2", "test-git-isolation"),
    ("simplification-2", "shared-test-helpers"),
    ("simplification-2", "repo-tests-marker"),
    ("simplification-2", "workflow-code-to-scripts"),
    ("simplification-2", "scripts-into-cli"),
    ("simplification-2", "cancel-superseded-runs"),
    ("simplification-2", "sync-check-quota"),
    ("simplification-2", "sync-apply-queue"),
    ("simplification-2", "required-checks-review"),
    ("simplification-2", "toolchain-deadlines"),
    ("simplification-2", "local-checks-match-ci"),
    ("simplification-2", "lint-type-scope"),
    ("simplification-2", "commit-author-check"),
    ("simplification-2", "spec-stale-statements"),
    ("simplification-2", "guide-stale-sections"),
    ("simplification-2", "goals-readme-trim"),
    ("simplification-2", "fact-homes-refresh"),
    ("simplification-2", "one-home-for-repeated-facts"),
    ("simplification-2", "split-spec-and-sync-docs"),
    ("simplification-2", "stability-page"),
    ("simplification-2", "reachable-indexes"),
    ("simplification-2", "record-index-proof"),
    ("simplification-2", "status-follows-proof"),
    ("simplification-2", "decisions-log-state"),
    ("simplification-2", "criteria-without-route"),
    ("simplification-2", "gap-fields"),
    ("simplification-2", "governance-example"),
    ("simplification-2", "warning-noise"),
    ("simplification-2", "record-hygiene"),
    ("simplification-2", "adoption-board"),
    ("simplification-2", "pinned-docs-match-release"),
    ("simplification-2", "first-run-finding"),
    ("simplification-2", "malformed-input-guard"),
    ("simplification-2", "cli-parser-guard"),
    ("simplification-2", "structure-lint-ratchet"),
    ("simplification-2", "generated-reference-blocks"),
    ("simplification-2", "status-proof-warnings"),
    ("simplification-2", "ci-health-flag"),
    ("simplification-2", "release-recipe-tag"),
    ("simplification-2", "release-dry-run"),
    ("view-sync", "view-baseline"),
    ("view-sync", "diagram-edits"),
    ("view-sync", "field-link-edits"),
    ("view-sync", "readme-line-edits"),
    ("view-sync", "github-adoption"),
}
STEP = re.compile(r"^plan (\S+) step (\S+) ")

# The schema fields of this repository that W018 reports today: each has one value in every record
# that sets it. The constant-field-warning step of the no-code-dogfood plan added W018, and the
# field-readers step asks what reads each field. W018 may report only fields listed here, so a new
# constant field fails the repository tests until it is added, while a field that gains a second
# value or loses its field drops out without an edit here.
CONSTANT_FIELDS = {
    (".ubiq/schemas/feature.yaml", "priority"),
    (".ubiq/schemas/plan.yaml", "trunk"),
    (".ubiq/schemas/symbol.yaml", "symbols.*.form"),
    (".ubiq/schemas/decision.yaml", "closes"),
    (".ubiq/schemas/skill.yaml", "disable-model-invocation"),
    (".ubiq/schemas/overlay.yaml", "routes"),
    (".ubiq/schemas/cursor-rule.yaml", "alwaysApply"),
}
CONSTANT = re.compile(r"^field (\S+) is .* in all \d+ records of (\S+) that set it")


def untracked_diagnostics(diagnostics: list[dict]) -> list[dict]:
    """The diagnostics of `ubiq check --json` on this repository that no record tracks yet.

    W012 lists goal criteria that still lack a route to proof; the step no-code-dogfood/restate-criteria
    (issue 186) gives them one. W017 may report only steps in UNROUTED_STEPS, so a new unrouted step
    fails the repository tests until it is added, while a step that gains its proof drops out without
    an edit here. W018 may report only fields in CONSTANT_FIELDS, in the same way.
    """
    steps = [STEP.match(d["message"]) for d in diagnostics if d["code"] == "W017"]
    assert all(steps)
    assert {m.groups() for m in steps if m} <= UNROUTED_STEPS
    fields = [CONSTANT.match(d["message"]) for d in diagnostics if d["code"] == "W018"]
    assert all(fields)
    assert {(m[2], m[1]) for m in fields if m} <= CONSTANT_FIELDS
    return [d for d in diagnostics if d["code"] not in ("W012", "W017", "W018")]


def test_a_dependency_s_unrouted_steps_warn_in_its_own_check_only(tmp_path, capsys):
    """A named dependency's tracking records belong to its own sync, so a repository that
    composes it gets none of its W012 or W017 warnings."""
    shared = tmp_path / "shared"
    shared.mkdir()
    repo(shared, plan_text=PLAN.format(status="active", step=", issue: 6"))
    assert [name for name, _ in codes(shared, capsys, "W017")] == ["p.md"]
    app = tmp_path / "app"
    app.mkdir()
    (app / "ubiq.yaml").write_text(
        "edges:\n  external:\n    - {name: shared, path: ../shared, required: true}\n")
    assert codes(app, capsys, "W017") == []
