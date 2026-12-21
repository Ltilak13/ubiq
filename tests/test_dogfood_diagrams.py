"""The pilot record maps stay in sync with their source records (`ubiq maps`, W016)."""

import io
import re
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
import yaml

from ubiq import record_maps
from ubiq.cli import main
from ubiq.config import load_config
from ubiq.index import Index

ROOT = Path(__file__).resolve().parents[1]
ISSUES = "https://github.com/o/r/issues"


def maps(root, *args):
    """Run `ubiq maps` on `root`: its exit status, stdout and stderr."""
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        status = main(["maps", "--root", str(root), *args])
    return status, out.getvalue(), err.getvalue()


@pytest.mark.repo
def test_dogfood_diagrams_match_records():
    status, out, err = maps(ROOT)
    assert status == 0, out + err
    # Decision 0018: every view the presets select has a current map in its owner's file.
    assert out.count(", current)") >= 2, out
    assert "prospective" not in out and "stale" not in out, out


def _copy_pilot(root, tmp_path):
    """A temporary copy of what the generator reads: config, records and cited files."""
    from shutil import copyfile, copytree

    for name in _all_cited_paths(root):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        copyfile(root / name, tmp_path / name)
    for name in ("docs/plans", "docs/goals", "src/ubiq/features"):
        copytree(root / name, tmp_path / name)
    # The record rules and presets of this repository's ubiq.yaml, without the checks of
    # files that the copy leaves out.
    config = yaml.safe_load((root / "ubiq.yaml").read_text(encoding="utf-8"))
    rules = [rule for rule in config["glossary"] if isinstance(rule, dict) and rule.get("ns") in ("plan", "goal", "feature")]
    (tmp_path / "ubiq.yaml").write_text(yaml.safe_dump({
        "glossary": rules, "docs": ["docs/**/*.md"], "maps": config["maps"],
        "sync": {"repo": config["sync"]["repo"], "records": config["sync"]["records"]}}), encoding="utf-8")


STALE_PREREQUISITES = ("requires: [frontmatter-tracking/mermaid-blocks, cli-spec-slice]", "requires: [cli-spec-slice]")


def replace_once(text, old, new):
    """`text` with its one `old` line changed to `new`; a plan that no longer has the line fails the test."""
    assert text.count(old) == 1, f"expected exactly one {old!r} in the copied plan"
    return text.replace(old, new)


@pytest.mark.repo
def test_dependency_change_requires_regeneration(tmp_path):
    _copy_pilot(ROOT, tmp_path)
    plan = tmp_path / "docs/plans/no-code-dogfood.md"
    text = plan.read_text()
    plan.write_text(replace_once(text, *STALE_PREREQUISITES))
    status, out, err = maps(tmp_path)
    assert status == 1, out + err
    assert "+++ b/docs/plans/no-code-dogfood.md" in out
    assert maps(tmp_path, "--write")[0] == 0
    assert maps(tmp_path)[0] == 0


def _cited_paths(root):
    from ubiq.schemas import load_data

    goal = load_data(root / "docs/goals/no-code-spec-goal.md", frontmatter=True)
    return sorted({s["check"]["path"] for s in goal["criteria"]["AC6"]["support"]})


def _all_cited_paths(root):
    """Every check path a goal criterion cites, so each goal's evidence map resolves."""
    from ubiq.schemas import load_data

    paths = set()
    for goal in sorted((root / "docs/goals").glob("*-goal.md")):
        data = load_data(goal, frontmatter=True) or {}
        for criterion in (data.get("criteria") or {}).values():
            for support in criterion.get("support") or []:
                if "check" in support:
                    paths.add(support["check"]["path"])
    return sorted(paths)


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_anchor_line_is_one_based_and_missing_anchor_names_path_and_anchor(tmp_path):
    import pytest

    generator = record_maps
    _write(tmp_path / "tests/test_x.py", "import os\n\ndef test_x():\n    pass\n")
    assert generator.anchor_line("tests/test_x.py", "def test_x(", Index(load_config(tmp_path))) == 3
    with pytest.raises(ValueError, match=r"tests/test_x\.py.*def test_gone\("):
        generator.anchor_line("tests/test_x.py", "def test_gone(", Index(load_config(tmp_path)))


def _glossary(root, **records):
    from ubiq.records import Glossary, Term

    glossary = Glossary(index=Index(load_config(root)))
    for key, path in records.items():
        ns, _, name = key.partition("__")
        glossary.add(Term(term=name.replace("_", " "), ns=ns, file=root / path))
    return glossary


