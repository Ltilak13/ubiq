"""A plan step's issue has a route to closing: no step leaves its issue open without a warning.

The issue is the step's own `issue`, or one the sync opens for it (an active plan opens one for
a step with no `issue` and no `pr`, and tracks it by its marker), as W012 counts for a criterion.
"""

import re

import pytest
from test_record_scenarios import codes, repo

from ubiq.tracking.sync import Snapshot, drift, plan, plan_desired

PLAN = "---\nname: p\nstatus: {status}\nissue: 1\ntrunk: main\nsteps:\n  a: {{requires: []{step}}}\n---\n"


def w017(tmp_path, capsys, step, status="active"):
    repo(tmp_path, plan_text=PLAN.format(status=status, step=step), plan_file="Feature: P\n  @a\n  Scenario: ok\n    Given x\n")
    return codes(tmp_path, capsys, "W017")


@pytest.mark.parametrize("status", ["active", "proposed"])
def test_a_step_with_an_issue_and_no_proof_warns_naming_the_plan_step_and_issue(tmp_path, capsys, status):
    [(name, message)] = w017(tmp_path, capsys, ", issue: 6, branch: b", status)
    assert name == "p.md" and "plan p step a" in message and "#6" in message and "checks:" in message


@pytest.mark.parametrize("step", ["", ", issue: 6", ", issue: 6, priority: P1"])
def test_a_step_that_has_not_started_does_not_warn(tmp_path, capsys, step):
    """A planned step gets `checks:` in the pull request that starts it, so it has none yet."""
    assert w017(tmp_path, capsys, step) == []


@pytest.mark.parametrize("step", [
    ", issue: 6, checks: [tests/test_unrouted_steps.py::test_a_step_with_no_issue_does_not_warn]",
    ", issue: 6, scenario: true",
    ", issue: 6, status: done, review: {by: L, note: n, at: 0123456789abcdef0123456789abcdef01234567, date: 2026-12-07, untestable: a judgment}",
])
def test_a_step_with_a_route_to_proof_does_not_warn(tmp_path, capsys, step):
    assert w017(tmp_path, capsys, step) == []


def test_a_step_the_sync_opens_an_issue_for_and_no_proof_warns(tmp_path, capsys):
    [(name, message)] = w017(tmp_path, capsys, ", branch: b")
    assert name == "p.md" and "plan p step a" in message and "<!-- ubiq-plan: p a -->" in message
    assert "checks:" in message


@pytest.mark.parametrize("step, status", [(", pr: 9", "active"), ("", "proposed"), (", branch: b", "proposed")])
def test_a_step_with_no_issue_that_the_sync_does_not_open_does_not_warn(tmp_path, capsys, step, status):
    assert w017(tmp_path, capsys, step, status) == []


def test_a_partial_step_does_not_warn_and_a_merged_step_without_proof_still_does(tmp_path, capsys):
    """Decision 0044: a step that names what `remaining` keeps its issue open on purpose."""
    (tmp_path / "partial").mkdir()
    (tmp_path / "merged").mkdir()
    assert w017(tmp_path / "partial", capsys, ", issue: 6, branch: b, pr: 9, remaining: Rule 3.") == []
    [(_name, message)] = w017(tmp_path / "merged", capsys, ", issue: 6, branch: b, pr: 9")
    assert "plan p step a" in message and "#6" in message


@pytest.mark.parametrize("status", ["abandoned", "done"])
@pytest.mark.parametrize("step", [", issue: 6, branch: b", ", branch: b"])
def test_an_abandoned_or_done_plan_does_not_warn(tmp_path, capsys, status, step):
    assert w017(tmp_path, capsys, step, status) == []


def _record(**step):
    return {"name": "p", "path": "plans/p.md", "status": "active", "issue": 1, "trunk": "main",
            "steps": {"a": {"requires": [], "pr": [9], **step}}}


def _warns(record, issue):
    return [a for a in plan(plan_desired(record), Snapshot([issue, {"number": 1, "state": "open"}])) if a["action"] == "warn"]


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


