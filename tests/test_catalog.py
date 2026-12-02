import json
import re
from pathlib import Path
from unittest.mock import patch

import pytest

from ubiq.build import build
from ubiq.check import run_checks
from ubiq.config import InvalidConfig, load_config


def catalog_repo(root, records, items, suffix="json"):
    glossary = root / "glossary"
    glossary.mkdir()
    for name, frontmatter in records.items():
        (glossary / name).write_text(f"---\n{frontmatter}\n---\nDefinition.\n")
    catalog = root / f"catalog.{suffix}"
    catalog.write_text(json.dumps({"skills": items}))
    (root / "ubiq.yaml").write_text(
        'glossary: ["glossary/*.md"]\ndocs: []\ncatalogs:\n'
        f'  - file: catalog.{suffix}\n    cover: ["glossary/*.md"]\n')
    return catalog


def errors(root):
    built = build(root)
    return [d for d in built.diagnostics + run_checks(built.glossary, built.refs,
                                                      built.config.external_id_patterns)
            if d.is_error]


def test_catalog_ids_aliases_and_names_share_coverage_resolution(tmp_path):
    catalog_repo(tmp_path, {
        "id.md": "term: session\nid: T1",
        "alias.md": "term: attempt\naliases: [try]",
        "qualified.md": "term: pitch\nns: game",
        "other.md": "term: pitch\nns: sales",
    }, ["T1", "try", "game:pitch", "sales:pitch"])
    assert errors(tmp_path) == []


def test_catalog_ambiguous_name_covers_neither_record(tmp_path):
    catalog_repo(tmp_path, {
        "game.md": "term: pitch\nns: game",
        "sales.md": "term: pitch\nns: sales",
    }, ["pitch"])
    diags = errors(tmp_path)
    assert [d.code for d in diags].count("E003") == 1
    assert [d.code for d in diags].count("E007") == 2


def test_catalog_id_precedence_does_not_cover_same_named_record(tmp_path):
    catalog_repo(tmp_path, {
        "id.md": "term: session\nid: T1",
        "name.md": "term: T1",
    }, ["T1"])
    diags = errors(tmp_path)
    assert len(diags) == 1 and diags[0].code == "E007"
    assert "core:t1" in diags[0].message


def test_catalog_duplicate_id_covers_neither_record(tmp_path):
    catalog_repo(tmp_path, {
        "a.md": "term: session\nid: T1",
        "b.md": "term: inning\nid: T1",
    }, ["T1"])
    codes = [d.code for d in errors(tmp_path)]
    assert codes.count("E001") == 1
    assert codes.count("E003") == 1
    assert codes.count("E007") == 2


def test_catalog_is_read_once_per_build(tmp_path):
    catalog = catalog_repo(tmp_path, {"s.md": "term: session"}, ["session"])
    original = Path.read_text
    reads = []

    def read(path, *args, **kwargs):
        if path == catalog:
            reads.append(path)
        return original(path, *args, **kwargs)

    with patch.object(Path, "read_text", read):
        assert errors(tmp_path) == []
    assert reads == [catalog]


def test_catalog_yaml_uses_same_resolution(tmp_path):
    catalog = catalog_repo(tmp_path, {"s.md": "term: session\nid: T1"}, [], "yaml")
    catalog.write_text("skills:\n  - T1\n")
    assert errors(tmp_path) == []


def test_invalid_catalog_content_is_diagnostic(tmp_path):
    catalog = catalog_repo(tmp_path, {"s.md": "term: session"}, [])
    for content in (b"{", b"\xff", b'{"skills": {}}'):
        catalog.write_bytes(content)
        diags = errors(tmp_path)
        assert len(diags) == 1 and diags[0].code == "E005"


def test_unreadable_catalog_is_diagnostic(tmp_path):
    catalog = catalog_repo(tmp_path, {"s.md": "term: session"}, [])
    original = Path.read_text

    def read(path, *args, **kwargs):
        if path == catalog:
            raise PermissionError("catalog permission denied")
        return original(path, *args, **kwargs)

    with patch.object(Path, "read_text", read):
        diags = errors(tmp_path)
    assert len(diags) == 1 and diags[0].code == "E005"
    assert "catalog permission denied" in diags[0].message


def items_repo(root, manifest, items):
    glossary = root / "glossary"
    glossary.mkdir()
    (glossary / "s.md").write_text("---\nterm: session\nid: T1\n---\nDefinition.\n")
    (root / "catalog.json").write_text(json.dumps(manifest))
    (root / "ubiq.yaml").write_text(
        'glossary: ["glossary/*.md"]\ndocs: []\ncatalogs:\n'
        f'  - file: catalog.json\n    items: "{items}"\n')


def test_jsonpath_items_select_values_from_object_arrays(tmp_path):
    items_repo(tmp_path, {"plugins": [{"name": "T1"}, {"version": "1"}]}, "plugins[*].name")
    assert errors(tmp_path) == []


def test_jsonpath_items_accept_root_prefix(tmp_path):
    items_repo(tmp_path, {"capabilities": {"skills": [{"id": "T1", "path": "p"}]}},
               "$.capabilities.skills[*].id")
    assert errors(tmp_path) == []


def test_jsonpath_items_unresolved_value_is_e006(tmp_path):
    items_repo(tmp_path, {"plugins": [{"name": "nope"}]}, "plugins[*].name")
    assert [d.code for d in errors(tmp_path)] == ["E006"]


def test_jsonpath_items_non_string_value_names_catalog_and_path(tmp_path):
    items_repo(tmp_path, {"plugins": [{"name": {"x": 1}}]}, "plugins[*].name")
    diags = errors(tmp_path)
    assert [d.code for d in diags] == ["E005"]
    assert "catalog.json" in diags[0].message and "plugins[*].name" in diags[0].message


def test_jsonpath_items_must_select_an_array(tmp_path):
    items_repo(tmp_path, {"plugins": {}}, "plugins[*].name")
    diags = errors(tmp_path)
    assert [d.code for d in diags] == ["E005"]
    assert "plugins[*].name" in diags[0].message


@pytest.mark.parametrize("items", [
    "plugins[?@.name]", "plugins[0:2].name", "plugins[0].name", "$..name",
    "plugins[*]..name", "plugins['name']", "$", "a..b",
])
def test_unsupported_items_syntax_is_config_error(tmp_path, items):
    items_repo(tmp_path, {"plugins": []}, items)
    with pytest.raises(InvalidConfig, match=re.escape(f"catalogs[0].items: '{items}'")):
        load_config(tmp_path)


def test_jsonpath_items_selecting_nothing_is_e005(tmp_path):
    items_repo(tmp_path, {"plugins": [{"name": "T1"}]}, "plugins[*].nmae")
    diags = errors(tmp_path)
    assert [d.code for d in diags] == ["E005"]
    assert "plugins[*].nmae selected no values" in diags[0].message