def test_goal_check_targets_link_to_the_anchor_line(tmp_path):
    generator = record_maps
    _write(tmp_path / "tests/test_x.py", "\n\n\ndef test_x():\n    pass\n")
    check = {"path": "tests/test_x.py", "anchor": "def test_x("}
    goal = {"name": "g", "criteria": {"AC9": {"assessment": "met", "issue": 7, "support": [
        {"feature": "f", "check": check},
    ]}}}
    glossary = _glossary(tmp_path, feature__f="docs/elsewhere/f.md")
    doc = tmp_path / "docs/goals/g.md"
    view = generator.select_goal(goal, "AC9", glossary, doc, "feature", issues=ISSUES, index=Index(load_config(tmp_path)))
    targets = {t.alias: t for t in generator.targets(view)}
    assert targets["issue_7"].target == f"{ISSUES}/7"
    assert targets["feature_1"].target == "../elsewhere/f.md"
    assert targets["check_1"].target == "../../tests/test_x.py#L4"
    assert targets["check_1"].label == "tests/test_x.py#def test_x("
    assert "AC9 (met)" in "\n".join(generator.diagram(view))


def test_plan_targets_give_each_prerequisite_node_its_own_plan_link(tmp_path):
    generator = record_maps
    plan = {"name": "p", "steps": {
        "b": {"issue": 2, "requires": ["a", "other/x", "other/y"]},
        "a": {"requires": []},
    }}
    glossary = _glossary(tmp_path, plan__other="docs/plans/moved/other.md")
    _write(tmp_path / "docs/plans/moved/other.md", "---\nsteps:\n  x: {requires: []}\n  y: {requires: []}\n---\n")
    doc = tmp_path / "docs/plans/p.md"
    assert [(t.label, t.target) for t in generator.targets(generator.select_plan(plan, glossary, doc, "plan", ISSUES, index=Index(load_config(tmp_path))))] == [
        ("other/x", "moved/other.md"), ("other/y", "moved/other.md"), ("b (#2)", f"{ISSUES}/2"),
    ]


def test_unknown_record_is_an_error_naming_it(tmp_path):
    import pytest

    generator = record_maps
    plan = {"name": "p", "steps": {"b": {"requires": ["gone/x"]}}}
    with pytest.raises(ValueError, match="plan record named gone"):
        generator.select_plan(plan, _glossary(tmp_path), tmp_path / "docs/p.md", "plan", index=Index(load_config(tmp_path)))


@pytest.mark.repo
def test_renaming_a_feature_record_updates_the_link_without_a_script_edit(tmp_path):
    _copy_pilot(ROOT, tmp_path)
    assert maps(tmp_path, "--write")[0] == 0
    goal = tmp_path / "docs/goals/no-code-spec-goal.md"
    assert "(../../src/ubiq/features/feature-planning.md)" in goal.read_text(encoding="utf-8")
    moved = tmp_path / "src/ubiq/features/renamed/planning-feature.md"
    moved.parent.mkdir()
    (tmp_path / "src/ubiq/features/feature-planning.md").rename(moved)
    (tmp_path / "ubiq.yaml").write_text(
        (tmp_path / "ubiq.yaml").read_text(encoding="utf-8").replace(
            "src/ubiq/features/*.md", "src/ubiq/features/**/*.md"), encoding="utf-8")
    status, out, err = maps(tmp_path)
    assert status == 1, out + err
    assert maps(tmp_path, "--write")[0] == 0
    text = goal.read_text(encoding="utf-8")
    assert "(../../src/ubiq/features/renamed/planning-feature.md)" in text
    assert 'click feature_1 "../../src/ubiq/features/renamed/planning-feature.md"' in text
    assert maps(tmp_path)[0] == 0


@pytest.mark.repo
def test_empty_selection_is_reported_and_writes_no_diagram(tmp_path):
    _copy_pilot(ROOT, tmp_path)
    goal = tmp_path / "docs/goals/no-code-spec-goal.md"
    before = goal.read_text(encoding="utf-8")
    _, front, body = before.split("---\n", 2)
    data = yaml.safe_load(front)
    data["criteria"]["AC6"].update(support=[])
    del data["criteria"]["AC6"]["issues"]
    emptied = f"---\n{yaml.safe_dump(data)}---\n{body}"
    assert emptied != before
    goal.write_text(emptied, encoding="utf-8")
    status, _, err = maps(tmp_path, "--write")
    assert status == 1
    assert "nothing selected" in err and "AC6" in err
    assert goal.read_text(encoding="utf-8") == emptied
    w016 = [d for d in _check(tmp_path) if d["code"] == "W016"]
    assert [d["file"] for d in w016] == ["docs/goals/no-code-spec-goal.md"]
    assert "nothing selected" in w016[0]["message"]


