"""W035: a property name that is another with `s` or `es` added must be a list of what the other holds."""

import json

import pytest

from ubiq.cli import main

INTEGER = {"type": "integer"}
LIST_OF_INTEGERS = {"type": "array", "items": INTEGER}
WHY = "the plural counts things that the singular is not one of"


def repo(root, schema, fmt="frontmatter", **others):
    """A repository whose one binding is `schema.json`; `others` are more schema files, by name."""
    files = {"schema.json": schema, **others}
    for name, document in files.items():
        (root / name).write_text(json.dumps(document, indent=2) + "\n")
    (root / "records").mkdir()
    (root / "records" / "r0.md").write_text("---\nkind: a\n---\n\n# Record\n")
    (root / "ubiq.yaml").write_text(
        "glossary: []\ndocs: []\nschemas:\n"
        f"  - schema: schema.json\n    files: [\"records/*.md\"]\n    format: {fmt}\n")


def props(**properties):
    return {"type": "object", "properties": properties}


def check(root, capsys):
    status = main(["check", "--root", str(root), "--json"])
    return status, json.loads(capsys.readouterr().out)["diagnostics"]


def w035(root, capsys):
    status, diagnostics = check(root, capsys)
    assert status == 0
    return [(d["file"], d["line"], d["message"]) for d in diagnostics if d["code"] == "W035"]


def line_of(root, name, file="schema.json"):
    lines = (root / file).read_text().splitlines()
    return next(i + 1 for i, row in enumerate(lines) if row.strip().startswith(f'"{name}":'))


def test_a_plural_that_is_a_list_of_its_singular_does_not_warn(tmp_path, capsys):
    repo(tmp_path, props(issue=INTEGER, issues=LIST_OF_INTEGERS,
                         **{"class": {"type": "string"}, "classes": {"type": "array", "items": {"type": "string"}}}))
    assert w035(tmp_path, capsys) == []


def test_a_plural_whose_items_differ_only_in_annotations_does_not_warn(tmp_path, capsys):
    repo(tmp_path, props(
        issue={"type": "integer", "description": "one", "$comment": "c", "examples": [1]},
        issues={"type": "array", "description": "many", "items": {"type": "integer", "title": "n", "default": 1}}))
    assert w035(tmp_path, capsys) == []


def test_a_plural_that_holds_something_else_warns_at_the_plural(tmp_path, capsys):
    repo(tmp_path, props(scenario={"const": True}, scenarios={"type": "array", "items": {"type": "string"}}))
    [(file, line, message)] = w035(tmp_path, capsys)
    assert (file, line) == ("schema.json", line_of(tmp_path, "scenarios"))
    assert "scenarios" in message and "scenario" in message


def test_a_plural_that_is_not_a_list_warns(tmp_path, capsys):
    repo(tmp_path, props(issue=INTEGER, issues=INTEGER))
    [(_, line, _)] = w035(tmp_path, capsys)
    assert line == line_of(tmp_path, "issues")


def test_an_es_plural_is_compared_too(tmp_path, capsys):
    repo(tmp_path, props(match={"type": "string"}, matches={"type": "array", "items": INTEGER}))
    [(_, line, message)] = w035(tmp_path, capsys)
    assert line == line_of(tmp_path, "matches") and "match" in message


def test_names_are_compared_across_schema_files_and_the_message_names_both_files(tmp_path, capsys):
    document = props(scenarios={"type": "array", "items": {"type": "string"}})
    document["allOf"] = [{"$ref": "other.json"}]
    repo(tmp_path, document, **{"other.json": props(scenario={"const": True})})
    [(file, _, message)] = w035(tmp_path, capsys)
    assert file == "schema.json"
    assert "schema.json" in message and "other.json" in message


