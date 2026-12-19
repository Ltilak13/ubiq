"""Setup steps that every scenario of a feature or rule repeats (W032)."""

from pathlib import Path

import pytest
from test_tracking import errors, run

from ubiq import repeated_steps
from ubiq.base import GherkinMissing
from ubiq.config import load_config
from ubiq.index import Index

ROOT = Path(__file__).resolve().parents[1]


def found(root, text, name="a.feature"):
    """(line, message) of each W032 in a file `name` of `root` that holds `text`."""
    path = root / name
    path.write_text(text)
    return [(d.line, d.message) for d in repeated_steps.check([path], Index(load_config(root)))]


def feature(*scenarios, head="Feature: Demo\n"):
    """A feature with one scenario per list of steps, each scenario named by its number."""
    return head + "".join(f"  Scenario: {n}\n" + "".join(f"    {step}\n" for step in steps)
                          for n, steps in enumerate(scenarios, 1))


def test_a_shared_first_step_is_reported_at_the_first_scenario(tmp_path):
    text = feature(["Given a repository", "And a file", "When I run", "Then it passes"],
                   ["Given a repository", "But a file", "When I run", "Then it fails"],
                   ["Given a repository", "And a file", "And another file", "When I run"])
    assert found(tmp_path, text) == [
        (3, 'all 3 scenarios of "Demo" start with the same 2 steps; move them to a Background')]
    one = feature(["Given a repository", "When I run"], ["Given a repository", "Then it fails"])
    assert found(tmp_path, one) == [
        (3, 'all 2 scenarios of "Demo" start with the same 1 step; move it to a Background')]


def test_scenarios_that_differ_are_not_reported(tmp_path):
    # Another text, doc string or data table makes another step.
    assert found(tmp_path, feature(["Given a repository"], ["Given a workspace"])) == []
    doc = ['Given the file "a":', '  """', "  {}", '  """']
    assert found(tmp_path, feature(doc, [*doc[:2], "  []", doc[3]])) == []
    table = ["Given the rows:", "  | a |", "  | 1 |"]
    assert found(tmp_path, feature(table, [*table[:2], "  | 2 |"])) == []
    # A scope needs two scenarios.
    assert found(tmp_path, feature(["Given a repository"])) == []


def test_a_shared_when_step_is_not_reported(tmp_path):
    # Only context steps can move to a Background: a When, or an And after one, ends the run.
    assert found(tmp_path, feature(["When I run", "Then it passes"], ["When I run", "Then it fails"])) == []
    assert found(tmp_path, feature(["Given a", "When I run", "And I wait"],
                                   ["Given b", "When I run", "And I wait"])) == []
    assert found(tmp_path, feature(["* a", "Given b"], ["* a", "Given b"])) == []


def test_an_outline_step_with_a_placeholder_ends_the_shared_run(tmp_path):
    outline = ("  Scenario Outline: many\n    Given a repository\n    And the file <name>\n    When I run\n"
               "    Examples:\n      | name |\n      | a    |\n      | b    |\n")
    text = feature(["Given a repository", "And the file <name>"]) + outline
    # The outline counts as one scenario, and its step with a placeholder is not shared.
    assert found(tmp_path, text) == [
        (3, 'all 2 scenarios of "Demo" start with the same 1 step; move it to a Background')]
    # A placeholder in a scenario that is not an outline is text like any other.
    assert found(tmp_path, feature(["Given <name>"], ["Given <name>"]))[0][0] == 3
    # A single outline is not a scope, however many examples it has.
    assert found(tmp_path, "Feature: Demo\n" + outline) == []


def test_a_feature_is_reported_in_place_of_its_rules(tmp_path):
    text = ("Feature: Demo\n"
            "  Rule: one\n    Scenario: a\n      Given x\n      When y\n    Scenario: b\n      Given x\n"
            "  Rule: two\n    Scenario: c\n      Given x\n      And z\n    Scenario: d\n      Given x\n      And z\n")
    assert found(tmp_path, text) == [
        (4, 'all 4 scenarios of "Demo" start with the same 1 step; move it to a Background')]
    # Rules that share different steps are each a scope.
    split = text.replace("Given x\n      And z", "Given w\n      And z")
    assert found(tmp_path, split) == [
        (4, 'all 2 scenarios of rule "one" start with the same 1 step; move it to a Background'),
        (10, 'all 2 scenarios of rule "two" start with the same 2 steps; move them to a Background')]


def test_a_rule_with_its_own_background_is_checked_on_its_own(tmp_path):
    # A feature Background would run before the rule's, so the feature is not a scope.
    text = ("Feature: Demo\n"
            "  Rule: one\n    Background:\n      Given v\n    Scenario: a\n      Given x\n    Scenario: b\n"
            "      Given x\n"
            "  Rule: two\n    Scenario: c\n      Given x\n      When y\n    Scenario: d\n      Given x\n")
    assert found(tmp_path, text) == [
        (6, 'all 2 scenarios of rule "one" start with the same 1 step; move it to a Background'),
        (11, 'all 2 scenarios of rule "two" start with the same 1 step; move it to a Background')]


def test_gherkin_fences_in_markdown_form_one_feature_with_their_own_lines(tmp_path):
    text = ("# Spec\n\n```gherkin\nFeature: Spec\n\n  Scenario: one\n    Given a repository\n    When I run\n```\n\n"
            "Given prose outside a fence is not a step.\n\n"
            "```gherkin\n  Scenario: two\n    Given a repository\n    Then it fails\n```\n\n"
            "```python\nScenario: three\n```\n")
    assert found(tmp_path, text, "spec.md") == [
        (7, 'all 2 scenarios of "Spec" start with the same 1 step; move it to a Background')]
    # Markdown without a gherkin fence, and Gherkin that does not parse, report nothing.
    assert found(tmp_path, "# Spec\n\n```text\nGiven a\n```\n", "spec.md") == []
    assert found(tmp_path, "```gherkin\nScenario: one\n  Given a\n```\n", "spec.md") == []
    assert found(tmp_path, feature(["Given a"], ["Given a"]), "a.txt") == []


def test_check_reports_w032_in_selected_files_without_sync(tmp_path, capsys):
    (tmp_path / "ubiq.yaml").write_text('docs: ["specs/*.md", "*.feature"]\n')
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs/spec.md").write_text("```gherkin\n" + feature(["Given a"], ["Given a"]) + "```\n")
    (tmp_path / "a.feature").write_text(feature(["Given b"], ["Given b"]))
    # A file that `docs:` does not select is not read.
    (tmp_path / "other").mkdir()
    (tmp_path / "other/b.feature").write_text(feature(["Given c"], ["Given c"]))
    status, report = run(tmp_path, capsys, "check")
    assert status == 0
    assert sorted((d["file"], d["line"]) for d in errors(report, "W032")) == [("a.feature", 3),
                                                                             ("specs/spec.md", 4)]


def test_without_the_gherkin_extra_nothing_is_reported(tmp_path, monkeypatch):
    def missing():
        raise GherkinMissing("no parser")
    monkeypatch.setattr(repeated_steps, "_gherkin", missing)
    assert found(tmp_path, feature(["Given a"], ["Given a"])) == []


@pytest.mark.repo
def test_no_scenarios_in_this_repository_repeat_their_setup(capsys):
    _, report = run(ROOT, capsys, "check")
    assert errors(report, "W032") == []