def _check(root):
    import json

    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        main(["check", "--json", "--root", str(root)])
    return json.loads(out.getvalue())["diagnostics"]


def test_a_plan_with_no_prerequisites_is_reported_empty_and_not_generated(tmp_path):
    _write(tmp_path / "ubiq.yaml", "glossary:\n  - {glob: 'plans/*.md', term_field: name, ns: plan}\n"
           "maps:\n  steps: {select: plan-steps, owner: plan}\n")
    _write(tmp_path / "plans/flat.md", "---\nname: flat\nsteps:\n  a: {requires: []}\n  b: {requires: []}\n---\n")
    _write(tmp_path / "plans/chain.md", "---\nname: chain\nsteps:\n  a: {requires: []}\n  b: {requires: [a]}\n"
           "  c: {requires: [a, b]}\n---\n")
    status, out, _ = maps(tmp_path)
    assert status == 0
    assert "steps plan:flat: nothing selected; not generated" in out
    assert "steps plan:chain: Which chain steps wait on which? -> plans/chain.md" in out
    assert "prospective" in out


def test_a_single_link_or_a_flat_list_of_steps_stays_a_list(tmp_path):
    # Decision 0006: a single link or a flat list stays a link or a table. A step that
    # branches, or a chain of three steps, makes the order easier to read as a map (#218).
    _write(tmp_path / "ubiq.yaml", "glossary:\n  - {glob: 'plans/*.md', term_field: name, ns: plan}\n"
           "maps:\n  steps: {select: plan-steps, owner: plan}\n")
    _write(tmp_path / "plans/link.md", "---\nname: link\nsteps:\n  a: {requires: []}\n  b: {requires: [a]}\n"
           "  c: {requires: [], pr: 9}\n---\n")
    _write(tmp_path / "plans/line.md", "---\nname: line\nsteps:\n  a: {requires: []}\n  b: {requires: [a]}\n"
           "  c: {requires: [b]}\n---\n")
    _write(tmp_path / "plans/join.md", "---\nname: join\nsteps:\n  a: {requires: []}\n  b: {requires: []}\n"
           "  c: {requires: [a, b]}\n---\n")
    _write(tmp_path / "plans/fork.md", "---\nname: fork\nsteps:\n  a: {requires: []}\n  b: {requires: [a]}\n"
           "  c: {requires: [a]}\n---\n")
    status, out, _ = maps(tmp_path)
    assert status == 0
    assert "steps plan:link: nothing selected; not generated" in out
    assert "steps plan:line: Which line steps wait on which?" in out
    assert "steps plan:join: Which join steps wait on which?" in out
    assert "steps plan:fork: Which fork steps wait on which?" in out


def test_a_preset_without_the_chain_edge_kinds_still_selects_its_views(tmp_path):
    # Eligibility comes from the whole selection, not from the edges a preset draws.
    _write(tmp_path / "ubiq.yaml", "glossary:\n  - {glob: 'plans/*.md', term_field: name, ns: plan}\n"
           "maps:\n  steps: {select: plan-steps, owner: plan, edges: [implemented_by]}\n")
    _write(tmp_path / "plans/fork.md", "---\nname: fork\nsteps:\n  a: {requires: [], pr: 4}\n"
           "  b: {requires: [a]}\n  c: {requires: [b]}\n  d: {requires: [b]}\n---\n")
    status, out, err = maps(tmp_path)
    assert status == 0, err
    assert "steps plan:fork: Which fork steps wait on which? -> plans/fork.md" in out
    assert "nothing selected" not in out + err


def test_a_criterion_needs_a_feature_that_cites_a_check(tmp_path):
    from ubiq.record_maps import SELECTORS, scoped, select_goal, worth_a_map

    check = {"path": "tests/test_x.py", "anchor": "def test_x("}
    _write(tmp_path / check["path"], "def test_x():\n    pass\n")
    goal = {"name": "g", "criteria": {"AC1": {"issue": 3, "support": [{"feature": "f", "check": check}]}}}
    view = select_goal(goal, "AC1", _glossary(tmp_path, feature__f="f.md"), tmp_path / "g.md", "feature", index=Index(load_config(tmp_path)))
    selector = SELECTORS["criterion-support"]
    assert worth_a_map(view, selector)
    assert not worth_a_map(scoped(view, ("part_of", "tracked_by", "supported_by")), selector)