def test_a_property_is_found_at_every_depth(tmp_path, capsys):
    singular = {"scenario": {"const": True}}
    document = {"type": "object", "properties": {"steps": {"type": "object", "patternProperties": {
        "^[a-z]+$": {"type": "object", "properties": {"rows": {"type": "array", "items": {
            "type": "object", "properties": {**singular, "scenarios": {"type": "string"}}}}}}}}},
        "$defs": {"d": {"oneOf": [{"type": "object", "properties": {"match": {"const": 1},
                                                                       "matches": {"const": 2}}}]}}}
    repo(tmp_path, document)
    messages = [message for _, _, message in w035(tmp_path, capsys)]
    assert len(messages) == 2
    assert any("scenarios" in m for m in messages) and any("matches" in m for m in messages)


def test_a_reason_on_the_property_silences_the_warning(tmp_path, capsys):
    repo(tmp_path, props(scenario={"const": True},
                         scenarios={"type": "array", "items": {"type": "string"}, "x-ubiq-name": WHY}))
    assert w035(tmp_path, capsys) == []


@pytest.mark.parametrize("reason", ["", "   ", 3, True, ["why"], {"why": 1}, None])
def test_a_blank_or_non_string_reason_is_e008(tmp_path, capsys, reason):
    repo(tmp_path, props(scenario={"const": True},
                         scenarios={"type": "array", "items": {"type": "string"}, "x-ubiq-name": reason}))
    status, diagnostics = check(tmp_path, capsys)
    assert status != 0
    [found] = [d for d in diagnostics if d["code"] == "E008"]
    assert "x-ubiq-name" in found["message"] and "non-empty string" in found["message"]






def test_a_ref_to_a_shared_definition_is_not_a_second_property(tmp_path, capsys):
    """`scenarios` is declared once, with its reason; a property that only refers to it is the same property."""
    shared = props(scenario={"const": True},
                   scenarios={"type": "array", "items": {"type": "string"}, "x-ubiq-name": WHY})
    document = props(scenarios={"$ref": "other.json#/properties/scenarios", "description": "again"})
    document["allOf"] = [{"$ref": "other.json"}]
    repo(tmp_path, document, **{"other.json": shared})
    assert w035(tmp_path, capsys) == []


def test_a_ref_to_a_definition_that_is_no_property_is_a_property_of_its_own(tmp_path, capsys):
    document = props(scenario={"const": True}, scenarios={"$ref": "#/$defs/names"})
    document["$defs"] = {"names": {"type": "array", "items": {"type": "string"}}}
    repo(tmp_path, document)
    [(_, line, _)] = w035(tmp_path, capsys)
    assert line == line_of(tmp_path, "scenarios")


def test_a_plural_whose_items_are_a_ref_to_the_singular_does_not_warn(tmp_path, capsys):
    document = props(issue={"$ref": "#/$defs/number"}, issues={"type": "array", "items": {"$ref": "#/$defs/number"}})
    document["$defs"] = {"number": {"type": "integer", "description": "a number"}}
    repo(tmp_path, document)
    assert w035(tmp_path, capsys) == []


def test_a_plural_may_match_any_shape_the_singular_has_somewhere(tmp_path, capsys):
    other = props(issue={"type": "string", "x-ubiq-name": "the plural rule still sees both shapes"})
    document = props(issue=INTEGER, issues={"type": "array", "items": {"type": "string"}})
    document["allOf"] = [{"$ref": "other.json"}]
    repo(tmp_path, document, **{"other.json": other})
    assert w035(tmp_path, capsys) == []


def test_a_property_that_is_named_like_an_annotation_keyword_keeps_its_shape(tmp_path, capsys):
    """A property called `description` is a property, not an annotation, so its shape counts."""
    repo(tmp_path, props(description={"type": "string"}, descriptions={"type": "array", "items": {
        "type": "object", "properties": {"description": {"type": "string"}}}}))
    [(_, line, _)] = w035(tmp_path, capsys)
    assert line == line_of(tmp_path, "descriptions")


def test_a_schema_bound_to_a_data_file_is_not_compared(tmp_path, capsys):
    repo(tmp_path, props(issue=INTEGER, issues=INTEGER), fmt="document")
    (tmp_path / "records" / "r0.md").write_text("kind: a\n")
    assert main(["check", "--root", str(tmp_path), "--json"]) in (0, 1)
    assert [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] == "W035"] == []


