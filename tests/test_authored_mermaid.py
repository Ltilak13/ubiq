"""Hand-authored Mermaid assertions checked against real schema-declared edges."""

import pytest
from test_tracking import GOOD, errors, repo, run


def diagram(lines, marker="%% ubiq:check"):
    return f"\n```mermaid\n{lines[0]}\n{marker}\n" + "\n".join(lines[1:]) + "\n```\n"


def check_diagram(root, capsys, lines, marker="%% ubiq:check"):
    repo(root, GOOD)
    (root / "f/alpha.md").write_text("---\nname: alpha\naliases: [first]\n---\n")
    body = "---\nname: demo\n---\n" + diagram(lines, marker)
    (root / "f/demo.md").write_text(body)
    _, report = run(root, capsys, "check")
    return errors(report, "W015")


@pytest.mark.parametrize("lines", [
    ["flowchart LR", 'g["goal:work"] -->|requires| a["first"]'],
    ["classDiagram", "g-->a : requires", 'class g["goal:work"]', 'class a["first"]'],
    ["stateDiagram-v2", '[*] --> g', 'state "goal:work" as g', 'state "first" as a',
     "g --> a : requires", "a --> [*]"],
    ["stateDiagram", "work --> first"],
])
def test_supported_diagrams_resolve_labels_and_arrows(tmp_path, capsys, lines):
    assert check_diagram(tmp_path, capsys, lines) == []


@pytest.mark.parametrize("header, arrow", [
    ("flowchart TD", "alpha-->|requires|work"), ("classDiagram", "alpha --> work : requires"),
    ("stateDiagram", "alpha --> work : requires")])
def test_wrong_direction_and_unknown_record_have_source_lines(tmp_path, capsys, header, arrow):
    found = check_diagram(tmp_path, capsys, [header, arrow, "work --> missing"])
    assert [(d["file"], d["line"]) for d in found] == [("f/demo.md", 9), ("f/demo.md", 8)]
    assert "missing" in found[0]["message"]
    assert "no requires edge from feature:alpha to goal:work" in found[1]["message"]


def test_complete_reports_missing_typed_edge_between_visible_records(tmp_path, capsys):
    unresolved, missing = check_diagram(tmp_path, capsys, ["classDiagram", "class alpha", "class work",
                                                        "class unknown"], marker="%% ubiq:check complete")
    assert "unknown" in unresolved["message"] and unresolved["line"] == 10
    assert missing["line"] == 7
    assert "missing requires arrow from goal:work to feature:alpha" in missing["message"]


def test_unsupported_statement_is_reported_only_after_opt_in(tmp_path, capsys):
    repo(tmp_path, GOOD)
    block = diagram(["flowchart TD", "work ==> alpha"])
    (tmp_path / "f/demo.md").write_text("---\nname: demo\n---\n" + block + "\n````md\n" + block + "````\n"
                                       + block.replace("%% ubiq:check", "%% example"))
    _, report = run(tmp_path, capsys, "check")
    [warning] = errors(report, "W015")
    assert "unsupported" in warning["message"] and warning["line"] == 8