def test_a_plan_map_draws_the_implementing_pull_requests(tmp_path):
    plan = {"name": "p", "steps": {
        "a": {"requires": [], "pr": 5},
        "b": {"requires": ["a"], "pr": [6, 5]},
        "c": {"requires": []},
    }}
    pulls = "https://github.com/o/r/pull"
    view = record_maps.select_plan(plan, _glossary(tmp_path), tmp_path / "p.md", "plan", ISSUES, pulls, index=Index(load_config(tmp_path)))
    assert [(n.label, n.target) for n in view.nodes if n.kind == "pr"] == [
        ("Pull request #5", f"{pulls}/5"), ("Pull request #6", f"{pulls}/6")]
    lines = record_maps.diagram(view)
    assert "  step_1 -->|implemented by| pr_5" in lines
    assert "  step_2 -->|implemented by| pr_6" in lines
    assert "  step_2 -->|implemented by| pr_5" in lines
    assert "    Implemented by pull requests: a (#5), b (#6) and b (#5)." in lines
    _assert_links_match_diagram("\n".join(lines + record_maps.links(view)))
    # A preset that leaves out implemented_by draws no pull request.
    assert not [n for n in record_maps.scoped(view, ("requires",)).nodes if n.kind == "pr"]


def _diagram_nodes(text):
    return {m[1]: re.sub(r"#(\d+);", lambda n: chr(int(n[1])), m[2])
            for m in re.finditer(r'^  (\w+)\["(.*)"\]$', text, re.MULTILINE)}


def _link_targets(text):
    return sorted((m[1].replace("\\[", "[").replace("\\]", "]"), m[2])
                  for m in re.finditer(r"^- \[(.*)\]\((.*)\)$", text, re.MULTILINE))


def _assert_links_match_diagram(block):
    nodes = _diagram_nodes(block)
    clicks = sorted((nodes[m[1]], m[2]) for m in re.finditer(r'^  click (\w+) "(.*)"$', block, re.MULTILINE))
    assert clicks == _link_targets(block)


@pytest.mark.repo
def test_pilot_map_links_are_the_diagram_click_targets():
    names = sorted(str(p.relative_to(ROOT)) for d in ("docs/plans", "docs/goals") for p in (ROOT / d).rglob("*.md"))
    blocks = [b for name in names for b in record_maps.MAP.parse((ROOT / name).read_text(encoding="utf-8"))]
    assert len(blocks) >= 2
    for block in blocks:
        _assert_links_match_diagram("\n".join(block.body))


def test_diverging_links_are_detected():
    import pytest

    block = '```mermaid\nflowchart LR\n  a["A"]\n  click a "x.md"\n```\n\n- [A](y.md)\n'
    with pytest.raises(AssertionError):
        _assert_links_match_diagram(block)


@pytest.mark.repo
def test_moving_a_cited_test_makes_the_diagram_stale_until_regenerated(tmp_path):
    _copy_pilot(ROOT, tmp_path)
    assert maps(tmp_path)[0] == 0
    cited = tmp_path / _cited_paths(ROOT)[0]
    cited.write_text("# moved\n" + cited.read_text(encoding="utf-8"), encoding="utf-8")
    status, out, err = maps(tmp_path)
    assert status == 1, out + err
    assert "+++ b/docs/goals/no-code-spec-goal.md" in out
    assert maps(tmp_path, "--write")[0] == 0
    assert maps(tmp_path)[0] == 0


@pytest.mark.repo
def test_missing_anchor_fails_generation_with_path_and_anchor(tmp_path):
    _copy_pilot(ROOT, tmp_path)
    cited = _cited_paths(ROOT)[0]
    (tmp_path / cited).write_text("", encoding="utf-8")
    status, _, err = maps(tmp_path)
    assert status != 0
    assert cited in err and "def test_" in err


