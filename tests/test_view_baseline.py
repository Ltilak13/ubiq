"""Decision 0021: a view keeps the digest of the facts it last showed, so a run can tell which side changed."""
import io
import re
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from ubiq.baseline import Verdict, digest, verdict
from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
A, B, C = digest([("requires", "a", "b")]), digest([("requires", "a", "c")]), digest([])


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        status = main(list(argv))
    return status, out.getvalue(), err.getvalue()


def test_a_digest_covers_the_facts_not_their_order_or_repeats():
    facts = [("requires", "a", "b"), ("requires", "b", "c")]
    assert digest(facts) == digest(reversed(facts)) == digest([*facts, facts[0]])
    assert re.fullmatch(r"[0-9a-f]{12}", digest(facts))
    assert digest(facts) != digest(facts[:1])


@pytest.mark.parametrize("view, generated, base, expected", [
    (A, A, None, Verdict.CURRENT),    # the view shows what frontmatter generates
    (A, A, B, Verdict.CURRENT),       # both changed the same way: no conflict
    (A, B, A, Verdict.FORWARD),       # only frontmatter changed: regenerate the view
    (A, B, None, Verdict.FORWARD),    # no baseline: frontmatter wins, as before 0021
    (B, A, A, Verdict.ADOPT),         # only the view changed: adopt the edit
    (B, C, A, Verdict.CONFLICT),      # both changed and disagree: write nothing
])
def test_three_digests_decide_which_side_changed(view, generated, base, expected):
    assert verdict(view, generated, base) is expected


def plan(root: Path, steps: str, marker: str = "<!-- ubiq:map preset=steps -->") -> Path:
    (root / "plans").mkdir(exist_ok=True)
    (root / "ubiq.yaml").write_text("glossary:\n  - {glob: 'plans/*.md', term_field: name, ns: plan}\n"
                                    "docs: ['plans/*.md']\nmaps:\n  steps: {select: plan-steps, owner: plan}\n")
    path = root / "plans/fork.md"
    path.write_text(f"---\nname: fork\nsteps:\n{steps}---\n\n# Fork\n\n{marker}\n<!-- /ubiq:map -->\n")
    return path


FORK = "  a: {requires: []}\n  b: {requires: [a]}\n  c: {requires: [a]}\n"


def marker_base(path: Path) -> str | None:
    found = re.search(r"<!-- ubiq:map preset=steps(?: base=(\w+))? -->", path.read_text())
    assert found, path.read_text()
    return found[1]


def test_maps_write_records_the_digest_of_the_arrows_in_the_marker(tmp_path):
    path = plan(tmp_path, FORK)
    assert run("maps", "--root", str(tmp_path), "--write")[0] == 0
    # Each step names the step it requires: b and c each require a.
    assert marker_base(path) == digest([("requires", "b", "a"), ("requires", "c", "a")])
    # The dry run of a frontmatter change shows the new baseline beside the new arrow.
    path.write_text(path.read_text().replace("  c: {requires: [a]}\n", "  c: {requires: [a, b]}\n", 1))
    status, out, _ = run("maps", "--root", str(tmp_path))
    assert status == 1
    new = digest([("requires", "b", "a"), ("requires", "c", "a"), ("requires", "c", "b")])
    assert f"+<!-- ubiq:map preset=steps base={new} -->" in out
    assert run("maps", "--root", str(tmp_path), "--write")[0] == 0
    assert marker_base(path) == new
    assert run("maps", "--root", str(tmp_path))[0] == 0


def test_a_layout_change_that_keeps_the_arrows_keeps_the_baseline(tmp_path):
    path = plan(tmp_path, FORK)
    assert run("maps", "--root", str(tmp_path), "--write")[0] == 0
    before = marker_base(path)
    # An issue number changes a step's label, and reordering the steps changes no arrow.
    path.write_text(path.read_text().replace(FORK, "  c: {requires: [a], issue: 7}\n  b: {requires: [a]}\n"
                                                   "  a: {requires: []}\n"))
    run("maps", "--root", str(tmp_path), "--write")
    assert marker_base(path) == before


def test_a_block_without_a_baseline_is_regenerated_from_frontmatter_and_gains_one(tmp_path):
    path = plan(tmp_path, FORK)
    assert marker_base(path) is None
    assert run("maps", "--root", str(tmp_path), "--write")[0] == 0
    assert marker_base(path) is not None


def test_a_current_block_without_a_baseline_is_left_as_it_is(tmp_path):
    path = plan(tmp_path, FORK)
    run("maps", "--root", str(tmp_path), "--write")
    path.write_text(re.sub(r" base=\w+", "", path.read_text()))
    before = path.read_text()
    status, out, err = run("maps", "--root", str(tmp_path), "--write")
    assert status == 0, out + err
    assert path.read_text() == before


def test_a_baseline_that_differs_from_the_records_is_w016(tmp_path):
    path = plan(tmp_path, FORK, "<!-- ubiq:map preset=steps base=000000000000 -->")
    run("maps", "--root", str(tmp_path), "--write")
    path.write_text(re.sub(r" base=\w+", " base=000000000000", path.read_text()))
    status, out, _ = run("check", "--root", str(tmp_path))
    assert status == 0 and "W016 record map for plan:fork differs from its records" in out
    path.write_text(re.sub(r" base=\w+", " base=nothex", path.read_text()))
    _, out, _ = run("check", "--root", str(tmp_path))
    assert "W016 record map: base=nothex is not 12 hexadecimal digits" in out


@pytest.mark.repo
def test_the_decision_names_the_rule_this_module_runs():
    text = (ROOT / "docs/decisions/0021-view-baseline.md").read_text(encoding="utf-8")
    assert "name: view-baseline" in text and "`base=<digest>`" in text
    for word in ("current", "frontmatter changed", "view edited", "conflict"):
        assert f"| {word} |" in text