# The plan steps of this repository that W017 reports today. A step that has not started is exempt,
# so a step is listed here only once it has a branch or a pull request and still lacks proof: give it
# `checks:` and remove it here. Add a step only on purpose.
# `starter` stays unrouted until the owner's second-repository pilot supplies its evidence.
# `tracking-proof` stays unrouted until the owner reviews it: citing its test would close issue 649 on merge.
UNROUTED_STEPS: set[tuple[str, str]] = {
    ("simplification-2", "goals-readme-trim"),
    ("quick-adoption", "decision-0031"),
    ("no-code-dogfood", "starter"),
    ("no-code-dogfood", "tracking-proof"),
    # Decision 0040 is a proposal: the owner's merge accepts it, and the acceptance job closes the step.
    ("simplification-2", "tracking-package-decision"),
    # Decision 0043 is a proposal: the owner's merge accepts it, and the acceptance job closes the step.
    ("simplification-2", "checked-package-decision"),
    # no-code-dogfood/repeated-steps-decision tracks proposed decision 0041; the owner's merge accepts
    # it and the acceptance job closes the step with a review.
    ("no-code-dogfood", "repeated-steps-decision"),
    # checked-evidence/grouped-checks tracks proposed decision 0042; the owner's merge accepts it and
    # the acceptance job closes the step with a review.
    ("checked-evidence", "grouped-checks"),
    # compiler-checks-decisions/logical-form-question tracks proposed decision 0045 (logic parity). Its
    # name matches issue 986. The owner's merge accepts it and the acceptance job closes the step.
    ("compiler-checks-decisions", "logical-form-question"),
    # compiler-checks-decisions/reference-interpreter-question tracks proposed decision 0046; the
    # owner's merge accepts it and the acceptance job closes the step with a review.
    ("compiler-checks-decisions", "reference-interpreter-question"),
    # derived-built/derived-built-decision tracks proposed decision 0049; the owner's merge accepts it
    # and the acceptance job closes the step with a review.
    ("derived-built", "derived-built-decision"),
}
STEP = re.compile(r"^plan (\S+) step (\S+) ")

# W022: decision 0021 shipped and spec.md cites it, so step decisions-log-state of plan
# simplification-2 accepts it; it drops out of this set when that pull request lands.
# W022: the frontmatter-query trial and docs/query.md cite decision 0036, which the prototype above it
# builds; it drops out of this set when the owner accepts it.
# docs/github-sync.md cites decision 0042 in the pull request that builds it, and docs/spec.md and
# the repeated-steps feature cite decision 0041 in the pull request that builds it; each is the
# prototype of its decision and drops out of this set when the owner's merge accepts it.
# docs/github-sync.md cites proposed decision 0044 in the pull request that builds it, its prototype;
# it drops out of this set when the owner's merge accepts it. The markdown compiler prototype's
# README cites decision 0048 for measure_check.py in the same way.
CITED_PROPOSED = {"view-baseline", "frontmatter-query-fixture", "grouped-checks", "repeated-steps", "partial-steps",
                  "measure-check"}
CITED = re.compile(r"^decision (\S+) is proposed but ")


def untracked_diagnostics(diagnostics: list[dict]) -> list[dict]:
    """The diagnostics of `ubiq check --json` on this repository that no record tracks yet.

    W012 lists goal criteria that still lack a route to proof; the step no-code-dogfood/restate-criteria
    (issue 186) gives them one. W017 may report only steps in UNROUTED_STEPS, so a new unrouted step
    fails the repository tests until it is added, while a step that gains its proof drops out without
    an edit here. W022 may report only decisions in CITED_PROPOSED, in the same way. W018 is not
    filtered: decision 0051 gives a young collection `constant_fields.min_records` and a field constant
    by policy its `x-ubiq-constant` reason in the schema, so this repository reports none.
    """
    steps = [STEP.match(d["message"]) for d in diagnostics if d["code"] == "W017"]
    assert all(steps)
    assert {m.groups() for m in steps if m} <= UNROUTED_STEPS
    cited = [CITED.match(d["message"]) for d in diagnostics if d["code"] == "W022"]
    assert all(cited)
    assert {m[1] for m in cited if m} <= CITED_PROPOSED
    # W033 is one summary of the identifier words that no glossary term contains (decision 0014), and
    # it stays until the vocabulary covers them; it may be reported once.
    assert sum(d["code"] == "W033" for d in diagnostics) <= 1
    return [d for d in diagnostics if d["code"] not in ("W012", "W017", "W022", "W033")]


@pytest.mark.repo
def test_this_repository_reports_no_constant_field(repo_check):
    """Decision 0051: no test allowlist of constant fields. A young collection waits for
    `constant_fields.min_records` records, and a field constant by policy says why in its schema."""
    _status, report = repo_check
    assert [d["message"] for d in report["diagnostics"] if d["code"] == "W018"] == []


def test_a_dependency_s_unrouted_steps_warn_in_its_own_check_only(tmp_path, capsys):
    """A named dependency's tracking records belong to its own sync, so a repository that
    composes it gets none of its W012 or W017 warnings."""
    shared = tmp_path / "shared"
    shared.mkdir()
    repo(shared, plan_text=PLAN.format(status="active", step=", issue: 6, branch: b"))
    assert [name for name, _ in codes(shared, capsys, "W017")] == ["p.md"]
    app = tmp_path / "app"
    app.mkdir()
    (app / "ubiq.yaml").write_text(
        "edges:\n  external:\n    - {name: shared, path: ../shared, required: true}\n")
    assert codes(app, capsys, "W017") == []
