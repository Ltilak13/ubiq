"""A record's states and transitions render one state diagram, and its checked copy stays current."""

import json

import yaml

from ubiq.cli import main

RECORD = """---
term: order
states: [draft, review, done]
transitions:
  - {from: draft, to: review, on: submit}
  - {from: review, to: draft, on: "reject: rework"}
  - {from: review, to: done}
  - {from: draft, to: review, on: submit}
---

# Order
"""


def setup(root, record=RECORD):
    (root / "ubiq.yaml").write_text(yaml.safe_dump(
        {"docs": ["README.md", "machines/*.md"], "glossary": [{"glob": "machines/*.md", "ns": "machine"}]}))
    (root / "machines").mkdir(exist_ok=True)
    (root / "machines" / "order.md").write_text(record)


def output(root, capsys, code=0):
    assert main(["state-diagram", "order", "--root", str(root)]) == code
    return capsys.readouterr().out


def w009(root, capsys):
    assert main(["check", "--root", str(root), "--json"]) == 0
    return [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] == "W009"]


def test_sample_record_renders_deterministic_state_diagram(tmp_path, capsys):
    setup(tmp_path)
    diagram = output(tmp_path, capsys)
    assert diagram.splitlines() == [
        "stateDiagram-v2",
        "  accTitle: States of machine:order",
        "  accDescr: 3 states and 3 transitions.",
        '  state "draft" as S1',
        '  state "review" as S2',
        '  state "done" as S3',
        "  S1 --> S2 : submit",
        "  S2 --> S1 : reject: rework",
        "  S2 --> S3",
    ]
    assert output(tmp_path, capsys) == diagram


def test_undeclared_state_is_reported_at_its_transition(tmp_path, capsys):
    setup(tmp_path, RECORD.replace("to: done", "to: shipped"))
    assert output(tmp_path, capsys, code=1) == (
        "error: machines/order.md:7: transition to undeclared state 'shipped'\n")
    (tmp_path / "README.md").write_text(
        "<!-- ubiq:graph view=states target=order -->\n```mermaid\nstateDiagram-v2\n```\n<!-- /ubiq:graph -->\n")
    [marker, transition] = sorted(w009(tmp_path, capsys), key=lambda d: d["file"])
    assert (marker["file"], marker["line"]) == ("README.md", 1)
    assert (transition["file"], transition["line"]) == ("machines/order.md", 7)
    assert "undeclared state 'shipped'" in transition["message"]


def test_marked_state_diagram_drift(tmp_path, capsys):
    setup(tmp_path)

    def publish():
        (tmp_path / "README.md").write_text(
            "<!-- ubiq:graph view=states target=order -->\n```mermaid\n" + output(tmp_path, capsys)
            + "```\n<!-- /ubiq:graph -->\n")

    publish()
    assert w009(tmp_path, capsys) == []
    setup(tmp_path, RECORD.replace("to: done", "to: draft"))
    [drift] = w009(tmp_path, capsys)
    assert (drift["file"], drift["line"]) == ("README.md", 2)
    assert "ubiq state-diagram order" in drift["message"]
    publish()
    assert w009(tmp_path, capsys) == []


def test_states_view_takes_only_a_target(tmp_path, capsys):
    setup(tmp_path)
    (tmp_path / "README.md").write_text(
        "<!-- ubiq:graph view=states -->\n```mermaid\nstateDiagram-v2\n```\n<!-- /ubiq:graph -->\n")
    [problem] = w009(tmp_path, capsys)
    assert "view=states takes exactly one target=" in problem["message"]
