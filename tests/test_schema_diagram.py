"""The public schema diagram and the checked Markdown copy share one schema selection."""

import json

import yaml

from ubiq.cli import main


def configure(root, schemas):
    config = {"docs": ["README.md"],
              "glossary": [{"glob": "people/*.md", "ns": "person"}],
              "schemas": [{"schema": location, "files": [pattern]} for location, pattern in schemas]}
    (root / "ubiq.yaml").write_text(yaml.safe_dump(config))


def output(root, capsys):
    assert main(["schema-diagram", "--root", str(root)]) == 0
    return capsys.readouterr().out


def test_bound_types_fields_and_associations(tmp_path, capsys):
    bindings = [("model.json#/$defs/work", "jobs/*.md"), ("user.json", "people/*.md")]
    configure(tmp_path, bindings)
    # Both a composed external reference and a fragment binding must keep the definitions
    # and relative references from the document that owns them.
    (tmp_path / "model.json").write_text(json.dumps({"$defs": {"work": {
        "allOf": [{"$ref": "common.json"}], "properties": {"subject": True}}}}))
    (tmp_path / "common.json").write_text(json.dumps({"properties": {
        "owner": {"x-ubiq-ref": {"edge": "assigned-to", "ns": "person"}},
        "nested": {"properties": {"peer": {"x-ubiq-ref": {
            "edge": "requires", "ns": "person", "within": "steps"}}}},
        "steps": {"type": "object"}}}))
    (tmp_path / "user.json").write_text('{"$ref":"person-fields.json"}')
    (tmp_path / "person-fields.json").write_text(json.dumps({"properties": {"name": {}, "address": {}}}))
    diagram = output(tmp_path, capsys)
    assert 'class Type1["work"]' in diagram
    assert 'class Type2["user"]' in diagram
    assert 'class Local1["work.steps"]' in diagram
    assert [line for line in diagram.splitlines() if " : +" in line] == [
        "  Type1 : +nested", "  Type1 : +owner", "  Type1 : +steps", "  Type1 : +subject",
        "  Type2 : +address", "  Type2 : +name"]
    assert "Type1 --> Type2 : assigned-to" in diagram
    assert "Type1 --> Local1 : requires" in diagram
    configure(tmp_path, [bindings[1], *bindings])
    assert output(tmp_path, capsys) == diagram


def test_marked_schema_drift(tmp_path, capsys):
    configure(tmp_path, [("model.json", "entry.json")])
    (tmp_path / "entry.json").write_text("{}")
    (tmp_path / "model.json").write_text('{"properties":{"name":{}}}')

    def publish():
        (tmp_path / "README.md").write_text(
            "<!-- ubiq:graph view=schema -->\n```mermaid\n" + output(tmp_path, capsys)
            + "```\n<!-- /ubiq:graph -->\n")

    def warnings():
        assert main(["check", "--root", str(tmp_path), "--json"]) == 0
        return [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] == "W009"]

    publish()
    assert warnings() == []
    (tmp_path / "model.json").write_text('{"properties":{"name":{},"status":{}}}')
    [drift] = warnings()
    assert drift["file"] == "README.md" and drift["line"] == 2
    assert "ubiq schema-diagram" in drift["message"]
    publish()
    assert warnings() == []


def test_invalid_schema_never_prints_a_partial_diagram(tmp_path, capsys):
    configure(tmp_path, [("a.json", "entry.json"), ("z.json", "other.json")])
    (tmp_path / "a.json").write_text("{}")
    (tmp_path / "z.json").write_text('{"$ref":"missing.json"}')
    assert main(["schema-diagram", "--root", str(tmp_path)]) == 1
    message = capsys.readouterr().out
    assert "E008" in message and "classDiagram" not in message



def test_local_anchors_and_dynamic_refs(tmp_path, capsys):
    configure(tmp_path, [("model.json", "work.json")])
    (tmp_path / "model.json").write_text(json.dumps({
        "$defs": {"item": {"$anchor": "Item", "properties": {"name": True}},
                  "link": {"$dynamicAnchor": "Link", "properties": {"target": {
                      "x-ubiq-ref": {"ns": "external", "edge": "refers_to"}}}}},
        "allOf": [{"$ref": "#Item"}, {"$dynamicRef": "#Link"}]}))
    diagram = output(tmp_path, capsys)
    assert "Type1 : +name" in diagram and "Type1 : +target" in diagram
    assert "Type1 --> Namespace1 : refers_to" in diagram


def test_bound_anchor_and_local_collection_are_scoped_to_each_type(tmp_path, capsys):
    configure(tmp_path, [("model.json#Work", "work.json"), ("model.json#Task", "task.json")])
    reference = {"x-ubiq-ref": {"ns": "person", "edge": "assigned_to", "within": "members"}}
    (tmp_path / "model.json").write_text(json.dumps({"$defs": {
        "work": {"$anchor": "Work", "properties": {"owner": reference}},
        "task": {"$anchor": "Task", "properties": {"assignee": reference}},
    }}))
    diagram = output(tmp_path, capsys)
    assert 'class Type1["Task"]' in diagram
    assert 'class Type2["Work"]' in diagram
    assert 'class Local1["Task.members"]' in diagram
    assert 'class Local2["Work.members"]' in diagram
    assert "Type1 --> Local1 : assigned_to" in diagram
    assert "Type2 --> Local2 : assigned_to" in diagram
