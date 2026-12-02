"""The pilot diagrams stay in sync with their source records."""

import re
import subprocess
import sys
from pathlib import Path

import yaml


def test_dogfood_diagrams_match_records():
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, str(root / "scripts/dogfood_diagrams.py")],
        cwd=root, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def _copy_pilot(root, tmp_path):
    """A temporary copy of what the generator reads: config, records, preset and cited files."""
    from shutil import copyfile, copytree

    for name in ("scripts/dogfood_diagrams.py", "scripts/dogfood_diagrams.yaml", "ubiq.yaml",
                 *_cited_paths(root)):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        copyfile(root / name, tmp_path / name)
    for name in ("docs/plans", "docs/goals", "src/ubiq/features"):
        copytree(root / name, tmp_path / name)


def test_dependency_change_requires_regeneration(tmp_path):
    root = Path(__file__).resolve().parents[1]
    files = ("scripts/dogfood_diagrams.py", "docs/plans/no-code-dogfood.md")
    _copy_pilot(root, tmp_path)

    plan = tmp_path / files[1]
    text = plan.read_text()
    plan.write_text(text.replace("requires: [frontmatter-tracking/mermaid-blocks, cli-spec-slice]", "requires: [cli-spec-slice]"))
    command = [sys.executable, str(tmp_path / files[0])]
    stale = subprocess.run(command, capture_output=True, text=True, check=False)
    assert stale.returncode == 1, stale.stdout + stale.stderr
    assert "no-code-dogfood.md: stale diagram" in stale.stdout
    subprocess.run([*command, "--write"], check=True)
    subprocess.run(command, check=True)