def test_a_frontmatter_schema_is_compared_with_the_files_it_references(tmp_path, capsys):
    document = props(scenarios={"type": "array", "items": {"type": "string"}})
    document["allOf"] = [{"$ref": "other.json"}]
    repo(tmp_path, document, **{"other.json": props(scenario={"const": True})})
    [(file, _, message)] = w035(tmp_path, capsys)
    assert file == "schema.json" and "other.json" in message


ONE_OR_MANY = {"oneOf": [INTEGER, LIST_OF_INTEGERS]}


@pytest.mark.parametrize("keyword", ["oneOf", "anyOf"])
def test_a_property_that_takes_a_value_or_a_list_of_it_warns(tmp_path, capsys, keyword):
    repo(tmp_path, props(pr={keyword: [INTEGER, {"type": "array", "items": INTEGER}]}))
    [(file, line, message)] = w035(tmp_path, capsys)
    assert (file, line) == ("schema.json", line_of(tmp_path, "pr"))
    assert "pr" in message and "one value or a list" in message


def test_the_array_may_come_first_and_the_branches_may_be_refs_with_annotations(tmp_path, capsys):
    document = props(pr={"oneOf": [{"type": "array", "items": {"$ref": "#/$defs/n"}, "description": "many"},
                                   {"$ref": "#/$defs/n", "description": "one"}]})
    document["$defs"] = {"n": {"type": "integer", "title": "n"}}
    repo(tmp_path, document)
    [(_, line, _)] = w035(tmp_path, capsys)
    assert line == line_of(tmp_path, "pr")


def test_a_one_of_with_unrelated_branches_does_not_warn(tmp_path, capsys):
    repo(tmp_path, props(
        a={"oneOf": [{"type": "string"}, LIST_OF_INTEGERS]},
        b={"oneOf": [INTEGER, {"type": "string"}]},
        c={"oneOf": [INTEGER, LIST_OF_INTEGERS, {"type": "string"}]},
        d={"oneOf": [LIST_OF_INTEGERS, {"type": "array", "items": {"type": "string"}}]}))
    assert w035(tmp_path, capsys) == []


def test_a_reason_silences_the_one_or_many_rule(tmp_path, capsys):
    repo(tmp_path, props(pr={**ONE_OR_MANY, "x-ubiq-name": "one is the common case"}))
    assert w035(tmp_path, capsys) == []


@pytest.mark.repo
def test_this_repository_reports_no_one_or_many_field_name(repo_check):
    _, report = repo_check
    assert [d for d in report["diagnostics"] if d["code"] == "W035" and "one value or a list" in d["message"]] == []


def lines_of(root, name, file="schema.json"):
    rows = (root / file).read_text().splitlines()
    return [i + 1 for i, row in enumerate(rows) if row.strip().startswith(f'"{name}":')]


def two_files(first, second):
    """A schema with a property of each shape, the second in a file that the first references."""
    document = props(**first)
    document["allOf"] = [{"$ref": "other.json"}]
    return document, {"other.json": props(**second)}


def test_a_name_with_two_shapes_warns_at_the_later_property(tmp_path, capsys):
    document, others = two_files({"label": {"type": "string"}}, {"label": INTEGER})
    repo(tmp_path, document, **others)
    [(file, line, message)] = w035(tmp_path, capsys)
    assert (file, line) == ("other.json", line_of(tmp_path, "label", "other.json"))
    assert "label" in message and "schema.json" in message and "other.json" in message
    assert f"line {line_of(tmp_path, 'label')}" in message


def test_a_name_with_two_shapes_in_one_file_warns_at_the_later_property(tmp_path, capsys):
    repo(tmp_path, props(a={"type": "object", "properties": {"label": {"type": "string"}}}, label=INTEGER))
    [(_, line, _)] = w035(tmp_path, capsys)
    assert line == lines_of(tmp_path, "label")[-1]


def test_a_name_with_one_shape_in_two_schemas_does_not_warn(tmp_path, capsys):
    document, others = two_files({"label": {"type": "string"}}, {"label": {"type": "string"}})
    repo(tmp_path, document, **others)
    assert w035(tmp_path, capsys) == []


