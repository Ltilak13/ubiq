"""A record's states and transitions render one state diagram, and its checked copy stays current."""

import json

import pytest
import yaml

from ubiq.cli import main
from ubiq.config import load_config
from ubiq.index import Index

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
    assert main(["diagram", "state", "order", "--root", str(root)]) == code
    captured = capsys.readouterr()
    return captured.out + captured.err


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


def test_marked_state_diagram_drift_names_diagram_state(tmp_path, capsys):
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
    assert "ubiq diagram state order" in drift["message"]
    publish()
    assert w009(tmp_path, capsys) == []


def test_states_view_takes_only_a_target(tmp_path, capsys):
    setup(tmp_path)
    (tmp_path / "README.md").write_text(
        "<!-- ubiq:graph view=states -->\n```mermaid\nstateDiagram-v2\n```\n<!-- /ubiq:graph -->\n")
    [problem] = w009(tmp_path, capsys)
    assert "view=states takes exactly one target=" in problem["message"]


@pytest.mark.repo
def test_the_state_machine_schema_catches_a_malformed_transition(tmp_path, capsys):
    from pathlib import Path

    schemas = Path(__file__).resolve().parents[1] / ".ubiq/schemas"
    setup(tmp_path, RECORD.replace("{from: review, to: done}", "{from: review, on: finish}"))
    for name in ("state-machine.yaml", "primitives.yaml"):
        (tmp_path / name).write_bytes((schemas / name).read_bytes())
    config = yaml.safe_load((tmp_path / "ubiq.yaml").read_text())
    config["schemas"] = [{"schema": "state-machine.yaml", "files": ["machines/*.md"], "format": "frontmatter"}]
    (tmp_path / "ubiq.yaml").write_text(yaml.safe_dump(config))
    assert main(["check", "--root", str(tmp_path), "--json"]) == 1
    [error] = [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] == "E009"]
    assert error["file"] == "machines/order.md" and "'to' is a required property" in error["message"]
    # Without a schema, ubiq still refuses to draw it (W009 at a marker; see the spec).
    from ubiq.state_diagram import facts
    assert [p.message for p in facts(tmp_path / "machines/order.md", Index(load_config(tmp_path)))[2]] == ["a transition needs a `to` state"]
    setup(tmp_path)
    assert main(["check", "--root", str(tmp_path), "--json"]) == 0
    assert not [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] == "E009"]
