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
    targets = {t.node: t for t in generator.goal_targets(goal, "AC9", glossary, doc, "feature", tmp_path)}
    assert targets["issue_7"].url == f"{generator.ISSUES}/7"
    assert targets["feature_1"].url == "../elsewhere/f.md"
    assert targets["check_1"].url == "../../tests/test_x.py#L4"
    assert targets["check_1"].label == "tests/test_x.py#def test_x("
    assert "AC9 (met)" in "\n".join(generator.goal_lines(goal, "AC9", list(targets.values())))


def test_plan_targets_give_each_prerequisite_node_its_own_plan_link(tmp_path):
    generator = _generator()
    plan = {"name": "p", "steps": {
        "b": {"issue": 2, "requires": ["a", "other/x", "other/y"]},
        "a": {"requires": []},
    }}
    glossary = _glossary(tmp_path, plan__other="docs/plans/moved/other.md")
    doc = tmp_path / "docs/plans/p.md"
    assert [(t.label, t.url) for t in generator.plan_targets(plan, glossary, doc, "plan")] == [
        ("other/x", "moved/other.md"), ("other/y", "moved/other.md"), ("b (#2)", f"{generator.ISSUES}/2"),
    ]


def test_unknown_record_is_an_error_naming_it(tmp_path):
    import pytest

    generator = _generator()
    plan = {"name": "p", "steps": {"b": {"requires": ["gone/x"]}}}
    with pytest.raises(ValueError, match="plan record named gone"):
        generator.plan_targets(plan, _glossary(tmp_path), tmp_path / "docs/p.md", "plan")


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
        generator.plan_targets({"name": "p", "steps": {}}, _glossary(tmp_path), tmp_path / "p.md", "plan")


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


def test_plan_description_states_the_dependencies_the_arrows_draw():
    generator = _generator()
    plan = {"name": "p", "steps": {
        "a": {"requires": []},
        "b": {"requires": ["other/x"]},
        "c": {"requires": ["a", "b"]},
    }}
    lines = generator.plan_lines(plan, [])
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


def test_goal_description_states_assessment_issues_and_evidence():
    generator = _generator()
    criterion = {"assessment": "met", "issues": [7], "support": [
        {"feature": "f", "check": {"path": "tests/test_x.py", "anchor": "def test_x("}},
    ]}
    assert generator.goal_answer("AC2", criterion) == [
        "AC2 is met.", "Tracked by issue #7.", "Supported by f, which cites tests/test_x.py test_x.",
    ]
    criterion["support"] = []
    assert generator.goal_answer("AC2", criterion)[-1] == "No evidence is recorded."


def test_accessibility_text_cannot_break_out_of_its_block():
    assert _generator().accessible("a}\n b;{c") == "a) b,(c"