def test_shapes_that_differ_only_in_annotations_are_one_shape(tmp_path, capsys):
    document, others = two_files({"label": {"type": "string", "description": "a", "x-ubiq": {"readers": ["people"]}}},
                                 {"label": {"type": "string", "title": "b", "default": "x", "x-ubiq": {"readers": ["people"]}}})
    repo(tmp_path, document, **others)
    assert w035(tmp_path, capsys) == []


def test_every_later_property_with_another_shape_is_reported(tmp_path, capsys):
    repo(tmp_path, props(label={"type": "string"}, a=props(label=INTEGER), b=props(label={"type": "string"}),
                         c=props(label={"type": "boolean"})))
    first, _, _, last = lines_of(tmp_path, "label")
    assert [line for _, line, _ in w035(tmp_path, capsys)] == [lines_of(tmp_path, "label")[1], last] and first


def test_a_reason_takes_the_property_out_of_the_comparison(tmp_path, capsys):
    """The first `label` has a reason, so the two others are compared with each other, and are equal."""
    repo(tmp_path, props(label={"type": "string", "x-ubiq-name": WHY}, a=props(label=INTEGER), b=props(label=INTEGER)))
    assert w035(tmp_path, capsys) == []


def test_a_reason_in_the_middle_leaves_the_others_compared(tmp_path, capsys):
    repo(tmp_path, props(label={"type": "string"}, a=props(label={**INTEGER, "x-ubiq-name": WHY}),
                         b=props(label={"type": "boolean"})))
    [(_, line, _)] = w035(tmp_path, capsys)
    assert line == lines_of(tmp_path, "label")[2]


def test_a_ref_to_a_shared_property_is_not_a_second_shape(tmp_path, capsys):
    document = props(label={"$ref": "other.json#/properties/label", "description": "again"})
    document["allOf"] = [{"$ref": "other.json"}]
    repo(tmp_path, document, **{"other.json": props(label=INTEGER)})
    assert w035(tmp_path, capsys) == []


def test_a_ref_that_only_annotates_a_property_of_its_target_is_not_a_second_shape(tmp_path, capsys):
    review = {"type": "object", "properties": {"by": {"type": "string"}, "note": {"type": "string"}}}
    document = props(review={"$ref": "other.json#/properties/review",
                             "properties": {"by": {"x-ubiq-constant": "one owner signs"}}},
                     by={"type": "string"})
    repo(tmp_path, document, **{"other.json": props(review=review)})
    assert w035(tmp_path, capsys) == []


def test_a_ref_whose_sibling_changes_a_property_of_its_target_is_a_second_shape(tmp_path, capsys):
    review = {"type": "object", "properties": {"by": {"type": "string"}}}
    document = props(review={"$ref": "other.json#/properties/review", "properties": {"by": {"type": "integer"}}})
    repo(tmp_path, document, **{"other.json": props(review=review)})
    assert sorted(message.split(" (")[0] for _, _, message in w035(tmp_path, capsys)) == [
        "property by", "property review"]


def test_a_property_that_narrows_another_under_a_condition_is_not_a_second_shape(tmp_path, capsys):
    document = props(label={"enum": ["a", "b"]})
    document["allOf"] = [{"if": {"properties": {"label": {"const": "a"}}, "required": ["label"]},
                          "then": {"properties": {"label": {"const": "a"}}},
                          "else": {"properties": {"label": {"enum": ["b"]}}}}]
    repo(tmp_path, document)
    assert w035(tmp_path, capsys) == []


def test_a_property_called_then_is_still_a_property(tmp_path, capsys):
    repo(tmp_path, props(then={"type": "string"}, a=props(then=INTEGER)))
    [(_, line, _)] = w035(tmp_path, capsys)
    assert line == lines_of(tmp_path, "then")[1]


@pytest.mark.repo
def test_this_repository_reports_no_field_name_warning(repo_check):
    _, report = repo_check
    assert [d for d in report["diagnostics"] if d["code"] == "W035"] == []


@pytest.mark.repo
def test_this_repository_reports_no_plural_field_name(repo_check):
    _, report = repo_check
    assert [d for d in report["diagnostics"] if d["code"] == "W035"] == []
