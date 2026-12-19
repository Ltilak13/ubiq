"""A group in `checks:` cites many tests in one file without repeating the path (decision 0042)."""
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator
from test_record_scenarios import codes, repo

from ubiq import proof
from ubiq.build import build
from ubiq.interactions import feature_facts

ROOT = Path(__file__).resolve().parents[1]
MODEL = "tla:specs/claim.tla#NoDoubleClaim"


def plan_text(checks):
    return ("---\nname: p\nstatus: active\nissue: 1\ntrunk: main\nsteps:\n"
            f"  a:\n    issue: 6\n    requires: []\n    checks:\n{checks}---\n")


def suite(root):
    (root / "tests").mkdir()
    (root / "tests/test_demo.py").write_text(
        "def test_one():\n    pass\n\n\ndef test_two():\n    pass\n\n\n"
        "class TestGroup:\n    def test_inside(self):\n        pass\n")
    (root / "tests/test_more.py").write_text("def test_three():\n    pass\n")


def test_a_group_stands_for_the_node_ids_of_its_names_in_place():
    spec = {"checks": ["tests/a.py::test_first",
                       {"tests/b.py": ["test_one", "TestGroup::test_inside"]},
                       MODEL]}
    assert proof.cited(spec) == ("tests/a.py::test_first", "tests/b.py::test_one",
                                 "tests/b.py::TestGroup::test_inside", MODEL)


def test_a_grouped_citation_of_tests_that_exist_passes(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=plan_text(
        "      - tests/test_demo.py:\n          - test_one\n          - TestGroup::test_inside\n"
        "      - tests/test_more.py:\n          - test_three\n"))
    assert codes(tmp_path, capsys, "E020") == []


def test_a_grouped_citation_of_a_missing_test_is_e020_at_the_line_of_its_name(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=plan_text(
        "      - tests/test_demo.py:\n          - test_one\n          - test_gone\n"))
    [(name, message)] = codes(tmp_path, capsys, "E020")
    assert name == "p.md" and "step a cites tests/test_demo.py::test_gone" in message
    # The name sits on line 13 of the plan, under its group key on line 11.
    assert message.endswith("p.md:13")


def test_a_group_whose_key_is_not_a_test_file_is_e020(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=plan_text("      - tests/test_demo: [test_one]\n"))
    [(_, message)] = codes(tmp_path, capsys, "E020")
    assert "cites tests/test_demo::test_one, which is not a pytest node id" in message


def test_a_node_id_written_as_a_string_is_e020_with_the_group_to_write(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=plan_text(
        "      - tests/test_more.py:\n          - test_three\n      - tests/test_demo.py::TestGroup::test_inside\n"))
    [(_, message)] = codes(tmp_path, capsys, "E020")
    assert message == ("step a cites tests/test_demo.py::TestGroup::test_inside as a string; cite a test in "
                       "the group of its file, `tests/test_demo.py:` with `- TestGroup::test_inside` under it; "
                       "update `checks:` in plans/p.md:13")


def test_a_test_file_in_two_entries_of_checks_is_e020_at_the_repeat(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=plan_text(
        "      - tests/test_demo.py: [test_one]\n      - tests/test_more.py: [test_three]\n"
        "      - tests/test_demo.py:\n          - test_two\n"))
    [(_, message)] = codes(tmp_path, capsys, "E020")
    assert "step a cites tests/test_demo.py in more than one entry" in message
    assert message.endswith("p.md:13")


def test_a_test_file_in_two_groups_is_e020_once_per_repeat(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=plan_text(
        "      - tests/test_demo.py: [test_one]\n      - tests/test_demo.py:\n          - test_two\n"
        "      - tests/test_demo.py: [TestGroup::test_inside]\n"))
    lines = [message.rsplit(":", 1)[1] for _, message in codes(tmp_path, capsys, "E020")]
    assert lines == ["12", "14"]


