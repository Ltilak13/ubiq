"""Goal criteria accepted by tagged Gherkin scenarios (E016, `--results`, the pytest plugin)."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, ValidationError

from ubiq.cli import main
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.proof import CHECKS
from ubiq.scenarios import load_results, parse
from ubiq.schemas import load_schema
from ubiq.tracking.sync import Snapshot, goal_desired, goal_issue_desired, plan
from ubiq.xref import collect, values

ROOT = Path(__file__).resolve().parents[1]
FEATURE = "goals/demo-goal.feature"


# -- parsing -------------------------------------------------------------------------

def test_parse_reads_labels_from_scenario_and_feature_tags():
    found = parse("""@AC9 @wip
Feature: Demo
  # @AC7 in a comment is not a tag
  @AC1 @slow
  Scenario: one
    Given x

  Scenario Outline: two
    Given <v>

  @AC2
  Example: three
""")
    assert [(s.name, s.labels, s.line) for s in found] == [
        ("one", ("AC9", "AC1"), 5), ("two", ("AC9",), 8), ("three", ("AC9", "AC2"), 12)]


# -- E016 ----------------------------------------------------------------------------

GOAL = """---
name: demo-goal
status: active
criteria:
  AC1:
    scenario: true
  AC2:
    assessment: unassessed
    support: []
    gap: g
---