def test_plan_description_states_the_dependencies_the_arrows_draw(tmp_path):
    generator = record_maps
    plan = {"name": "p", "steps": {
        "a": {"requires": []},
        "b": {"requires": ["other/x"]},
        "c": {"requires": ["a", "b"]},
    }}
    glossary = _glossary(tmp_path, plan__other="other.md")
    _write(tmp_path / "other.md", "---\nsteps:\n  x: {requires: []}\n---\n")
    lines = generator.diagram(generator.select_plan(plan, glossary, tmp_path / "p.md", "plan", index=Index(load_config(tmp_path))))
    assert lines[1] == "  accTitle: Which p steps wait on which?"
    assert lines[2:lines.index("  }") + 1] == [
        "  accDescr {",
        "    p has 3 steps.",
        "    No prerequisites: a.",
        "    Waiting only on other plans, for other/x: b.",
        "    c waits on a and b.",
        "    Nothing waits on c.",
        "  }",
    ]


def _description_of_flat_plan(tmp_path, count):
    plan = {"name": "p", "steps": {f"s{n:02}": {"requires": []} for n in range(count)}}
    view = record_maps.select_plan(plan, _glossary(tmp_path), tmp_path / "p.md", "plan", index=Index(load_config(tmp_path)))
    return record_maps.plan_answer(view)


def test_a_long_list_of_steps_is_written_as_its_count(tmp_path):
    answer = _description_of_flat_plan(tmp_path, record_maps.LISTED_NAMES_LIMIT + 1)
    assert "No prerequisites: 21 steps." in answer
    assert "Nothing waits on 21 steps." in answer
    assert not any("s00" in line for line in answer)


def test_a_list_of_exactly_the_limit_is_still_written_out(tmp_path):
    answer = _description_of_flat_plan(tmp_path, record_maps.LISTED_NAMES_LIMIT)
    assert record_maps.LISTED_NAMES_LIMIT == 20
    assert any(line.startswith("No prerequisites: s00, s01") and line.endswith("and s19.") for line in answer)
    assert any(line.startswith("Nothing waits on s00, s01") for line in answer)


def test_a_long_list_of_implementing_pull_requests_is_written_as_its_count(tmp_path):
    limit = record_maps.LISTED_NAMES_LIMIT
    plan = {"name": "p", "steps": {f"s{n:02}": {"requires": [], "pr": n + 1} for n in range(limit + 1)}}
    pulls = "https://github.com/o/r/pull"
    view = record_maps.select_plan(plan, _glossary(tmp_path), tmp_path / "p.md", "plan", ISSUES, pulls, index=Index(load_config(tmp_path)))
    assert "Implemented by pull requests: 21 steps." in record_maps.plan_answer(view)
    plan["steps"].pop("s20")
    view = record_maps.select_plan(plan, _glossary(tmp_path), tmp_path / "p.md", "plan", ISSUES, pulls, index=Index(load_config(tmp_path)))
    assert any(line.startswith("Implemented by pull requests: s00 (#1), s01 (#2)") for line in record_maps.plan_answer(view))


def test_goal_description_states_assessment_issues_and_evidence(tmp_path):
    generator = record_maps
    check = {"path": "tests/test_x.py", "anchor": "def test_x("}
    _write(tmp_path / check["path"], "def test_x():\n    pass\n")
    goal = {"name": "g", "criteria": {"AC2": {"assessment": "met", "issues": [7], "support": [
        {"feature": "f", "check": check},
    ]}}}
    glossary = _glossary(tmp_path, feature__f="f.md")
    view = generator.select_goal(goal, "AC2", glossary, tmp_path / "g.md", "feature", index=Index(load_config(tmp_path)))
    assert generator.goal_answer(view) == [
        "AC2 is met.", "Tracked by issue #7.", "Supported by f, which cites tests/test_x.py test_x.",
    ]



def test_a_criterion_that_cites_tests_is_described_as_checked_by_them(tmp_path):
    generator = record_maps
    check = {"path": "tests/test_x.py", "anchor": "def test_x("}
    _write(tmp_path / check["path"], "def test_x():\n    pass\n")
    goal = {"name": "g", "criteria": {"AC2": {"checks": ["tests/test_x.py::test_x"], "issues": [7], "support": [
        {"feature": "f", "check": check},
    ]}}}
    glossary = _glossary(tmp_path, feature__f="f.md")
    view = generator.select_goal(goal, "AC2", glossary, tmp_path / "g.md", "feature", index=Index(load_config(tmp_path)))
    assert generator.goal_answer(view)[0] == "AC2 is checked by cited tests."

def test_accessibility_text_cannot_break_out_of_its_block():
    assert record_maps.accessible("a}\n b;{c") == "a) b,(c"