def test_the_same_test_file_in_two_records_is_not_a_repeat(tmp_path, capsys):
    suite(tmp_path)
    second = "  b:\n    issue: 7\n    requires: []\n    checks:\n      - tests/test_demo.py: [test_two]\n"
    repo(tmp_path, plan_text=plan_text("      - tests/test_demo.py: [test_one]\n" + second))
    assert codes(tmp_path, capsys, "E020") == []


def test_a_feature_record_reads_the_node_ids_of_its_groups(tmp_path):
    suite(tmp_path)
    repo(tmp_path, feature_record="checks:\n  - tests/test_demo.py: [test_one, test_two]\n")
    built = build(tmp_path)
    [facts] = feature_facts(built.glossary, built.index).values()
    assert facts.checks == ("tests/test_demo.py::test_one", "tests/test_demo.py::test_two")


# -- the schema ------------------------------------------------------------------------

def checks_validator():
    schema = yaml.safe_load((ROOT / ".ubiq/schemas/tracking.yaml").read_text(encoding="utf-8"))
    return Draft202012Validator(schema["properties"]["checks"])


@pytest.mark.parametrize("checks", [
    [{"tests/test_demo.py": ["test_one", "TestGroup::test_inside"]}],
    [{"tests/test_demo.py": ["test_one"]}, {"tests/test_other.py": ["test_two"]}, MODEL],
])
def test_the_schema_accepts_a_group_beside_strings(checks):
    assert checks_validator().is_valid(checks)


@pytest.mark.parametrize("checks", [
    ["tests/test_demo.py::test_one"],
    [{"tests/test_more.py": ["test_three"]}, "tests/test_demo.py::TestGroup::test_inside", MODEL],
])
def test_the_schema_rejects_a_node_id_written_as_a_string(checks):
    assert not checks_validator().is_valid(checks)


@pytest.mark.parametrize("checks", [
    [{"tests/test_demo.py": []}],
    [{"tests/test_demo.py": "test_one"}],
    [{"tests/test_demo.py": ["test_one", "test_one"]}],
    [{"tests/test_demo.py": ["tests/test_demo.py::test_one"]}],
    [{"tests/test_demo.py": ["test one"]}],
    [{"tests/a.py": ["test_one"], "tests/b.py": ["test_two"]}],
    [{"tla:specs/claim.tla": ["NoDoubleClaim"]}],
    [{}],
])
def test_the_schema_rejects_a_malformed_group(checks):
    assert not checks_validator().is_valid(checks)


@pytest.mark.parametrize("group", ["tests/test_demo.py: test_two", "tests/test_demo.py:",
                                   "tests/test_demo.py::TestGroup: [test_inside]"])
def test_a_malformed_group_is_e020_without_a_schema(tmp_path, capsys, group):
    suite(tmp_path)
    repo(tmp_path, plan_text=plan_text(f"      - {group}\n      - tests/test_more.py:\n          - test_three\n"))
    [(_, message)] = codes(tmp_path, capsys, "E020")
    assert "step a has a group that is not one test file with a list of test names" in message
    assert message.endswith("p.md:11")


def test_e020_names_the_line_of_the_citation_not_a_longer_name_that_contains_it(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=plan_text(
        "      - tests/test_demo.py:\n          - test_gone_too\n      - tests/test_more.py:\n          - test_gone\n"))
    lines = sorted(message.rsplit(":", 1)[1] for _, message in codes(tmp_path, capsys, "E020"))
    assert lines == ["12", "14"]


def test_a_test_cited_twice_is_reported_at_the_repeat(tmp_path, capsys):
    suite(tmp_path)
    repo(tmp_path, plan_text=plan_text(
        "      - tests/test_demo.py:\n          - test_one\n          - test_two\n          - test_one\n"))
    [(_, message)] = codes(tmp_path, capsys, "E020")
    assert "twice" in message and message.endswith("p.md:14")