def _generator():
    import importlib.util

    path = Path(__file__).resolve().parents[1] / "scripts/dogfood_diagrams.py"
    spec = importlib.util.spec_from_file_location("dogfood_diagrams", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _cited_paths(root):
    from ubiq.schemas import load_data

    goal = load_data(root / "docs/goals/no-code-spec-goal.md", frontmatter=True)
    return sorted({s["check"]["path"] for s in goal["criteria"]["AC6"]["support"]})


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_anchor_line_is_one_based_and_missing_anchor_names_path_and_anchor(tmp_path):
    import pytest

    generator = _generator()
    _write(tmp_path / "tests/test_x.py", "import os\n\ndef test_x():\n    pass\n")
    assert generator.anchor_line(tmp_path, "tests/test_x.py", "def test_x(") == 3
    with pytest.raises(ValueError, match=r"tests/test_x\.py.*def test_gone\("):
        generator.anchor_line(tmp_path, "tests/test_x.py", "def test_gone(")


def _glossary(root, **records):
    from ubiq.records import Glossary, Term

    glossary = Glossary()
    for key, path in records.items():
        ns, _, name = key.partition("__")
        glossary.add(Term(term=name.replace("_", " "), ns=ns, file=root / path))
    return glossary


def test_goal_check_targets_link_to_the_anchor_line(tmp_path):
    generator = _generator()
    _write(tmp_path / "tests/test_x.py", "\n\n\ndef test_x():\n    pass\n")
    check = {"path": "tests/test_x.py", "anchor": "def test_x("}
    goal = {"name": "g", "criteria": {"AC9": {"assessment": "met", "issue": 7, "support": [
        {"feature": "f", "check": check},
    ]}}}
    glossary = _glossary(tmp_path, feature__f="docs/elsewhere/f.md")
    doc = tmp_path / "docs/goals/g.md"
    view = generator.select_goal(goal, "AC9", glossary, doc, "feature", tmp_path)
    targets = {t.alias: t for t in generator.targets(view)}
    assert targets["issue_7"].target == f"{generator.ISSUES}/7"
    assert targets["feature_1"].target == "../elsewhere/f.md"
    assert targets["check_1"].target == "../../tests/test_x.py#L4"
    assert targets["check_1"].label == "tests/test_x.py#def test_x("
    assert "AC9 (met)" in "\n".join(generator.diagram(view))


def test_plan_targets_give_each_prerequisite_node_its_own_plan_link(tmp_path):
    generator = _generator()
    plan = {"name": "p", "steps": {
        "b": {"issue": 2, "requires": ["a", "other/x", "other/y"]},
        "a": {"requires": []},
    }}
    glossary = _glossary(tmp_path, plan__other="docs/plans/moved/other.md")
    _write(tmp_path / "docs/plans/moved/other.md", "---\nsteps:\n  x: {requires: []}\n  y: {requires: []}\n---\n")
    doc = tmp_path / "docs/plans/p.md"
    assert [(t.label, t.target) for t in generator.targets(generator.select_plan(plan, glossary, doc, "plan"))] == [
        ("other/x", "moved/other.md"), ("other/y", "moved/other.md"), ("b (#2)", f"{generator.ISSUES}/2"),
    ]


def test_unknown_record_is_an_error_naming_it(tmp_path):
    import pytest

    generator = _generator()
    plan = {"name": "p", "steps": {"b": {"requires": ["gone/x"]}}}
    with pytest.raises(ValueError, match="plan record named gone"):
        generator.select_plan(plan, _glossary(tmp_path), tmp_path / "docs/p.md", "plan")


def test_renaming_a_feature_record_updates_the_link_without_a_script_edit(tmp_path):
    root = Path(__file__).resolve().parents[1]
    _copy_pilot(root, tmp_path)
    command = [sys.executable, str(tmp_path / "scripts/dogfood_diagrams.py")]
    subprocess.run([*command, "--write"], check=True)
    goal = tmp_path / "docs/goals/no-code-spec-goal.md"
    assert "(../../src/ubiq/features/feature-planning.md)" in goal.read_text(encoding="utf-8")
    moved = tmp_path / "src/ubiq/features/renamed/planning-feature.md"
    moved.parent.mkdir()
    (tmp_path / "src/ubiq/features/feature-planning.md").rename(moved)
    (tmp_path / "ubiq.yaml").write_text(
        (tmp_path / "ubiq.yaml").read_text(encoding="utf-8").replace(
            'glob: "src/ubiq/features/*.md"', 'glob: "src/ubiq/features/**/*.md"'), encoding="utf-8")
    stale = subprocess.run(command, capture_output=True, text=True, check=False)
    assert stale.returncode == 1, stale.stdout + stale.stderr
    subprocess.run([*command, "--write"], check=True)
    text = goal.read_text(encoding="utf-8")
    assert "(../../src/ubiq/features/renamed/planning-feature.md)" in text
    assert 'click feature_1 "../../src/ubiq/features/renamed/planning-feature.md"' in text
    subprocess.run(command, check=True)


def test_empty_selection_is_reported_and_writes_no_diagram(tmp_path):
    root = Path(__file__).resolve().parents[1]
    _copy_pilot(root, tmp_path)
    goal = tmp_path / "docs/goals/no-code-spec-goal.md"
    before = goal.read_text(encoding="utf-8")
    _, front, body = before.split("---\n", 2)
    data = yaml.safe_load(front)
    data["criteria"]["AC6"].update(support=[])
    del data["criteria"]["AC6"]["issues"]
    emptied = f"---\n{yaml.safe_dump(data)}---\n{body}"
    assert emptied != before
    goal.write_text(emptied, encoding="utf-8")
    result = subprocess.run([sys.executable, str(tmp_path / "scripts/dogfood_diagrams.py"), "--write"],
                            capture_output=True, text=True, check=False)
    assert result.returncode == 1
    assert "nothing selected" in result.stderr and "AC6" in result.stderr
    assert goal.read_text(encoding="utf-8") == emptied


def test_empty_plan_selects_nothing(tmp_path):
    import pytest

    generator = _generator()
    with pytest.raises(ValueError, match="nothing selected"):
        generator.select_plan({"name": "p", "steps": {}}, _glossary(tmp_path), tmp_path / "p.md", "plan")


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


def test_pilot_map_links_are_the_diagram_click_targets():
    root = Path(__file__).resolve().parents[1]
    for name in ("docs/plans/no-code-dogfood.md", "docs/goals/no-code-spec-goal.md"):
        text = (root / name).read_text(encoding="utf-8")
        block = text[text.index("<!-- ubiq:dogfood-diagram -->"):text.index("<!-- /ubiq:dogfood-diagram -->")]
        _assert_links_match_diagram(block)


def test_diverging_links_are_detected():
    import pytest

    block = '```mermaid\nflowchart LR\n  a["A"]\n  click a "x.md"\n```\n\n- [A](y.md)\n'
    with pytest.raises(AssertionError):
        _assert_links_match_diagram(block)


def test_moving_a_cited_test_makes_the_diagram_stale_until_regenerated(tmp_path):
    root = Path(__file__).resolve().parents[1]
    files = ["scripts/dogfood_diagrams.py", "docs/plans/no-code-dogfood.md",
             "docs/goals/no-code-spec-goal.md", *_cited_paths(root)]
    _copy_pilot(root, tmp_path)
    command = [sys.executable, str(tmp_path / files[0])]
    subprocess.run(command, check=True)
    cited = tmp_path / files[3]
    cited.write_text("# moved\n" + cited.read_text(encoding="utf-8"), encoding="utf-8")
    stale = subprocess.run(command, capture_output=True, text=True, check=False)
    assert stale.returncode == 1, stale.stdout + stale.stderr
    assert "no-code-spec-goal.md: stale diagram" in stale.stdout
    subprocess.run([*command, "--write"], check=True)
    subprocess.run(command, check=True)


def test_missing_anchor_fails_generation_with_path_and_anchor(tmp_path):
    root = Path(__file__).resolve().parents[1]
    files = ["scripts/dogfood_diagrams.py", "docs/plans/no-code-dogfood.md",
             "docs/goals/no-code-spec-goal.md", *_cited_paths(root)]
    _copy_pilot(root, tmp_path)
    cited = tmp_path / files[3]
    cited.write_text("", encoding="utf-8")
    result = subprocess.run([sys.executable, str(tmp_path / files[0])], capture_output=True, text=True, check=False)
    assert result.returncode != 0
    assert files[3] in result.stderr and "def test_" in result.stderr


def test_plan_description_states_the_dependencies_the_arrows_draw(tmp_path):
    generator = _generator()
    plan = {"name": "p", "steps": {
        "a": {"requires": []},
        "b": {"requires": ["other/x"]},
        "c": {"requires": ["a", "b"]},
    }}
    glossary = _glossary(tmp_path, plan__other="other.md")
    _write(tmp_path / "other.md", "---\nsteps:\n  x: {requires: []}\n---\n")
    lines = generator.diagram(generator.select_plan(plan, glossary, tmp_path / "p.md", "plan"))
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


def test_goal_description_states_assessment_issues_and_evidence(tmp_path):
    generator = _generator()
    check = {"path": "tests/test_x.py", "anchor": "def test_x("}
    _write(tmp_path / check["path"], "def test_x():\n    pass\n")
    goal = {"name": "g", "criteria": {"AC2": {"assessment": "met", "issues": [7], "support": [
        {"feature": "f", "check": check},
    ]}}}
    glossary = _glossary(tmp_path, feature__f="f.md")
    view = generator.select_goal(goal, "AC2", glossary, tmp_path / "g.md", "feature", tmp_path)
    assert generator.goal_answer(view) == [
        "AC2 is met.", "Tracked by issue #7.", "Supported by f, which cites tests/test_x.py test_x.",
    ]



def test_a_criterion_that_cites_tests_is_described_as_checked_by_them(tmp_path):
    generator = _generator()
    check = {"path": "tests/test_x.py", "anchor": "def test_x("}
    _write(tmp_path / check["path"], "def test_x():\n    pass\n")
    goal = {"name": "g", "criteria": {"AC2": {"checks": ["tests/test_x.py::test_x"], "issues": [7], "support": [
        {"feature": "f", "check": check},
    ]}}}
    glossary = _glossary(tmp_path, feature__f="f.md")
    view = generator.select_goal(goal, "AC2", glossary, tmp_path / "g.md", "feature", tmp_path)
    assert generator.goal_answer(view)[0] == "AC2 is checked by cited tests."

def test_accessibility_text_cannot_break_out_of_its_block():
    assert _generator().accessible("a}\n b;{c") == "a) b,(c"


def test_same_feature_alias_with_two_anchors_selects_one_feature_and_two_checks(tmp_path):
    generator = _generator()
    path = tmp_path / "tests/test_x.py"
    _write(path, "def test_one():\n    pass\n\ndef test_two():\n    pass\n")
    from ubiq.records import Glossary, Term

    glossary = Glossary()
    glossary.add(Term(term="some feature", ns="feature", file=tmp_path / "features/f.md", aliases=["alternate"]))
    goal = {"name": "g", "criteria": {"AC1": {"assessment": "met", "support": [
        {"feature": "some-feature", "check": {"path": "tests/test_x.py", "anchor": "def test_one("}},
        {"feature": "alternate", "check": {"path": "tests/test_x.py", "anchor": "def test_two("}},
    ]}}}
    view = generator.select_goal(goal, "AC1", glossary, tmp_path / "g.md", "feature", tmp_path)
    assert len([n for n in view.nodes if n.kind == "feature"]) == 1
    assert len([n for n in view.nodes if n.kind == "check"]) == 2
    assert len([e for e in view.edges if e.kind == "supported_by"]) == 2
    assert all(e.provenance for e in view.edges)
    rendered = "\n".join(generator.diagram(view) + generator.links(view))
    _assert_links_match_diagram(rendered)


def test_same_plan_qualified_and_local_prerequisites_share_one_node(tmp_path):
    generator = _generator()
    plan = {"name": "p", "steps": {"a": {"requires": []}, "b": {"requires": ["a", "p/a"]}}}
    view = generator.select_plan(plan, _glossary(tmp_path), tmp_path / "p.md", "plan")
    assert len(view.nodes) == 2
    assert len({node.identity for node in view.nodes}) == 2
    assert generator.plan_answer(view)[1] == "No prerequisites: a."
    assert "b waits on a." in generator.plan_answer(view)
    assert "b waits on a and a." not in generator.plan_answer(view)


def test_missing_external_step_is_rejected(tmp_path):
    import pytest

    generator = _generator()
    _write(tmp_path / "other.md", "---\nsteps:\n  present: {requires: []}\n---\n")
    plan = {"name": "p", "steps": {"b": {"requires": ["other/missing"]}}}
    with pytest.raises(ValueError, match="other/missing: prerequisite step not found"):
        generator.select_plan(plan, _glossary(tmp_path, plan__other="other.md"), tmp_path / "p.md", "plan")


def test_tracking_edges_record_the_actual_issue_field(tmp_path):
    generator = _generator()
    criterion = {"assessment": "met", "issue": 7, "issues": [8, 7], "support": []}
    goal = {"name": "g", "criteria": {"AC1": criterion}}
    doc = tmp_path / "g.md"
    view = generator.select_goal(goal, "AC1", _glossary(tmp_path), doc, "feature", tmp_path)
    tracking = {edge.target: edge.provenance for edge in view.edges if edge.kind == "tracked_by"}
    assert tracking["issue:7"] == f"{doc}#criteria/AC1/issue"
    assert tracking["issue:8"] == f"{doc}#criteria/AC1/issues/0"


def test_hyphenated_plan_step_has_same_identity_locally_and_as_prerequisite(tmp_path):
    generator = _generator()
    other = tmp_path / "other.md"
    _write(other, "---\nsteps:\n  a: {requires: []}\n---\n")
    glossary = _glossary(tmp_path, plan__other_plan="other.md")
    owner = {"name": "other-plan", "steps": {"a": {"requires": []}}}
    consumer = {"name": "consumer", "steps": {"b": {"requires": ["other-plan/a"]}}}
    local = generator.select_plan(owner, glossary, other, "plan")
    imported = generator.select_plan(consumer, glossary, tmp_path / "consumer.md", "plan")
    assert local.nodes[0].identity == next(n.identity for n in imported.nodes if n.kind == "external-step")


def test_relative_targets_escape_spaces_and_fragments(tmp_path):
    generator = _generator()
    path = tmp_path / "docs/names with # sign.md"
    assert generator.relative_url(path, tmp_path / "docs/goal.md") == "names%20with%20%23%20sign.md"


def test_check_identity_distinguishes_hash_in_path_from_hash_in_anchor(tmp_path):
    generator = _generator()
    _write(tmp_path / "x#y", "z\n")
    _write(tmp_path / "x", "y#z\n")
    glossary = _glossary(tmp_path, feature__f="f.md")
    goal = {"name": "g", "criteria": {"AC1": {"assessment": "met", "support": [
        {"feature": "f", "check": {"path": "x#y", "anchor": "z"}},
        {"feature": "f", "check": {"path": "x", "anchor": "y#z"}},
    ]}}}
    view = generator.select_goal(goal, "AC1", glossary, tmp_path / "g.md", "feature", tmp_path)
    checks = [node for node in view.nodes if node.kind == "check"]
    assert len(checks) == len({node.identity for node in checks}) == 2
    _assert_links_match_diagram("\n".join(generator.diagram(view) + generator.links(view)))


def test_preview_lists_each_view_and_writes_nothing_without_write(tmp_path):
    root = Path(__file__).resolve().parents[1]
    _copy_pilot(root, tmp_path)
    plan = tmp_path / "docs/plans/no-code-dogfood.md"
    plan.write_text(plan.read_text().replace(
        "requires: [frontmatter-tracking/mermaid-blocks, cli-spec-slice]", "requires: [cli-spec-slice]"))
    before = plan.read_text()
    command = [sys.executable, str(tmp_path / "scripts/dogfood_diagrams.py")]
    preview = subprocess.run(command, capture_output=True, text=True, check=False)
    assert preview.returncode == 1
    assert "plan map: Which no-code-dogfood steps wait on which? -> docs/plans/no-code-dogfood.md" in preview.stdout
    assert "goal map: Does no-code-spec-goal meet AC6" in preview.stdout and "edges, stale)" in preview.stdout
    assert plan.read_text() == before
    written = subprocess.run([*command, "--write"], capture_output=True, text=True, check=False)
    assert written.returncode == 0 and plan.read_text() != before
    assert subprocess.run(command, capture_output=True, text=True, check=False).stdout.count("edges, current)") == 2

