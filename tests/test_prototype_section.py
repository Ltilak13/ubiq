"""A proposed decision's pull request lists its prototype: the layers above it, their steps, and the top's CI."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import prototype_section

PLAN = """---
name: queue
status: active
issue: 1
steps:
  decide:
    requires: []
    pr: 663
  gate:
    requires: [decide]
    pr: 666
  docs:
    requires: [gate]
    pr: [671]
---
"""


def pull(number, sha="0123456789abcdef", state="open"):
    return {"number": number, "state": state, "head": {"ref": f"b{number}", "sha": sha}}


STACKS = [{"number": 665, "pull_requests": [pull(662), pull(663), pull(666), pull(670, state="closed"),
                                            pull(671, sha="abcdef1234567")]}]
RUNS = {"total_count": 4, "check_runs": [
    {"id": 1, "name": "quality", "status": "completed", "conclusion": "failure"},
    {"id": 2, "name": "quality", "status": "completed", "conclusion": "success"},
    {"id": 3, "name": "decision-gate", "status": "completed", "conclusion": "success"},
    {"id": 4, "name": "coverage", "status": "in_progress", "conclusion": None}]}


class Api:
    def __init__(self, body):
        self.body, self.calls, self.written = body, [], None
        self.top_sha = "abcdef1234567"

    def __call__(self, path, method="GET", data=None):
        self.calls.append((method, path))
        if method == "PATCH":
            self.written = data["body"]
            return {}
        if "/stacks?" in path:
            return STACKS
        if "/check-runs" in path:
            return RUNS
        if path.endswith("/pulls/671"):
            return {"number": 671, "head": {"sha": self.top_sha}}
        return {"number": 663, "body": self.body}


def plans(tmp_path):
    (tmp_path / "docs/plans").mkdir(parents=True)
    (tmp_path / "docs/plans/queue.md").write_text(PLAN)
    return tmp_path


def test_the_section_lists_each_open_layer_above_the_decision_with_its_step_and_the_tops_ci(tmp_path):
    section = prototype_section.run(plans(tmp_path), Api(""), "o/r", 663, write=False)
    assert section.startswith(prototype_section.START) and section.endswith(prototype_section.END)
    assert "| 1 | #666 | `queue/gate` |" in section and "| 2 | #671 | `queue/docs` |" in section
    assert "#662" not in section and "#670" not in section, "layers below and closed layers are not the prototype"
    assert "No layer is accepted on its own" in section
    ci = section.split("CI on the top, ", 1)[1]
    assert ci.startswith("#671 at `abcdef1`: 2 passed; "
                         "1 pending: `coverage`.")


def test_writing_replaces_only_the_section_and_reads_the_api_four_times(tmp_path):
    root = plans(tmp_path)
    api = Api("Why this decision.\n")
    first = prototype_section.run(root, api, "o/r", 663, write=True)
    assert api.written == f"Why this decision.\n\n{first}\n"
    assert [method for method, _ in api.calls] == ["GET", "GET", "GET", "GET", "PATCH"]
    again = Api(api.written.replace("Why this decision.", "Why, amended."))
    prototype_section.run(root, again, "o/r", 663, write=True)
    assert again.written is None, "an unchanged section is not written again"
    stale = Api(api.written.replace("2 passed", "9 passed"))
    prototype_section.run(root, stale, "o/r", 663, write=True)
    assert stale.written == api.written


def test_a_dry_run_reads_and_writes_nothing_but_the_stack_and_the_checks(tmp_path):
    api = Api("")
    prototype_section.run(plans(tmp_path), api, "o/r", 663, write=False)
    assert api.calls == [("GET", "repos/o/r/stacks?pull_request=663"),
                         ("GET", "repos/o/r/pulls/671"),
                         ("GET", "repos/o/r/commits/abcdef1234567/check-runs?per_page=100&page=1")]


def test_a_decision_with_nothing_stacked_on_it_says_so(tmp_path):
    stacks = [{"number": 1, "pull_requests": [pull(663)]}]
    section = prototype_section.render(663, prototype_section.layers_above(stacks, 663), {}, [])
    assert "No pull request is stacked on this decision yet." in section


def test_the_gate_is_counted_with_the_passes_and_nothing_is_expected_to_fail():
    """decision-gate passes on a prototype layer, so the section has no label for an expected failure."""
    assert prototype_section.ci_result(RUNS["check_runs"]).startswith("2 passed; ")
    assert "expected" not in prototype_section.ci_result(RUNS["check_runs"])
    failed = [{"id": 1, "name": "decision-gate", "status": "completed", "conclusion": "failure"}]
    assert prototype_section.ci_result(failed) == "0 passed; 1 failed: `decision-gate`"


def run_of(id, name, conclusion, status="completed"):
    return {"id": id, "name": name, "status": status, "conclusion": conclusion}


def test_cancelled_skipped_and_neutral_runs_are_not_failures():
    runs = [run_of(1, "a", "cancelled"), run_of(2, "b", "skipped"), run_of(3, "c", "neutral"),
            run_of(4, "d", "success")]
    result = prototype_section.ci_result(runs)
    assert "failed" not in result
    assert result == "1 passed; 3 not run: `a`, `b`, `c`"


def test_a_check_with_several_runs_uses_the_latest_and_a_cancelled_rerun_never_hides_a_finished_one():
    runs = [run_of(1, "quality", "failure"), run_of(2, "quality", "success")]
    assert prototype_section.ci_result(runs) == "1 passed"
    runs = [run_of(1, "quality", "success"), run_of(2, "quality", "cancelled")]
    assert prototype_section.ci_result(runs) == "1 passed"
    runs = [run_of(1, "quality", "cancelled"), run_of(2, "quality", "failure")]
    assert prototype_section.ci_result(runs) == "0 passed; 1 failed: `quality`"


def test_the_top_is_reported_at_its_current_head_not_the_stack_apis_stale_one(tmp_path):
    api = Api("")
    api.top_sha = "fedcba9876543"
    section = prototype_section.run(plans(tmp_path), api, "o/r", 663, write=False)
    assert "#671 at `fedcba9`" in section
    assert ("GET", "repos/o/r/commits/fedcba9876543/check-runs?per_page=100&page=1") in api.calls
