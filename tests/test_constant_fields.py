"""W018: a frontmatter schema field with one value in every record that sets it holds no information."""

import json

from ubiq.cli import main

SCHEMA = {
    "type": "object",
    "properties": {
        "kind": {"type": "string"},
        "owner": {"type": "string"},
        "fixed": {"const": True},
        "single": {"enum": ["only"]},
        "flag": {"type": "boolean", "default": False},
        "mark": {"type": "boolean", "default": False},
        "label": {"type": "string", "default": "x"},
        "steps": {"type": "object", "patternProperties": {"^[a-z]+$": {
            "type": "object", "properties": {"priority": {"type": "string"}}}}},
        "links": {"type": "array", "items": {"type": "object", "properties": {"to": {"type": "string"}}}},
    },
}


def repo(root, *records):
    (root / "schema.json").write_text(json.dumps(SCHEMA))
    (root / "records").mkdir()
    for i, frontmatter in enumerate(records):
        (root / "records" / f"r{i}.md").write_text(f"---\n{frontmatter}---\n\n# Record {i}\n")
    (root / "ubiq.yaml").write_text(
        "glossary: []\ndocs: []\nschemas:\n"
        "  - schema: schema.json\n    files: [\"records/*.md\"]\n    format: frontmatter\n")


def w018(root, capsys):
    assert main(["check", "--root", str(root), "--json"]) == 0
    diagnostics = json.loads(capsys.readouterr().out)["diagnostics"]
    return [(d["file"], d["line"], d["message"]) for d in diagnostics if d["code"] == "W018"]


def test_a_field_with_one_value_in_every_record_that_sets_it_warns_at_the_first(tmp_path, capsys):
    repo(tmp_path, "owner: a\nkind: guide\n", "kind: guide\n", "owner: b\n", "kind: guide\n")
    [(file, line, message)] = w018(tmp_path, capsys)
    assert (file, line) == ("records/r0.md", 3)
    assert message == ('field kind is "guide" in all 3 records of schema.json that set it, '
                       "so it holds no information")


def test_a_field_with_two_values_or_set_by_one_record_does_not_warn(tmp_path, capsys):
    repo(tmp_path, "kind: guide\nowner: a\n", "kind: policy\n")
    assert w018(tmp_path, capsys) == []


def test_a_field_whose_schema_fixes_its_value_does_not_warn(tmp_path, capsys):
    """Setting a `const` or one-item `enum` field is the information, so its one value is expected."""
    repo(tmp_path, "fixed: true\nsingle: only\n", "fixed: true\nsingle: only\n", "kind: a\n")
    assert w018(tmp_path, capsys) == []


def test_a_nested_field_counts_each_file_as_one_record(tmp_path, capsys):
    """Two steps of one file are one record, so their shared value does not warn alone; a second
    file with the same value does, under a field path with `*` for any key and `[]` for each item."""
    repo(tmp_path, "steps:\n  a: {priority: P1}\n  b: {priority: P1}\nlinks: [{to: x}, {to: x}]\n")
    assert w018(tmp_path, capsys) == []
    (tmp_path / "records" / "r1.md").write_text(
        "---\nsteps:\n  c: {priority: P1}\nlinks: [{to: x}]\n---\n")
    assert sorted(message.split(" is ")[0] for _, _, message in w018(tmp_path, capsys)) == [
        "field links[].to", "field steps.*.priority"]
    (tmp_path / "records" / "r1.md").write_text("---\nsteps:\n  c: {priority: P2}\n---\n")
    assert w018(tmp_path, capsys) == []


def test_a_boolean_that_holds_its_default_does_not_warn_but_one_that_departs_from_it_does(tmp_path, capsys):
    repo(tmp_path, "flag: false\nmark: true\nlabel: x\n", "flag: false\nmark: true\nlabel: x\n")
    assert sorted(message.split(" is ")[0] for _, _, message in w018(tmp_path, capsys)) == [
        "field label", "field mark"]


def test_a_value_that_departs_from_the_default_while_a_record_omits_the_field_does_not_warn(tmp_path, capsys):
    """The record that omits the field takes its default, so the field has two values across the records."""
    repo(tmp_path, "mark: true\nlabel: y\nkind: a\n", "mark: true\nlabel: y\nkind: b\n", "kind: c\n")
    assert w018(tmp_path, capsys) == []
    (tmp_path / "records" / "r2.md").write_text("---\nmark: true\nlabel: y\n---\n")
    assert sorted(message.split(" is ")[0] for _, _, message in w018(tmp_path, capsys)) == [
        "field label", "field mark"]
