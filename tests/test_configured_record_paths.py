"""The package names no directory of this repository: each path comes from `sync.records`."""
from ubiq import decisions, goal_index, plan_index
from ubiq.adoption import measure
from ubiq.build import build
from ubiq.config import load_config
from ubiq.index import Index

NO_RECORDS = "docs: ['**/*.md']\nsync:\n  repo: o/r\n  records:\n    - {glob: 'elsewhere/*.md', kind: feature}\n"


def test_no_generated_index_is_placed_in_a_folder_named_by_the_package_when_no_record_matches(tmp_path):
    (tmp_path / "ubiq.yaml").write_text(NO_RECORDS)
    index = Index(load_config(tmp_path))
    assert decisions.index_path(index) is None
    assert goal_index.index_path(index) is None
    assert plan_index.index_path(index) is None


def test_each_generated_index_sits_in_the_folder_of_the_records_that_the_globs_select(tmp_path):
    (tmp_path / "ubiq.yaml").write_text(
        "docs: ['**/*.md']\nsync:\n  repo: o/r\n  records:\n"
        "    - {glob: 'a/*.md', kind: goal}\n    - {glob: 'b/*.md', kind: decision}\n    - {glob: 'c/**/*.md', kind: plan}\n")
    for folder in ("a", "b", "c", "c/done"):
        (tmp_path / folder).mkdir(parents=True)
        (tmp_path / folder / "x.md").write_text("---\nname: x\n---\n")
    index = Index(load_config(tmp_path))
    assert goal_index.index_path(index) == tmp_path / "a/README.md"
    assert decisions.index_path(index) == tmp_path / "b/README.md"
    assert plan_index.index_path(index) == tmp_path / "c/README.md"


def test_scenario_files_are_counted_beside_the_goal_records_wherever_the_globs_put_them(tmp_path):
    (tmp_path / "ubiq.yaml").write_text(
        "docs: ['**/*.md']\nadoption: {}\nsync:\n  repo: o/r\n  records:\n    - {glob: 'specs/*-goal.md', kind: goal}\n")
    (tmp_path / "specs").mkdir()
    (tmp_path / "specs/a-goal.md").write_text(
        "---\nname: a-goal\nstatus: active\nsummary: s\n"
        "criteria: {AC1: {assessment: unassessed, support: [], gap: later}}\n---\n\n# Goal: A\n")
    (tmp_path / "specs/a-goal.feature").write_text("Feature: A\n  @AC1\n  Scenario: it works\n    Given x\n")
    report = measure(build(tmp_path))
    [row] = [row for row in report["features"] if row["feature"] == "criterion-scenarios"]
    assert row["observations"] == 1
