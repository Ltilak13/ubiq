"""W018: a frontmatter schema field with one value in every record that sets it holds no information."""

import json

import pytest

from ubiq.cli import main
from ubiq.config import InvalidConfig, load_config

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


def repo(root, *records, min_records=None, schema=None):
    """A repository whose records bind to `schema` (SCHEMA by default); `min_records` sets
    `constant_fields.min_records` in ubiq.yaml, and None leaves the default."""
    (root / "schema.json").write_text(json.dumps(SCHEMA if schema is None else schema))
    (root / "records").mkdir()
    for i, frontmatter in enumerate(records):
        (root / "records" / f"r{i}.md").write_text(f"---\n{frontmatter}---\n\n# Record {i}\n")
    setting = "" if min_records is None else f"constant_fields:\n  min_records: {min_records}\n"
    (root / "ubiq.yaml").write_text(
        "glossary: []\ndocs: []\nschemas:\n"
        "  - schema: schema.json\n    files: [\"records/*.md\"]\n    format: frontmatter\n" + setting)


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
    repo(tmp_path, "steps:\n  a: {priority: P1}\n  b: {priority: P1}\nlinks: [{to: x}, {to: x}]\n", min_records=2)
    assert w018(tmp_path, capsys) == []
    (tmp_path / "records" / "r1.md").write_text(
        "---\nsteps:\n  c: {priority: P1}\nlinks: [{to: x}]\n---\n")
    assert sorted(message.split(" is ")[0] for _, _, message in w018(tmp_path, capsys)) == [
        "field links[].to", "field steps.*.priority"]
    (tmp_path / "records" / "r1.md").write_text("---\nsteps:\n  c: {priority: P2}\n---\n")
    assert w018(tmp_path, capsys) == []


def test_a_boolean_that_holds_its_default_does_not_warn_but_one_that_departs_from_it_does(tmp_path, capsys):
    repo(tmp_path, "flag: false\nmark: true\nlabel: x\n", "flag: false\nmark: true\nlabel: x\n", min_records=2)
    assert sorted(message.split(" is ")[0] for _, _, message in w018(tmp_path, capsys)) == [
        "field label", "field mark"]


def test_a_value_that_departs_from_the_default_while_a_record_omits_the_field_does_not_warn(tmp_path, capsys):
    """The record that omits the field takes its default, so the field has two values across the records."""
    repo(tmp_path, "mark: true\nlabel: y\nkind: a\n", "mark: true\nlabel: y\nkind: b\n", "kind: c\n")
    assert w018(tmp_path, capsys) == []
    (tmp_path / "records" / "r2.md").write_text("---\nmark: true\nlabel: y\n---\n")
    assert sorted(message.split(" is ")[0] for _, _, message in w018(tmp_path, capsys)) == [
        "field label", "field mark"]


def test_a_field_that_fewer_than_three_records_set_does_not_warn_by_default(tmp_path, capsys):
    """Decision 0049: two records of a young collection agree by chance, so the default
    `constant_fields.min_records` is 3."""
    repo(tmp_path, "kind: guide\n", "kind: guide\n")
    assert w018(tmp_path, capsys) == []
    (tmp_path / "records" / "r2.md").write_text("---\nkind: guide\n---\n")
    assert [message.split(" is ")[0] for _, _, message in w018(tmp_path, capsys)] == ["field kind"]


@pytest.mark.parametrize("min_records, warns", [(2, True), (4, False)])
def test_constant_fields_min_records_sets_how_many_records_must_set_a_field(tmp_path, capsys, min_records, warns):
    repo(tmp_path, "kind: guide\n", "kind: guide\n", "kind: guide\nowner: a\n", min_records=min_records)
    assert bool(w018(tmp_path, capsys)) is warns


@pytest.mark.parametrize("setting", [
    "constant_fields:\n  min_records: 1\n",
    "constant_fields:\n  min_records: 0\n",
    "constant_fields:\n  min_records: \"3\"\n",
    "constant_fields:\n  min_records: 2.5\n",
    "constant_fields:\n  min_records: true\n",
    "constant_fields:\n  records: 3\n",
    "constant_fields: 3\n",
])
def test_a_threshold_below_two_or_not_a_whole_number_is_invalid(tmp_path, setting):
    (tmp_path / "ubiq.yaml").write_text(setting)
    with pytest.raises(InvalidConfig, match=r"^constant_fields"):
        load_config(tmp_path)


def _annotated(reason):
    """SCHEMA with `x-ubiq-constant: reason` on `owner` and on the nested `steps.*.priority`."""
    schema = json.loads(json.dumps(SCHEMA))
    schema["properties"]["owner"]["x-ubiq-constant"] = reason
    schema["properties"]["steps"]["patternProperties"]["^[a-z]+$"]["properties"]["priority"][
        "x-ubiq-constant"] = reason
    return schema


def test_a_field_whose_schema_gives_a_constant_reason_does_not_warn(tmp_path, capsys):
    """Decision 0049: `x-ubiq-constant` says why a field has one value by policy, beside the field."""
    records = [f"owner: a\nkind: guide\nsteps:\n  {step}: {{priority: P1}}\n" for step in "abc"]
    repo(tmp_path, *records, schema=_annotated("One owner signs every record."))
    assert [message.split(" is ")[0] for _, _, message in w018(tmp_path, capsys)] == ["field kind"]


@pytest.mark.parametrize("reason", ["", "   ", 3, None, ["why"], {"why": "x"}])
def test_an_empty_or_non_string_constant_reason_is_e008(tmp_path, capsys, reason):
    repo(tmp_path, "owner: a\n", schema=_annotated(reason))
    assert main(["check", "--root", str(tmp_path), "--json"]) == 1
    [message] = [d["message"] for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] == "E008"]
    assert "x-ubiq-constant" in message and "owner" in message and "non-empty string" in message


def test_a_constant_reason_off_an_object_property_is_e008(tmp_path, capsys):
    schema = json.loads(json.dumps(SCHEMA))
    schema["properties"]["links"]["items"]["x-ubiq-constant"] = "Every link is the same."
    repo(tmp_path, "owner: a\n", schema=schema)
    assert main(["check", "--root", str(tmp_path), "--json"]) == 1
    [message] = [d["message"] for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] == "E008"]
    assert "x-ubiq-constant" in message and "links[]" in message and "property" in message


def test_a_constant_reason_on_a_field_with_two_values_is_a_stale_w018_at_the_annotation(tmp_path, capsys):
    """A second value makes the reason false, at any number of records, so W018 asks to remove it."""
    schema = {"type": "object", "properties": {"kind": {"type": "string"},
                                               "owner": {"type": "string", "x-ubiq-constant": "One owner."}}}
    repo(tmp_path, "owner: a\n", "owner: b\n", schema=schema)
    (tmp_path / "schema.json").write_text(json.dumps(schema, indent=2))
    [(file, line, message)] = w018(tmp_path, capsys)
    assert file == "schema.json"
    assert (tmp_path / "schema.json").read_text().splitlines()[line - 1].strip().startswith('"x-ubiq-constant"')
    assert message == ("field owner of schema.json has 2 values in the 2 records that set it, so its "
                       "x-ubiq-constant reason is stale; remove the annotation")
    (tmp_path / "records" / "r1.md").write_text("---\nowner: a\n---\n")
    assert w018(tmp_path, capsys) == []
