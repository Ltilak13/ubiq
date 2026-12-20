"""scripts/group_checks.py keeps every `checks:` list of this repository in block groups."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from ubiq.proof import cited

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/group_checks.py"

CANONICAL = """\
---
name: demo
steps:
  first:
    requires: []
    checks:
      - tests/test_sync.py:
          - test_a
          - test_b
      - tests/test_kinds.py:
          - TestKind::test_c
      - tla:specs/claim.tla#NoDoubleClaim
---

# Demo

    checks:
      - tests/test_sync.py::test_in_prose_is_not_a_record
"""


def _script():
    spec = importlib.util.spec_from_file_location("group_checks", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _record(checks: str) -> str:
    return f"---\nname: demo\nsteps:\n  first:\n    requires: []\n    checks:\n{checks}    pr: 7\n---\n\n# Demo\n"


def _cited(text: str) -> list[str]:
    data = yaml.safe_load(text.split("---\n")[1])
    return list(cited(data["steps"]["first"]))


def _by_file(nodes: list[str]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for node in nodes:
        found.setdefault(node.split("::", 1)[0] if "::" in node else node, []).append(node)
    return found


FLOW = "      - tests/test_sync.py: [test_a, test_b]\n      - tla:specs/claim.tla#NoDoubleClaim\n"
STRING = ("      - tests/test_sync.py:\n          - test_a\n      - tla:specs/claim.tla#NoDoubleClaim\n"
          "      - tests/test_kinds.py::test_c\n")
SPLIT = ("      - tests/test_sync.py:\n          - test_a\n      - tests/test_kinds.py:\n          - test_c\n"
         "      - tests/test_sync.py:\n          - test_b\n")


def test_a_canonical_record_has_no_problems():
    assert _script().problems(CANONICAL) == []


def test_a_group_written_as_a_flow_list_is_reported_at_its_line():
    assert _script().problems(_record(FLOW)) == [
        (7, "the group of tests/test_sync.py is a flow list; write one test name per line")]


def test_a_test_written_as_a_node_id_string_is_reported_at_its_line():
    assert _script().problems(_record(STRING)) == [
        (10, "tests/test_kinds.py::test_c is a string; cite it in the group of tests/test_kinds.py")]


def test_a_test_file_in_two_entries_is_reported_at_the_repeat():
    assert _script().problems(_record(SPLIT)) == [
        (11, "tests/test_sync.py is in more than one entry; put its tests in the group at line 7")]


def test_a_checks_list_written_as_a_flow_list_is_reported_at_its_key():
    text = "---\nname: demo\nchecks: [tla:specs/claim.tla#NoDoubleClaim]\n---\n"
    assert _script().problems(text) == [(3, "checks is a flow list; write one entry per line")]


@pytest.mark.parametrize("checks", [FLOW, STRING, SPLIT])
def test_write_makes_each_case_canonical_and_touches_nothing_else(checks):
    script = _script()
    before = _record(checks)
    after = script.regroup(before)
    assert script.problems(after) == []
    head, tail = before.split("    checks:\n")[0], before.split("    pr: 7\n")[1]
    assert after.startswith(head + "    checks:\n") and after.endswith("    pr: 7\n" + tail)
    checks_block = after.split("    checks:\n")[1].split("    pr: 7\n")[0]
    assert "[" not in checks_block and checks_block.count("tests/test_sync.py") == 1


def test_write_groups_by_file_in_order_of_first_appearance():
    after = _script().regroup(_record(SPLIT))
    assert after == _record("      - tests/test_sync.py:\n          - test_a\n          - test_b\n"
                            "      - tests/test_kinds.py:\n          - test_c\n")


@pytest.mark.parametrize("checks", [FLOW, STRING, SPLIT])
def test_write_keeps_every_cited_node_id_and_its_order_within_its_file(checks):
    before = _record(checks)
    after = _script().regroup(before)
    assert sorted(_cited(after)) == sorted(_cited(before))
    assert _by_file(_cited(after)) == _by_file(_cited(before))


def test_write_keeps_formal_citations_as_strings_in_place():
    after = _script().regroup(_record(STRING))
    assert after == _record("      - tests/test_sync.py:\n          - test_a\n"
                            "      - tla:specs/claim.tla#NoDoubleClaim\n"
                            "      - tests/test_kinds.py:\n          - test_c\n")


def test_write_is_idempotent_and_leaves_a_canonical_file_alone():
    script = _script()
    once = script.regroup(_record(SPLIT + FLOW + STRING.replace("test_a", "test_d")))
    assert script.regroup(once) == once
    assert script.regroup(CANONICAL) == CANONICAL


def test_write_leaves_a_list_with_a_comment_to_a_person():
    script = _script()
    text = _record("      # the sync tests\n" + SPLIT)
    assert script.regroup(text) == text
    assert script.problems(text)[-1] == (
        6, "checks has a comment, so --write leaves it; regroup it by hand")


def test_main_checks_and_writes_the_tracked_records_of_a_repository(tmp_path, capsys):
    script = _script()
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/plan.md").write_text(_record(SPLIT))
    (tmp_path / "docs/ok.md").write_text(CANONICAL)
    (tmp_path / "untracked.md").write_text(_record(FLOW))
    subprocess.run(["git", "-C", str(tmp_path), "add", "docs"], check=True)

    assert script.main(["--check"], tmp_path) == 1
    assert capsys.readouterr().out.splitlines() == [
        "docs/plan.md:11: tests/test_sync.py is in more than one entry; put its tests in the group at line 7",
        "1 checks list is not in block groups; run scripts/group_checks.py --write"]
    assert script.main(["--write"], tmp_path) == 0
    assert capsys.readouterr().out.splitlines() == ["docs/plan.md: regrouped"]
    assert script.main(["--check"], tmp_path) == 0
    assert (tmp_path / "docs/ok.md").read_text() == CANONICAL
    assert (tmp_path / "untracked.md").read_text() == _record(FLOW)


@pytest.mark.repo
def test_every_checks_list_of_this_repository_is_in_block_groups():
    result = subprocess.run([sys.executable, str(SCRIPT), "--check"], cwd=ROOT,
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.repo
def test_ci_and_agents_md_run_the_check():
    command = "scripts/group_checks.py --check"
    assert command in (ROOT / ".github/workflows/ci.yml").read_text()
    assert command in (ROOT / "AGENTS.md").read_text()
