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

    def __call__(self, path, method="GET", data=None):
        self.calls.append((method, path))
        if method == "PATCH":
            self.written = data["body"]
            return {}
        if "/stacks?" in path:
            return STACKS
        if "/check-runs" in path:
            return RUNS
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
    assert [method for method, _ in api.calls] == ["GET", "GET", "GET", "PATCH"]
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