def test_same_feature_alias_with_two_anchors_selects_one_feature_and_two_checks(tmp_path):
    generator = record_maps
    path = tmp_path / "tests/test_x.py"
    _write(path, "def test_one():\n    pass\n\ndef test_two():\n    pass\n")
    from ubiq.records import Glossary, Term

    glossary = Glossary(index=Index(load_config(tmp_path)))
    glossary.add(Term(term="some feature", ns="feature", file=tmp_path / "features/f.md", aliases=["alternate"]))
    goal = {"name": "g", "criteria": {"AC1": {"assessment": "met", "support": [
        {"feature": "some-feature", "check": {"path": "tests/test_x.py", "anchor": "def test_one("}},
        {"feature": "alternate", "check": {"path": "tests/test_x.py", "anchor": "def test_two("}},
    ]}}}
    view = generator.select_goal(goal, "AC1", glossary, tmp_path / "g.md", "feature", index=Index(load_config(tmp_path)))
    assert len([n for n in view.nodes if n.kind == "feature"]) == 1
    assert len([n for n in view.nodes if n.kind == "check"]) == 2
    assert len([e for e in view.edges if e.kind == "supported_by"]) == 2
    assert all(e.provenance for e in view.edges)
    rendered = "\n".join(generator.diagram(view) + generator.links(view))
    _assert_links_match_diagram(rendered)


def test_same_plan_qualified_and_local_prerequisites_share_one_node(tmp_path):
    generator = record_maps
    plan = {"name": "p", "steps": {"a": {"requires": []}, "b": {"requires": ["a", "p/a"]}}}
    view = generator.select_plan(plan, _glossary(tmp_path), tmp_path / "p.md", "plan", index=Index(load_config(tmp_path)))
    assert len(view.nodes) == 2
    assert len({node.identity for node in view.nodes}) == 2
    assert generator.plan_answer(view)[1] == "No prerequisites: a."
    assert "b waits on a." in generator.plan_answer(view)
    assert "b waits on a and a." not in generator.plan_answer(view)


def test_missing_external_step_is_rejected(tmp_path):
    import pytest

    generator = record_maps
    _write(tmp_path / "other.md", "---\nsteps:\n  present: {requires: []}\n---\n")
    plan = {"name": "p", "steps": {"b": {"requires": ["other/missing"]}}}
    with pytest.raises(ValueError, match="other/missing: prerequisite step not found"):
        generator.select_plan(plan, _glossary(tmp_path, plan__other="other.md"), tmp_path / "p.md", "plan", index=Index(load_config(tmp_path)))


def test_tracking_edges_record_the_actual_issue_field(tmp_path):
    generator = record_maps
    criterion = {"assessment": "met", "issue": 7, "issues": [8, 7], "support": []}
    goal = {"name": "g", "criteria": {"AC1": criterion}}
    doc = tmp_path / "g.md"
    view = generator.select_goal(goal, "AC1", _glossary(tmp_path), doc, "feature", index=Index(load_config(tmp_path)))
    tracking = {edge.target: edge.provenance for edge in view.edges if edge.kind == "tracked_by"}
    assert tracking["issue:7"] == f"{doc}#criteria/AC1/issue"
    assert tracking["issue:8"] == f"{doc}#criteria/AC1/issues/0"


def test_hyphenated_plan_step_has_same_identity_locally_and_as_prerequisite(tmp_path):
    generator = record_maps
    other = tmp_path / "other.md"
    _write(other, "---\nsteps:\n  a: {requires: []}\n---\n")
    glossary = _glossary(tmp_path, plan__other_plan="other.md")
    owner = {"name": "other-plan", "steps": {"a": {"requires": []}}}
    consumer = {"name": "consumer", "steps": {"b": {"requires": ["other-plan/a"]}}}
    local = generator.select_plan(owner, glossary, other, "plan", index=Index(load_config(tmp_path)))
    imported = generator.select_plan(consumer, glossary, tmp_path / "consumer.md", "plan", index=Index(load_config(tmp_path)))
    assert local.nodes[0].identity == next(n.identity for n in imported.nodes if n.kind == "external-step")


def test_relative_targets_escape_spaces_and_fragments(tmp_path):
    generator = record_maps
    path = tmp_path / "docs/names with # sign.md"
    assert generator.relative_url(path, tmp_path / "docs/goal.md") == "names%20with%20%23%20sign.md"


