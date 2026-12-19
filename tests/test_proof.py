"""Records proved by the tests they cite in `checks:` (ubiq.proof)."""

from pathlib import Path

import pytest
import yaml

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.proof import CHECKS, all_cited, defined, describe, executable, outcome
from ubiq.tracking.sync import (
    Snapshot,
    feature_desired,
    goal_desired,
    plan,
    plan_desired,
)

SHA = "a" * 40
REVIEW = {"by": "Lucas", "note": "Read the diff.", "at": SHA, "date": "2026-12-01"}
TEST = "tests/test_demo.py::test_demo"


def ran(*rows):
    return {(CHECKS, test): result for test, result in rows}


# -- outcomes ----------------------------------------------------------------------------

def test_every_cited_test_must_pass():
    assert outcome(ran((TEST, "passed")), [TEST]) == "passed"
    assert outcome(ran((TEST, "passed")), [TEST, "tests/test_demo.py::test_other"]) is None
    assert outcome(ran((TEST, "passed"), ("tests/test_demo.py::test_other", "failed")),
                   [TEST, "tests/test_demo.py::test_other"]) == "failed"


@pytest.mark.parametrize("result", ["skipped", "error"])
def test_a_skipped_or_broken_test_withholds_a_pass_without_failing(result):
    assert outcome(ran((TEST, result)), [TEST]) is None


def test_a_node_id_covers_its_parametrized_cases():
    cases = ran((f"{TEST}[a]", "passed"), (f"{TEST}[b]", "passed"))
    assert outcome(cases, [TEST]) == "passed"
    assert outcome({**cases, (CHECKS, f"{TEST}[c]"): "failed"}, [TEST]) == "failed"
    assert outcome(ran((f"{TEST}_longer", "passed")), [TEST]) is None


def test_no_results_and_no_citations_prove_nothing():
    assert outcome(None, [TEST]) is None
    assert outcome(ran((TEST, "passed")), []) is None


def test_scenarios_and_cited_tests_are_executable_proof_and_a_review_is_not():
    assert executable({"checks": [TEST]}) and executable({"scenario": True})
    assert not executable({"review": REVIEW}) and not executable({"checks": []})


def test_the_closing_text_names_the_commit_and_each_test():
    assert describe([TEST], "abc") == f"Every cited test passed at abc: `{TEST}`."


# -- citations name real tests -----------------------------------------------------------

@pytest.fixture
def suite(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_demo.py").write_text(
        "def test_demo():\n    pass\n\n\nclass TestGroup:\n    def test_inside(self):\n        pass\n")
    return tmp_path


@pytest.mark.parametrize("node", [TEST, "tests/test_demo.py::TestGroup::test_inside"])
def test_a_function_or_class_method_is_a_test(suite, node):
    assert defined(suite, node, Index(load_config(suite))) == ""


@pytest.mark.parametrize("node, reason", [
    ("tests/test_gone.py::test_demo", "names tests/test_gone.py, which does not exist"),
    ("tests/test_demo.py::test_renamed", "names no test function test_renamed in tests/test_demo.py"),
    ("tests/test_demo.py::TestMissing::test_inside", "names no test class TestMissing"),
    ("tests/test_demo.py", "is not a pytest node id"),
    ("../outside.py::test_x", "is outside the repository"),
])
def test_a_citation_that_names_no_test_says_why(suite, node, reason):
    assert reason in defined(suite, node, Index(load_config(suite)))


def test_a_run_includes_every_cited_test_once():
    goal = {"criteria": {"AC1": {"checks": [TEST]}, "AC2": {"scenario": True}}}
    step_plan = {"steps": {"a": {"checks": [TEST, "tests/test_demo.py::test_b"]}}}
    feature = {"name": "demo", "checks": ["tests/test_demo.py::test_c"]}
    assert all_cited([("goal", goal), ("plan", step_plan), ("feature", feature)]) == [
        TEST, "tests/test_demo.py::test_b", "tests/test_demo.py::test_c"]


# -- the sync closes a record on its cited tests -----------------------------------------

def goal(**criterion):
    return {"name": "demo-goal", "path": "goals/demo-goal.md", "text": {"AC1": "AC1: Text."},
            "criteria": {"AC1": {"issues": [5], **criterion}}}


def gh(number, state="open", marker="ubiq-goal: demo-goal AC1"):
    return {"number": number, "state": state, "body": f"x\n<!-- {marker} -->",
            "user": {"login": "github-actions[bot]"}}


def actions(items, snapshot):
    return [(a["action"], a.get("issue")) for a in plan(items, Snapshot(snapshot)) if a["action"] not in ("noop", "warn")]


def test_a_criterion_is_met_when_its_cited_tests_pass_on_main():
    [item] = goal_desired(goal(checks=[TEST]), "abc", results=ran((TEST, "passed")))
    assert item.state == "closed" and actions([item], [gh(5)]) == [("close", 5)]
    assert f"`{TEST}`" in item.close_comment and "at abc" in item.close_comment
    assert f"python3 -m pytest {TEST}" in item.body


@pytest.mark.parametrize("results", [None, {}, ran((TEST, "skipped"))])
def test_a_criterion_stays_open_until_its_tests_pass(results):
    [item] = goal_desired(goal(checks=[TEST]), results=results)
    assert item.state == "open" and not item.regression


def test_a_failing_cited_test_after_the_issue_closed_opens_a_regression():
    [item] = goal_desired(goal(checks=[TEST]), results=ran((TEST, "failed")))
    assert item.regression and "## Regression" in item.body
    [(action, _)] = actions([item], [gh(5, "closed")])
    assert action == "create"


