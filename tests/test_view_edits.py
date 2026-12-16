"""Step diagram-edits of plan view-sync: an arrow edited in a record map carries back to `requires`."""
import io
import re
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
import yaml

from ubiq.blocks import Block
from ubiq.cli import main
from ubiq.config import SELECTORS
from ubiq.field_edits import Cannot, Edits, Rewritten
from ubiq.record_maps import ARROWS, Edge, Node, View, diagram
from ubiq.view_edits import plan_sync, read_arrows, set_requires

ROOT = Path(__file__).resolve().parents[1]
FORK = "  a: {requires: []}\n  b: {requires: [a]}\n  c: {requires: [a]}\n"


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        status = main(list(argv))
    return status, out.getvalue(), err.getvalue()


def repository(root: Path, steps: str = FORK) -> Path:
    """A plan whose map `ubiq maps --write` generated, so its marker holds a baseline."""
    (root / "plans").mkdir()
    (root / "ubiq.yaml").write_text("glossary:\n  - {glob: 'plans/*.md', term_field: name, ns: plan}\n"
                                    "docs: ['plans/*.md']\nmaps:\n  steps: {select: plan-steps, owner: plan}\n")
    path = root / "plans/fork.md"
    path.write_text(f"---\nname: fork\nsteps:\n{steps}---\n\n# Fork\n\nIntro.\n\n"
                    "<!-- ubiq:map preset=steps -->\n<!-- /ubiq:map -->\n\nOutro.\n")
    assert run("maps", "--root", str(root), "--write")[0] == 0
    assert " base=" in path.read_text()
    return path


def requires(path: Path) -> dict[str, list[str]]:
    front = yaml.safe_load(path.read_text().split("---\n")[1])
    return {name: step.get("requires", []) for name, step in front["steps"].items()}