def test_check_identity_distinguishes_hash_in_path_from_hash_in_anchor(tmp_path):
    generator = record_maps
    _write(tmp_path / "x#y", "z\n")
    _write(tmp_path / "x", "y#z\n")
    glossary = _glossary(tmp_path, feature__f="f.md")
    goal = {"name": "g", "criteria": {"AC1": {"assessment": "met", "support": [
        {"feature": "f", "check": {"path": "x#y", "anchor": "z"}},
        {"feature": "f", "check": {"path": "x", "anchor": "y#z"}},
    ]}}}
    view = generator.select_goal(goal, "AC1", glossary, tmp_path / "g.md", "feature", index=Index(load_config(tmp_path)))
    checks = [node for node in view.nodes if node.kind == "check"]
    assert len(checks) == len({node.identity for node in checks}) == 2
    _assert_links_match_diagram("\n".join(generator.diagram(view) + generator.links(view)))


@pytest.mark.repo
def test_preview_lists_each_view_and_writes_nothing_without_write(tmp_path):
    _copy_pilot(ROOT, tmp_path)
    plan = tmp_path / "docs/plans/no-code-dogfood.md"
    plan.write_text(replace_once(plan.read_text(), *STALE_PREREQUISITES))
    before = {path: path.read_text() for path in tmp_path.rglob("*") if path.is_file()}
    status, out, _ = maps(tmp_path)
    assert status == 1
    assert ("plan-prerequisites plan:no code dogfood: Which no-code-dogfood steps wait on which? "
            "-> docs/plans/no-code-dogfood.md") in out and "edges, stale)" in out
    assert "criterion-evidence goal:no code spec goal/AC6: Does no-code-spec-goal meet AC6" in out
    assert {path: path.read_text() for path in tmp_path.rglob("*") if path.is_file()} == before
    status, out, _ = maps(tmp_path, "--write")
    assert status == 0 and out.count("updated: ") == 1
    after = {path: path.read_text() for path in tmp_path.rglob("*") if path.is_file()}
    assert [path for path in before if after[path] != before[path]] == [plan]
    # Only the managed block changed: the text outside the markers is what it was.
    outside = re.compile(r"<!-- ubiq:map .*?<!-- /ubiq:map -->", re.DOTALL)
    assert outside.sub("", after[plan]) == outside.sub("", before[plan])
    out = maps(tmp_path)[1]
    assert "prospective" not in out and "stale" not in out and out.count("edges, current)") >= 2, out



def test_release_inclusion_reads_squash_subjects_and_not_longer_numbers(tmp_path):
    import subprocess

    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                        *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "feat: other (#400)")
    git("tag", "v1")
    git("commit", "-q", "--allow-empty", "-m", "feat: squashed (#40)")
    git("tag", "v2")
    assert record_maps.release_inclusion(tmp_path, 40, "v1") == "not included"
    assert record_maps.release_inclusion(tmp_path, 40, "v2") == "included"
    # No local commit merges #41, so its history is unavailable, not "not included".
    assert record_maps.release_inclusion(tmp_path, 41, "v2") == "unknown"


def _git_repo(path):
    import subprocess

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                               "-c", "commit.gpgsign=false", *args],
                              cwd=path, check=True, capture_output=True, text=True).stdout

    path.mkdir(exist_ok=True)
    git("init", "-q")
    return git


def test_release_inclusion_reads_subject_lines_reachable_from_the_tag_only(tmp_path):
    git = _git_repo(tmp_path)
    # A body line that ends "(#50)" names the pull request without merging it.
    git("commit", "-q", "--allow-empty", "-m", "Merge pull request #60 from o/b", "-m", "test: proof (#50)")
    git("tag", "v1")
    # A subject on a branch that the tag does not contain does not include the pull request.
    git("checkout", "-q", "-b", "unmerged")
    git("commit", "-q", "--allow-empty", "-m", "feat: later (#70)")
    assert record_maps.release_inclusion(tmp_path, 60, "v1") == "included"
    assert record_maps.release_inclusion(tmp_path, 50, "v1") == "unknown"
    assert record_maps.release_inclusion(tmp_path, 70, "v1") == "not included"


def test_a_missing_tag_is_an_error_and_a_shallow_clone_is_unknown(tmp_path):
    import pytest

    git = _git_repo(tmp_path / "origin")
    git("commit", "-q", "--allow-empty", "-m", "feat: one (#1)")
    git("commit", "-q", "--allow-empty", "-m", "feat: two (#2)")
    git("tag", "v1")
    with pytest.raises(ValueError, match="no tag named 'v9'"):
        record_maps.release_inclusion(tmp_path / "origin", 1, "v9")
    git("clone", "-q", "--depth", "1", "--branch", "v1", (tmp_path / "origin").as_uri(), str(tmp_path / "shallow"))
    assert record_maps.release_inclusion(tmp_path / "shallow", 2, "v1") == "unknown"