def test_scenarios_and_cited_tests_must_both_pass():
    both = goal(checks=[TEST], scenario=True)
    scenario = ("goals/demo-goal.feature", "AC1")
    [item] = goal_desired(both, results={**ran((TEST, "passed")), scenario: "failed"})
    assert item.state == "open" and item.regression
    [item] = goal_desired(both, "abc", results={**ran((TEST, "passed")), scenario: "passed"})
    assert item.state == "closed" and "@AC1" in item.close_comment and TEST in item.close_comment


def plan_record(**step):
    return {"name": "p", "path": "docs/plans/p.md", "status": "active", "issue": 1, "trunk": "main",
            "steps": {"a": {"issue": 6, "requires": [], **step}, "b": {"issue": 7, "requires": []}}}


def test_a_plan_step_closes_on_its_own_cited_tests():
    items = plan_desired(plan_record(checks=[TEST]), sha="abc", results=ran((TEST, "passed")))
    [closed] = [i for i in items if i.state == "closed"]
    assert closed.ident == {"plan": "p", "step": "a"} and TEST in closed.close_comment


def test_a_review_cannot_stand_in_for_cited_tests():
    record = plan_record(checks=[TEST], status="done", review=REVIEW)
    assert all(i.state == "open" for i in plan_desired(record, results=ran((TEST, "failed"))))
    assert all(i.state == "open" for i in plan_desired(record, results=None))


def feature(**extra):
    return {"name": "demo", "path": "features/demo.md", "summary": "A demo.", "docs": "docs/x.md",
            "status": "planned", "issue": 5, **extra}


def test_a_feature_ships_on_its_cited_tests_whatever_its_status():
    [item] = feature_desired(feature(checks=[TEST]), "abc", results=ran((TEST, "passed")))
    assert item.state == "closed" and TEST in item.close_comment
    [item] = feature_desired(feature(checks=[TEST], status="shipped"), results=ran((TEST, "failed")))
    assert item.state == "open" and item.regression


# -- the schema keeps a tested criterion free of hand assessment -------------------------

@pytest.mark.repo
def test_a_criterion_that_cites_tests_stores_no_assessment():
    from jsonschema import Draft202012Validator
    from referencing import Registry, Resource
    from referencing.jsonschema import DRAFT202012

    schemas = Path(__file__).resolve().parents[1] / ".ubiq/schemas"
    registry = Registry().with_resources(
        (p.name, Resource.from_contents(yaml.safe_load(p.read_text()), default_specification=DRAFT202012))
        for p in schemas.glob("*.yaml"))
    criterion = Draft202012Validator({"$ref": "goal.yaml#/$defs/criterion"}, registry=registry)
    assert criterion.is_valid({"checks": [TEST]})
    assert criterion.is_valid({"checks": [TEST], "scenario": True})
    assert not criterion.is_valid({"checks": [TEST], "assessment": "met"})
    # Evidence pointers stay for readers and maps; the cited tests decide.
    support = [{"feature": "demo", "implementation": {"path": "x.py", "anchor": "x"},
                "check": {"path": "tests/test_demo.py", "anchor": "def test_demo("}}]
    assert criterion.is_valid({"checks": [TEST], "support": support})
    assert not criterion.is_valid({"scenario": True, "support": support})
    assert not criterion.is_valid({"support": support})
    assert not criterion.is_valid({"checks": ["tests/test_demo.py"]})
    assert not criterion.is_valid({"checks": []})
    review = Draft202012Validator({"$ref": "tracking.yaml#/properties/review"}, registry=registry)
    assert review.is_valid({**REVIEW, "untestable": "It needs a person's judgment."})
    assert not review.is_valid({**REVIEW, "untestable": " "})


def test_a_citation_that_names_no_test_is_e020_at_its_line(suite):
    from ubiq.config import load_config
    from ubiq.index import Index
    from ubiq.proof import diagnostics
    from ubiq.schemas import RecordFile

    record = suite / "p.md"
    record.write_text("---\nsteps:\n  a:\n    checks: [tests/test_demo.py::test_demo, tests/test_demo.py::test_gone]\n---\n")
    index = Index(load_config(suite))
    [found] = diagnostics(suite, "plan", [RecordFile.read("plan", record, suite, index)], index)
    assert (found.code, found.line) == ("E020", 4)
    assert found.message == ("step a cites tests/test_demo.py::test_gone, which names no test function "
                             "test_gone in tests/test_demo.py; update `checks:` in p.md:4")


# -- this repository governs itself -------------------------------------------------------

@pytest.mark.repo
def test_this_repository_cites_only_tests_that_exist_and_judges_only_what_no_test_can():
    from ubiq.config import load_config
    from ubiq.proof import records
    from ubiq.tracking.sync import tracked_kinds_and_records

    root = Path(__file__).resolve().parents[1]
    index = Index(load_config(root))
    problems = []
    for kind, record in tracked_kinds_and_records(index.config, index=index):
        for label, spec in records(kind, record):
            where = f"{record.get('path', record.get('name'))} {label}"
            problems += [f"{where}: {node} {reason}" for node in spec.get("checks", [])
                         if (reason := defined(root, node, index))]
            review = spec.get("review")
            if isinstance(review, dict) and not executable(spec) and not review.get("untestable"):
                problems.append(f"{where}: proved by a review that does not say why no test can prove it")
    assert problems == [], "\n".join(problems)