def edit_map(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    assert old in text, text
    path.write_text(text.replace(old, new, 1))


def test_an_added_arrow_becomes_a_requires_value_and_the_views_are_regenerated(tmp_path):
    path = repository(tmp_path)
    # Steps a, b, c are step_1, step_2, step_3; `step_2 --> step_3` says c waits on b.
    edit_map(path, "  step_1 --> step_3\n", "  step_1 --> step_3\n  step_2 --> step_3\n")
    before = path.read_text()
    status, out, err = run("sync", "--root", str(tmp_path))
    assert status == 1, out + err
    assert path.read_text() == before, "a dry run wrote"
    assert "-  c: {requires: [a]}\n+  c: {requires: [a, b]}\n" in out
    assert "c waits on a and b." in out  # the regenerated description, in the same diff
    assert run("sync", "--root", str(tmp_path), "--write")[0] == 0
    assert requires(path) == {"a": [], "b": ["a"], "c": ["a", "b"]}
    assert run("maps", "--root", str(tmp_path))[0] == 0, "the map is not regenerated"
    text = path.read_text()
    assert text.startswith("---\nname: fork\nsteps:\n  a: {requires: []}\n") and text.endswith("Outro.\n")
    status, out, _ = run("sync", "--root", str(tmp_path), "--write")
    assert status == 0 and out == ""
    assert path.read_text() == text


def test_a_removed_arrow_removes_the_requires_value(tmp_path):
    path = repository(tmp_path, "  a: {requires: []}\n  b: {requires: [a]}\n  c:\n    requires:\n      - a\n"
                                "      - b\n    priority: P2\n")
    edit_map(path, "  step_2 --> step_3\n", "")
    assert run("sync", "--root", str(tmp_path), "--write")[0] == 0
    assert requires(path)["c"] == ["a"]
    assert "  c:\n    requires:\n      - a\n    priority: P2\n" in path.read_text()


def test_a_conflict_names_both_locations_and_writes_nothing(tmp_path):
    path = repository(tmp_path)
    edit_map(path, "  step_1 --> step_2\n", "")                                # the view: b waits on nothing
    edit_map(path, "  c: {requires: [a]}\n", "  c: {requires: [a, b]}\n")    # the record: c waits on b too
    before = path.read_text()
    for argv in ((), ("--write",)):
        status, out, err = run("sync", "--root", str(tmp_path), *argv)
        assert status == 2, out + err
        assert re.search(r"plans/fork\.md:\d+: conflict: the map for plan:fork and its record plans/fork\.md "
                         r"both changed since base=\w{12}", err), err
        assert out == ""
    assert path.read_text() == before


def test_an_arrow_from_a_node_that_names_no_step_is_reported_not_invented(tmp_path):
    path = repository(tmp_path)
    edit_map(path, "  step_1 --> step_3\n", '  step_1 --> step_3\n  step_3 --> ghost["ghost"]\n')
    before = path.read_text()
    status, _, err = run("sync", "--root", str(tmp_path), "--write")
    assert status == 2
    assert "an arrow from 'ghost', which is no step of plan:fork" in err
    assert path.read_text() == before


def test_an_arrow_to_a_record_that_does_not_exist_is_reported_not_invented(tmp_path):
    path = repository(tmp_path)
    edit_map(path, "  step_1 --> step_3\n", '  step_1 --> step_3\n  other["other/x"] --> step_3\n')
    before = path.read_text()
    status, _, err = run("sync", "--root", str(tmp_path), "--write")
    assert status == 2
    assert "no single plan record named other" in err and "not adopted" in err
    assert path.read_text() == before


def test_an_arrow_that_no_field_holds_is_reported(tmp_path):
    path = repository(tmp_path)
    edit_map(path, "  step_1 --> step_3\n", '  step_1 --> step_3\n  step_1 -->|implemented by| pr_9["Pull request #35;9"]\n')
    status, _, err = run("sync", "--root", str(tmp_path), "--write")
    assert status == 2
    assert "added a implemented_by arrow from a to Pull request #9, and no field of the record holds it" in err


def test_a_layout_edit_is_not_adopted(tmp_path):
    path = repository(tmp_path)
    before = requires(path)
    edit_map(path, "  step_1 --> step_3\n", "  step_1  -->  step_3\n")
    edit_map(path, "  accTitle:", "  %% moved\n  accTitle:")
    status, out, err = run("sync", "--root", str(tmp_path), "--write")
    assert status == 0, out + err
    assert requires(path) == before
    assert "%% moved" not in path.read_text(), "the layout is regenerated from the records"


@pytest.mark.parametrize("text, step, values, expected", [
    ("---\nsteps:\n  c: {requires: [a], pr: 3}\n---\n", "c", ["a", "b"], "---\nsteps:\n  c: {requires: [a, b], pr: 3}\n---\n"),
    ("---\nsteps:\n  c:\n    requires: [a]  \n---\n", "c", [], "---\nsteps:\n  c:\n    requires: []  \n---\n"),
    ("---\nsteps:\n  c:\n    requires:\n    - a\n    x: 1\n---\n", "c", ["a", "b"],
     "---\nsteps:\n  c:\n    requires:\n    - a\n    - b\n    x: 1\n---\n"),
    ("---\nsteps:\n  c:\n    requires:\n      - a\n---\n", "c", [], "---\nsteps:\n  c:\n    requires: []\n---\n"),
    ("---\nsteps:\n  c: {pr: 3}\n---\n", "c", ["a"], None),
    ("---\nsteps:\n  b: {requires: [a]}\n---\n", "c", ["a"], None),
])
def test_requires_is_rewritten_in_place_or_not_at_all(text, step, values, expected):
    got = set_requires(text, step, values)
    assert (got.text if isinstance(got, Rewritten) else None) == expected


@pytest.mark.parametrize("text, reason", [
    ("no frontmatter", "no frontmatter"),
    ("---\nsteps:\n  b: {requires: [a]}\n---\n", "no step c under steps"),
    ("---\nsteps:\n  c: {pr: 3}\n---\n", "step c has no requires field"),
])
def test_a_requires_that_cannot_be_set_says_why(text, reason):
    assert set_requires(text, "c", ["a"]) == Cannot(reason)


def test_the_reason_a_field_edit_failed_reaches_the_caller():
    edits = Edits(fields=[("set steps.c.requires to [a]", lambda text: set_requires(text, "c", ["a"]))])
    _, failed = edits.apply("---\nsteps:\n  c: {pr: 3}\n---\n")
    assert failed == [("set steps.c.requires to [a]", "step c has no requires field")]


@pytest.mark.repo
def test_every_map_in_this_repository_reads_back_as_its_records():
    changes, problems = plan_sync(ROOT)
    assert [p.render(ROOT) for p in problems] == []
    assert [c.path for c in changes if c.old != c.new] == []


@pytest.mark.parametrize("kind", sorted(ARROWS))
def test_each_edge_kind_reads_back_as_the_fact_it_was_drawn_from(kind):
    nodes = (Node("p:one", "step", "one", "one", "n1"), Node("p:two", "step", "two", "two", "n2"))
    view = View("p", "plan", nodes, (Edge("p:one", "p:two", kind, "p"),))
    block = Block(1, {}, body=["```mermaid", *diagram(view), "```"])
    facts, problems = read_arrows(block, Path("p.md"), {node.label: node.key for node in nodes})
    assert not problems
    assert facts == {(kind, "one", "two")}


def test_a_map_is_drawn_in_its_selectors_direction():
    for selector in SELECTORS.values():
        view = View("p", selector.kind, (Node("p:one", "criterion", "one", "one", "n1", detail="met"),), ())
        assert diagram(view)[0] == f"flowchart {selector.direction}"