1. AC1: First.
2. AC2: Second.
"""


def repo(root, feature=None, goal=GOAL):
    (root / "goals").mkdir()
    (root / "goals/demo-goal.md").write_text(goal)
    if feature is not None:
        (root / FEATURE).write_text(feature)
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - {glob: "goals/*-goal.md", term_field: name, ns: goal}\ndocs: ["goals/*.md"]\n'
        'sync:\n  repo: o/r\n  records:\n    - {glob: "goals/*-goal.md", kind: goal}\n')
    return root


def e016(root, capsys):
    status = main(["check", "--root", str(root), "--json"])
    out = json.loads(capsys.readouterr().out)
    return status, [(Path(d["file"]).name, d["message"]) for d in out["diagnostics"] if d["code"] == "E016"]


def test_a_bound_criterion_with_its_tagged_scenario_passes(tmp_path, capsys):
    repo(tmp_path, "Feature: Demo\n  @AC1\n  Scenario: first\n    Given x\n")
    assert e016(tmp_path, capsys) == (0, [])


@pytest.mark.parametrize("feature, expected", [
    (None, "criterion AC1 sets scenario: true, but demo-goal.feature does not exist"),
    ("Feature: Demo\n  Scenario: untagged\n", "no scenario in demo-goal.feature is tagged @AC1"),
])
def test_a_bound_criterion_without_a_scenario_is_e016(tmp_path, capsys, feature, expected):
    repo(tmp_path, feature)
    status, found = e016(tmp_path, capsys)
    assert status == 1 and len(found) == 1 and expected in found[0][1]


@pytest.mark.parametrize("tag, reason", [("AC2", "names a criterion without scenario: true in"),
                                         ("AC9", "names no criterion of")])
def test_a_tag_that_names_no_bound_criterion_is_e016_at_the_scenario(tmp_path, capsys, tag, reason):
    repo(tmp_path, f"Feature: Demo\n  @AC1\n  Scenario: first\n\n  @{tag}\n  Scenario: other\n")
    status, found = e016(tmp_path, capsys)
    message = f"scenario 'other' is tagged @{tag}, which {reason} demo-goal.md"
    assert status == 1 and found == [("demo-goal.feature", message)]


# -- the schema ----------------------------------------------------------------------

SCHEMA = load_schema(ROOT, ROOT / ".ubiq/schemas/goal.yaml", index=Index(load_config(ROOT)))


def criterion(**fields):
    return {"name": "g", "status": "active", "summary": "s", "criteria": {"AC1": fields}}


def test_a_bound_criterion_stores_no_assessment():
    Draft202012Validator(SCHEMA).validate(criterion(scenario=True, issues=[3], priority="P2"))
    for extra in ({"assessment": "met"}, {"support": []}, {"gap": "g"},
                  {"review": {"by": "a", "note": "b", "at": "a" * 40, "date": "2026-11-28"}}):
        with pytest.raises(ValidationError):
            Draft202012Validator(SCHEMA).validate(criterion(scenario=True, **extra))
    with pytest.raises(ValidationError):
        Draft202012Validator(SCHEMA).validate(criterion(scenario=False))


def test_adoption_relations_require_a_scenario_and_exemptions_require_a_feature():
    validator = Draft202012Validator(SCHEMA)
    validator.validate(criterion(scenario=True, adopts="glossary"))
    validator.validate(criterion(scenario=True, adopts="glossary", exemption_reason="outside scope"))
    with pytest.raises(ValidationError):
        validator.validate(criterion(adopts="glossary"))
    with pytest.raises(ValidationError):
        validator.validate(criterion(scenario=True, exemption_reason="outside scope"))


@pytest.mark.parametrize("fields, valid", [
    ({"scenario": True}, True),
    ({"scenario": True, "adopts": "feature", "exemption_reason": "reason"}, True),
    ({"adopts": "feature", "exemption_reason": "reason"}, False),
    ({"scenario": True, "exemption_reason": "reason"}, False),
    ({"scenario": True, "adopts": "", "exemption_reason": "reason"}, False),
    ({"scenario": True, "adopts": "feature", "exemption_reason": " "}, False),
    ({"assessment": "unassessed", "support": [], "gap": "g"}, True),
    ({"assessment": "partial", "support": [], "gap": "g"}, False),
    ({"assessment": "met", "support": [], "gap": "g"}, False),
    ({"scenario": True, "assessed_in": {"goal": "other", "criterion": "AC1"}}, False),
    ({"scenario": True, "unknown": 1}, False),
])
def test_criterion_contract_through_goal_and_definition(fields, valid):
    # The reusable definition and the normal frontmatter entry point agree.
    definition = {"$defs": SCHEMA["$defs"], "$ref": "#/$defs/criterion"}
    for schema, instance in ((SCHEMA, criterion(**fields)), (definition, fields)):
        assert Draft202012Validator(schema).is_valid(instance) is valid


def test_criterion_reference_annotations_keep_instance_paths():
    data = criterion(scenario=True, adopts="adopted", requires=["required"], part_of=["parent"])
    data["criteria"]["AC2"] = {
        "assessment": "unassessed", "support": [{"feature": "supplier",
        "implementation": {"path": "src/a", "anchor": "a"},
        "check": {"path": "tests/a", "anchor": "a"}}], "gap": "g"}
    data["criteria"]["AC3"] = {"assessment": "unassessed", "support": [], "gap": "g",
                               "assessed_in": {"goal": "owner", "criterion": "AC1"}}
    Draft202012Validator(SCHEMA).validate(data)
    found = {(a.ref.edge, a.ref.ns, a.ref.single, a.ref.acyclic, keys, value)
             for a in collect(SCHEMA) for keys, value in values(data, a.steps)}
    assert found == {
        ("adopts", "feature", True, False, ("criteria", "AC1", "adopts"), "adopted"),
        ("requires", "feature", False, True, ("criteria", "AC1", "requires"), "required"),
        ("part_of", "goal", True, False, ("criteria", "AC1", "part_of"), "parent"),
        ("supported_by", "feature", False, False,
         ("criteria", "AC2", "support", "feature"), "supplier"),
        ("assessed_in", "goal", False, False,
         ("criteria", "AC3", "assessed_in", "goal"), "owner"),
    }


# -- results -------------------------------------------------------------------------

def results_file(tmp_path, *results):
    path = tmp_path / "results.json"
    path.write_text(json.dumps({"version": 1, "results": [
        {"feature": str(tmp_path / f), "scenario": s, "labels": labels, "outcome": o}
        for f, s, labels, o in results]}))
    return path


def test_results_must_cover_all_declared_cases(tmp_path):
    repo(tmp_path, "Feature: Demo\n  @AC1\n  Scenario: a\n  @AC1\n  Scenario: b\n")
    def write(rows):
        path = tmp_path / "results.json"
        path.write_text(json.dumps({"version": 1, "results": rows}))
        return load_results(path, tmp_path)
    first = {"feature": FEATURE, "scenario": "a", "line": 3, "example": {}, "outcome": "passed"}
    second = {**first, "scenario": "b", "line": 5}
    key = (FEATURE, "AC1")
    assert key not in write([first])
    assert write([first, second])[key] == "passed"
    assert key not in write([first, first])
    assert key not in write([first, {**second, "line": 99}])
    assert key not in write([first, {**second, "outcome": "skipped"}])
    assert write([first, {**second, "outcome": "failed"}])[key] == "failed"


def test_invalid_evidence_withholds_passes_but_keeps_failures(tmp_path):
    repo(tmp_path, "Feature: Demo\n  @AC1\n  Scenario: a\n  @AC2\n  Scenario: b\n")
    failed = {"feature": FEATURE, "scenario": "a", "line": 3, "example": {}, "outcome": "failed"}
    passed = {**failed, "scenario": "b", "line": 5, "outcome": "passed"}
    path = tmp_path / "results.json"
    for report in ({"execution_error": True, "results": [failed, passed]},
                   {"results": [failed, passed, passed]}):
        path.write_text(json.dumps({"version": 1, **report}))
        assert load_results(path, tmp_path) == {(FEATURE, "AC1"): "failed"}


def test_a_file_without_the_version_is_rejected(tmp_path):
    (tmp_path / "r.json").write_text('{"results": []}')
    with pytest.raises(ValueError, match="results file"):
        load_results(tmp_path / "r.json", tmp_path)


# -- derived state -------------------------------------------------------------------

def goal(issue=0, **criteria):
    return {"name": "demo-goal", "path": "goals/demo-goal.md", "issue": issue, "criteria": criteria,
            "text": {ac: f"{n}. {ac}: Text." for n, ac in enumerate(criteria, 1)}}


BOUND = {"scenario": True}
MARK = "<!-- ubiq-goal: demo-goal AC1 -->"


def gh(number, state="open", marker=MARK):
    return {"number": number, "state": state, "body": f"x\n{marker}", "user": {"login": "github-actions[bot]"}}


def actions(items, snapshot):
    return [(a["action"], a.get("issue"), a.get("title", "")) for a in plan(items, Snapshot(snapshot)) if a["action"] != "noop"]


def test_a_passing_scenario_closes_the_criterion_issue():
    items = goal_desired(goal(AC1=BOUND), "abc", results={(FEATURE, "AC1"): "passed"})
    assert actions(items, [gh(5)]) == [("close", 5, "")]
    assert f"Every scenario tagged `@AC1` in `{FEATURE}` passed at abc." in items[0].close_comment


@pytest.mark.parametrize("results", [None, {}, {(FEATURE, "AC1"): "failed"}])
def test_without_a_passing_result_the_criterion_stays_open(results):
    assert actions(goal_desired(goal(AC1=BOUND), results=results), [gh(5)]) == []


def test_a_failing_scenario_after_its_issue_closed_opens_a_regression():
    items = goal_desired(goal(AC1=BOUND), results={(FEATURE, "AC1"): "failed"}, prioritized_only=True)
    [(action, _, title)] = actions(items, [gh(5, state="closed")])
    assert action == "create" and title.startswith("Regression: ")
    assert "failed on `main`" in items[0].body
    # Not run is not a regression: nothing opens.
    assert actions(goal_desired(goal(AC1=BOUND), results={}), [gh(5, state="closed")]) == [("closed-unproved", 5, "")]


def test_the_goal_issue_closes_when_every_criterion_holds():
    met = {"assessment": "met", "support": [], "gap": "g", "review": {}}
    elsewhere = {"assessment": "unassessed", "support": [], "gap": "g",
                 "assessed_in": {"goal": "other-goal", "criterion": "AC1"}}
    other = {**goal(AC1=BOUND), "name": "other-goal", "path": "goals/other-goal.md"}
    goals = [goal(issue=9, AC1=BOUND, AC2=met, AC3=elsewhere), other]
    passed = {(FEATURE, "AC1"): "passed", ("goals/other-goal.feature", "AC1"): "passed"}
    [item] = goal_issue_desired(goals, "abc", passed)
    assert item.state == "closed" and actions([item], [gh(9, marker="")]) == [("close", 9, "")]
    for results in (None, {**passed, ("goals/other-goal.feature", "AC1"): "failed"}):
        [item] = goal_issue_desired(goals, "abc", results)
        assert item.state == "open"


# -- the pytest plugin ---------------------------------------------------------------

def test_the_plugin_writes_each_scenario_outcome_with_its_labels(tmp_path):
    pytest.importorskip("pytest_bdd")
    (tmp_path / "demo.feature").write_text(
        "Feature: Demo\n  @AC1\n  Scenario: one\n    Given x\n\n"
        "  @AC2 @slow\n  Scenario Outline: two\n    Given <v>\n\n    Examples:\n      | v |\n      | x |\n      | y |\n")
    (tmp_path / "test_demo.py").write_text(
        "from pytest_bdd import given, scenarios\nscenarios('demo.feature')\n"
        "@given('x')\ndef _x(): pass\n@given('y')\ndef _y(): raise AssertionError\n")
    out = tmp_path / "results.json"
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                    "-p", "ubiq.pytest_plugin", f"--ubiq-results={out}"],
                   cwd=tmp_path, capture_output=True, check=False)
    assert load_results(out, tmp_path) == {("demo.feature", "AC1"): "passed", ("demo.feature", "AC2"): "failed"}


def test_the_plugin_is_not_loaded_unless_named(tmp_path):
    (tmp_path / "test_x.py").write_text("def test_x(): pass\n")
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--ubiq-results=r.json"],
                         cwd=tmp_path, capture_output=True, text=True, check=False)
    assert run.returncode != 0 and "unrecognized arguments: --ubiq-results" in run.stderr


def test_outline_examples_must_each_run(tmp_path):
    repo(tmp_path, "Feature: Demo\n  @AC1\n  Scenario Outline: value <v>\n    Given <v>\n"
                   "    Examples:\n      | v |\n      | x |\n      | y |\n")
    one = {"feature": FEATURE, "line": 3, "example": {"v": "x"}, "outcome": "passed"}
    path = tmp_path / "r.json"
    def outcome(rows):
        path.write_text(json.dumps({"version": 1, "results": rows}))
        return load_results(path, tmp_path).get((FEATURE, "AC1"))
    assert outcome([one]) is None
    assert outcome([one, {**one, "example": {"v": "y"}}]) == "passed"
    assert outcome([one, one]) is None


def test_teardown_failure_cannot_count_as_a_pass(tmp_path):
    pytest.importorskip("pytest_bdd")
    (tmp_path / "demo.feature").write_text("Feature: Demo\n  @AC1\n  Scenario: one\n    Given x\n")
    (tmp_path / "test_demo.py").write_text(
        "import pytest\nfrom pytest_bdd import given, scenarios\nscenarios('demo.feature')\n"
        "@pytest.fixture(autouse=True)\ndef broken():\n    yield\n    raise AssertionError('teardown')\n"
        "@given('x')\ndef _x(): pass\n")
    out = tmp_path / "results.json"
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                    "-p", "ubiq.pytest_plugin", f"--ubiq-results={out}"],
                   cwd=tmp_path, capture_output=True, check=False)
    assert json.loads(out.read_text())["execution_error"] is True
    assert load_results(out, tmp_path) == {}


def test_plugin_outline_identity_survives_deselection(tmp_path):
    pytest.importorskip("pytest_bdd")
    (tmp_path / "demo.feature").write_text(
        "Feature: Demo\n  @AC1\n  Scenario Outline: value <v>\n    Given <v>\n"
        "    Examples:\n      | v |\n      | x |\n      | y |\n")
    (tmp_path / "test_demo.py").write_text(
        "from pytest_bdd import given, scenarios\nscenarios('demo.feature')\n"
        "@given('x')\n@given('y')\ndef _x(): pass\n")
    out = tmp_path / "results.json"
    cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
           "-p", "ubiq.pytest_plugin", f"--ubiq-results={out}"]
    for extra, expected in [([], {("demo.feature", "AC1"): "passed"}), (["-k", "x"], {})]:
        run = subprocess.run(cmd + extra, cwd=tmp_path, capture_output=True, check=False)
        assert run.returncode == 0
        assert load_results(out, tmp_path) == expected


def test_plugin_flags_collection_errors(tmp_path):
    (tmp_path / "test_broken.py").write_text("raise RuntimeError('collection')\n")
    out = tmp_path / "results.json"
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                    "-p", "ubiq.pytest_plugin", f"--ubiq-results={out}"],
                   cwd=tmp_path, capture_output=True, check=False)
    assert json.loads(out.read_text())["execution_error"] is True


def test_plugin_flags_setup_errors(tmp_path):
    pytest.importorskip("pytest_bdd")
    (tmp_path / "demo.feature").write_text("Feature: Demo\n  @AC1\n  Scenario: one\n    Given x\n")
    (tmp_path / "test_demo.py").write_text(
        "import pytest\nfrom pytest_bdd import given, scenarios\nscenarios('demo.feature')\n"
        "@pytest.fixture(autouse=True)\ndef broken(): raise RuntimeError('setup')\n"
        "@given('x')\ndef _x(): pass\n")
    out = tmp_path / "results.json"
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                    "-p", "ubiq.pytest_plugin", f"--ubiq-results={out}"],
                   cwd=tmp_path, capture_output=True, check=False)
    assert json.loads(out.read_text())["execution_error"] is True
    assert load_results(out, tmp_path) == {}


def test_rule_and_examples_tags_share_declarations(tmp_path):
    feature = ("Feature: Demo\n  @AC1\n  Rule: a rule\n    Scenario Outline: one\n"
               "      Given <v>\n      @AC2\n      Examples:\n        | v |\n        | x |\n")
    assert parse(feature)[0].labels == ("AC1", "AC2")
    repo(tmp_path, feature)
    path = tmp_path / "r.json"
    path.write_text(json.dumps({"version": 1, "results": [{"feature": FEATURE, "line": 4,
                                                          "example": {"v": "x"}, "outcome": "passed"}]}))
    assert load_results(path, tmp_path) == {(FEATURE, "AC1"): "passed", (FEATURE, "AC2"): "passed"}


def test_outline_escaped_backslash_before_delimiter_does_not_hide_row(tmp_path):
    repo(tmp_path, "Feature: Demo\n  @AC1\n  Scenario Outline: value\n    Given x\n"
                   "    Examples:\n      | a | b |\n      | x | y |\n      | z\\\\ | w |\n")
    path = tmp_path / "r.json"
    result = {"feature": FEATURE, "line": 3, "example": {"a": "x", "b": "y"}, "outcome": "passed"}
    path.write_text(json.dumps({"version": 1, "results": [result]}))
    assert load_results(path, tmp_path) == {}
    result2 = {**result, "example": {"a": "z\\", "b": "w"}}
    path.write_text(json.dumps({"version": 1, "results": [result, result2]}))
    assert load_results(path, tmp_path) == {(FEATURE, "AC1"): "passed"}


def test_scenarios_alias_adds_outline_examples(tmp_path):
    repo(tmp_path, "Feature: Demo\n  @AC1\n  Scenario Outline: value\n    Given x\n"
                   "    Examples:\n      | v |\n      | x |\n"
                   "    Scenarios:\n      | v |\n      | y |\n")
    path = tmp_path / "r.json"
    path.write_text(json.dumps({"version": 1, "results": [{"feature": FEATURE, "line": 3,
        "example": {"v": "x"}, "outcome": "passed"}]}))
    assert load_results(path, tmp_path) == {}


@pytest.mark.parametrize("delimiter", ['\"\"\"', '```'])
def test_docstrings_do_not_create_scenarios(tmp_path, delimiter):
    repo(tmp_path, f"Feature: Demo\n  @AC1\n  Scenario: real\n    Given x\n      {delimiter}\n"
                   f"Scenario: example text\n      {delimiter}\n")
    path = tmp_path / "r.json"
    path.write_text(json.dumps({"version": 1, "results": [{"feature": FEATURE, "line": 3,
                                                           "example": {}, "outcome": "passed"}]}))
    assert [s.name for s in parse((tmp_path / FEATURE).read_text())] == ["real"]
    assert load_results(path, tmp_path) == {(FEATURE, "AC1"): "passed"}


def test_outline_values_preserve_unknown_backslash_escapes(tmp_path):
    repo(tmp_path, "Feature: Demo\n  @AC1\n  Scenario Outline: value\n    Given x\n"
                   "    Examples:\n      | v |\n      | C:\\temp |\n")
    path = tmp_path / "r.json"
    path.write_text(json.dumps({"version": 1, "results": [{"feature": FEATURE, "line": 3,
        "example": {"v": "C:\\temp"}, "outcome": "passed"}]}))
    assert load_results(path, tmp_path) == {(FEATURE, "AC1"): "passed"}


def test_revision_root_includes_feature_beside_non_md_record(tmp_path):
    from ubiq.tracking.sync import revision_root

    (tmp_path / "goals").mkdir()
    (tmp_path / "ubiq.yaml").write_text('sync:\n  repo: o/r\n  records:\n    - {glob: "goals/*.goal", kind: goal}\n')
    (tmp_path / "goals/example.goal").write_text("goal")
    (tmp_path / "goals/example.feature").write_text("Feature: example\n")
    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path, capture_output=True, check=True)
    git("init")
    git("add", ".")
    git("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-m", "test")
    with revision_root(tmp_path, "HEAD") as source:
        assert (source / "goals/example.feature").read_text() == "Feature: example\n"


def test_missing_step_definition_is_execution_error(tmp_path):
    pytest.importorskip("pytest_bdd")
    (tmp_path / "demo.feature").write_text("Feature: Demo\n  @AC1\n  Scenario: one\n    Given unknown\n")
    (tmp_path / "test_demo.py").write_text("from pytest_bdd import scenarios\nscenarios('demo.feature')\n")
    out = tmp_path / "results.json"
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                    "-p", "ubiq.pytest_plugin", f"--ubiq-results={out}"],
                   cwd=tmp_path, capture_output=True, check=False)
    assert json.loads(out.read_text())["execution_error"] is True
    assert load_results(out, tmp_path) == {}


def test_localized_outline_without_examples_cannot_pass(tmp_path):
    repo(tmp_path, "# language: fr\nFonctionnalité: Demo\n  @AC1\n  Plan du scénario: vide\n    Soit x\n")
    path = tmp_path / "r.json"
    path.write_text(json.dumps({"version": 1, "results": [{"feature": FEATURE, "line": 4,
        "example": {}, "outcome": "passed"}]}))
    assert load_results(path, tmp_path) == {}


def test_plugin_records_examples_tags(tmp_path):
    pytest.importorskip("pytest_bdd")
    (tmp_path / "demo.feature").write_text(
        "Feature: Demo\n  Scenario Outline: value <v>\n    Given <v>\n"
        "    @AC1\n    Examples:\n      | v |\n      | x |\n")
    (tmp_path / "test_demo.py").write_text(
        "from pytest_bdd import given, scenarios\nscenarios('demo.feature')\n"
        "@given('x')\ndef _x(): pass\n")
    out = tmp_path / "results.json"
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                          "-p", "ubiq.pytest_plugin", f"--ubiq-results={out}"],
                         cwd=tmp_path, capture_output=True, check=False)
    assert run.returncode == 0
    assert json.loads(out.read_text())["results"][0]["labels"] == ["AC1"]
    assert load_results(out, tmp_path) == {("demo.feature", "AC1"): "passed"}


def test_identical_outline_rows_are_distinct_executions(tmp_path):
    pytest.importorskip("pytest_bdd")
    (tmp_path / "demo.feature").write_text(
        "Feature: Demo\n  @AC1\n  Scenario Outline: value <v>\n    Given <v>\n"
        "    Examples:\n      | v |\n      | x |\n      | x |\n")
    (tmp_path / "test_demo.py").write_text(
        "from pytest_bdd import given, scenarios\nscenarios('demo.feature')\n"
        "@given('x')\ndef _x(): pass\n")
    out = tmp_path / "results.json"
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                          "-p", "ubiq.pytest_plugin", f"--ubiq-results={out}"],
                         cwd=tmp_path, capture_output=True, check=False)
    assert run.returncode == 0
    data = json.loads(out.read_text())
    assert [row["example_index"] for row in data["results"]] == [0, 1]
    assert load_results(out, tmp_path) == {("demo.feature", "AC1"): "passed"}
    data["results"][1] = data["results"][0]
    out.write_text(json.dumps(data))
    assert load_results(out, tmp_path) == {}
    data["results"].pop()
    out.write_text(json.dumps(data))
    assert load_results(out, tmp_path) == {}


def test_example_index_counts_all_rows_across_tables(tmp_path):
    repo(tmp_path, "Feature: Demo\n  @AC1\n  Scenario Outline: value\n    Given <v>\n"
                   "    Examples:\n      | v |\n      | y |\n      | x |\n"
                   "    Examples:\n      | v |\n      | x |\n")
    path = tmp_path / "r.json"
    def row(value, index):
        return {"feature": FEATURE, "line": 3, "example": {"v": value},
                "example_index": index, "outcome": "passed"}
    rows = [row("y", 0), row("x", 1), row("x", 2)]
    path.write_text(json.dumps({"version": 1, "results": rows}))
    assert load_results(path, tmp_path) == {(FEATURE, "AC1"): "passed"}
    rows[-1]["example_index"] = 0
    path.write_text(json.dumps({"version": 1, "results": rows}))
    assert load_results(path, tmp_path) == {}


def test_duplicate_rows_with_other_parameter_axis_cannot_prove_completeness(tmp_path):
    pytest.importorskip("pytest_bdd")
    (tmp_path / "demo.feature").write_text(
        "Feature: Demo\n  @AC1\n  Scenario Outline: value <v>\n    Given <v>\n"
        "    Examples:\n      | v |\n      | x |\n      | x |\n")
    (tmp_path / "test_demo.py").write_text(
        "import pytest\nfrom pytest_bdd import given, scenarios\nscenarios('demo.feature')\n"
        "@pytest.fixture(params=['env0', 'env1'], autouse=True)\ndef env(request): pass\n"
        "@given('x')\ndef _x(): pass\n")
    out = tmp_path / "results.json"
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                          "-p", "ubiq.pytest_plugin", f"--ubiq-results={out}", "-k", "x0"],
                         cwd=tmp_path, capture_output=True, check=False)
    assert run.returncode == 0
    data = json.loads(out.read_text())
    assert len(data["results"]) == 2
    assert [row["example_index"] for row in data["results"]] == [0, 0]
    assert load_results(out, tmp_path) == {}


def test_example_labels_exclude_unrelated_parameter_marks(tmp_path):
    pytest.importorskip("pytest_bdd")
    (tmp_path / "demo.feature").write_text(
        "Feature: Demo\n  Scenario Outline: value <v>\n    Given <v>\n"
        "    @AC1\n    Examples:\n      | v |\n      | x |\n")
    (tmp_path / "test_demo.py").write_text(
        "import pytest\nfrom pytest_bdd import given, scenarios\nscenarios('demo.feature')\n"
        "@pytest.fixture(params=[pytest.param('a', marks=pytest.mark.AC9)], autouse=True)\n"
        "def env(request): pass\n@given('x')\ndef _x(): pass\n")
    out = tmp_path / "results.json"
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                          "-p", "ubiq.pytest_plugin", f"--ubiq-results={out}"],
                         cwd=tmp_path, capture_output=True, check=False)
    assert run.returncode == 0
    assert json.loads(out.read_text())["results"][0]["labels"] == ["AC1"]


# -- the pytest plugin under pytest-xdist --------------------------------------

def _plugin_run(tmp_path, *extra):
    out = tmp_path / "results.json"
    out.unlink(missing_ok=True)
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                          "-p", "ubiq.pytest_plugin", f"--ubiq-results={out}", *extra],
                         cwd=tmp_path, capture_output=True, text=True, check=False)
    data = json.loads(out.read_text())
    data["results"].sort(key=lambda row: row["test"])
    data["checks"].sort(key=lambda row: row["test"])
    return run.returncode, data


def test_the_plugin_writes_the_same_results_under_xdist(tmp_path):
    pytest.importorskip("pytest_bdd")
    pytest.importorskip("xdist")
    (tmp_path / "demo.feature").write_text(
        "Feature: Demo\n  @AC1\n  Scenario: one\n    Given x\n\n"
        "  @AC2\n  Scenario Outline: two\n    Given <v>\n\n    Examples:\n      | v |\n      | x |\n      | y |\n")
    (tmp_path / "test_demo.py").write_text(
        "from pytest_bdd import given, scenarios\nscenarios('demo.feature')\n"
        "@given('x')\ndef _x(): pass\n@given('y')\ndef _y(): raise AssertionError\n")
    (tmp_path / "test_checks.py").write_text(
        "import pytest\ndef test_passes(): pass\ndef test_fails(): assert False\n"
        "@pytest.mark.skip\ndef test_skipped(): pass\n")
    status, serial = _plugin_run(tmp_path)
    assert status == 1 and serial["execution_error"] is False
    assert [row["outcome"] for row in serial["checks"]] == ["failed", "passed", "skipped"]
    assert _plugin_run(tmp_path, "-n", "2") == (status, serial)
    assert load_results(tmp_path / "results.json", tmp_path) == {
        ("demo.feature", "AC1"): "passed", ("demo.feature", "AC2"): "failed",
        **{(CHECKS, f"test_checks.py::test_{name}"): outcome
           for name, outcome in [("fails", "failed"), ("passes", "passed"), ("skipped", "skipped")]}}


@pytest.mark.parametrize("broken", ["collection", "setup", "teardown", "missing step"])
def test_the_plugin_flags_execution_errors_under_xdist(tmp_path, broken):
    pytest.importorskip("pytest_bdd")
    pytest.importorskip("xdist")
    (tmp_path / "demo.feature").write_text(
        "Feature: Demo\n  @AC1\n  Scenario: one\n    Given " + ("unknown" if broken == "missing step" else "x") + "\n")
    fixture = {"setup": "@pytest.fixture(autouse=True)\ndef broken(): raise RuntimeError('setup')\n",
               "teardown": "@pytest.fixture(autouse=True)\ndef broken():\n    yield\n    raise RuntimeError('teardown')\n"}
    (tmp_path / "test_demo.py").write_text(
        "import pytest\nfrom pytest_bdd import given, scenarios\nscenarios('demo.feature')\n"
        + fixture.get(broken, "") + "@given('x')\ndef _x(): pass\n")
    if broken == "collection":
        (tmp_path / "test_broken.py").write_text("raise RuntimeError('collection')\n")
    _, data = _plugin_run(tmp_path, "-n", "2")
    assert data["execution_error"] is True
    assert load_results(tmp_path / "results.json", tmp_path) == {}