@pytest.mark.repo
def test_maps_release_with_a_missing_tag_exits_non_zero(tmp_path):
    _copy_pilot(ROOT, tmp_path)
    _git_repo(tmp_path)
    status, out, err = maps(tmp_path, "--release", "v0.0.0-missing")
    assert status == 1, out + err
    assert "no tag named 'v0.0.0-missing'" in err and out == ""


def test_a_malformed_preset_is_e008_in_check_and_maps(tmp_path):
    _write(tmp_path / "ubiq.yaml", "maps:\n  steps: {select: plan-steps, owner: plan, edges: [bogus]}\n")
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        status = main(["check", "--json", "--root", str(tmp_path)])
    import json

    [diag] = json.loads(out.getvalue())["diagnostics"]
    assert status == 1
    assert (diag["code"], diag["file"]) == ("E008", "ubiq.yaml")
    assert "maps.steps.edges" in diag["message"]
    status, out_, err = maps(tmp_path)
    assert status == 1 and "E008 maps.steps.edges" in out_ + err


def test_a_map_in_a_plan_without_steps_names_the_missing_steps(tmp_path):
    _write(tmp_path / "ubiq.yaml", "glossary:\n  - {glob: 'plans/*.md', term_field: name, ns: plan}\n"
           "docs: ['plans/*.md']\nmaps:\n  steps: {select: plan-steps, owner: plan}\n")
    _write(tmp_path / "plans/work.md", "---\nname: work\n---\n\n<!-- ubiq:map preset=steps -->\n<!-- /ubiq:map -->\n")
    [w016] = [d for d in _check(tmp_path) if d["code"] == "W016"]
    assert w016["message"] == "record map: plan:work has no `steps` mapping"
    assert "None" not in w016["message"]


def _chain_repo(tmp_path, required):
    """A plan whose steps chain three deep, so `plan-steps` selects it, with no map block."""
    flag = f", required: {required}" if required is not None else ""
    _write(tmp_path / "ubiq.yaml", "glossary:\n  - {glob: 'plans/*.md', term_field: name, ns: plan}\n"
           f"docs: ['plans/*.md']\nmaps:\n  steps: {{select: plan-steps, owner: plan{flag}}}\n")
    _write(tmp_path / "plans/work.md", "---\nname: work\nsteps:\n  a: {requires: []}\n"
           "  b: {requires: [a]}\n  c: {requires: [b]}\n---\n\n# Work\n")


def test_a_required_preset_reports_a_view_without_a_block_as_missing(tmp_path):
    _chain_repo(tmp_path, "true")
    [w016] = [d for d in _check(tmp_path) if d["code"] == "W016"]
    assert (w016["file"], w016["line"]) == ("plans/work.md", 1)
    assert w016["message"] == ("record map for plan:work is missing: preset steps is required — add "
                               "<!-- ubiq:map preset=steps --> beside the record and run `ubiq maps --write`")
    status, out, _ = maps(tmp_path)
    assert status == 1 and "missing; add <!-- ubiq:map preset=steps -->" in out, out
    # Adding the block and generating it clears both.
    plan = tmp_path / "plans/work.md"
    plan.write_text(plan.read_text() + "\n<!-- ubiq:map preset=steps -->\n<!-- /ubiq:map -->\n")
    assert maps(tmp_path, "--write")[0] == 0
    assert maps(tmp_path)[0] == 0
    assert [d for d in _check(tmp_path) if d["code"] == "W016"] == []


def test_without_required_a_view_without_a_block_stays_prospective(tmp_path):
    for required in (None, "false"):
        _chain_repo(tmp_path, required)
        assert [d for d in _check(tmp_path) if d["code"] == "W016"] == []
        status, out, _ = maps(tmp_path)
        assert status == 0 and "prospective; add <!-- ubiq:map preset=steps -->" in out, out


def test_a_required_setting_that_is_not_a_boolean_is_e008(tmp_path):
    _chain_repo(tmp_path, "'yes'")
    status, out, err = maps(tmp_path)
    assert status == 1 and "E008 maps.steps.required: expected true or false" in out + err
