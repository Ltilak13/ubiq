"""The costs a check of a large repository pays once, not once per use."""
import json
from pathlib import Path, PurePath

import yaml

from ubiq import records
from ubiq.build import build
from ubiq.globs import Glob
from ubiq.records import _VocabularyLoader
from ubiq.schemas import _TypedLoader, assess_schemas


def test_glob_tests_compare_strings_not_paths(tmp_path, monkeypatch):
    glob = Glob.parse("docs/**/*.md", tmp_path)
    ignore = Glob.parse("docs/old/**", tmp_path)

    calls = []
    real = PurePath.relative_to
    monkeypatch.setattr(PurePath, "relative_to", lambda self, *a, **k: calls.append(a) or real(self, *a, **k))
    assert glob.matches(tmp_path / "docs" / "a" / "b.md")
    assert not glob.matches(tmp_path / "other" / "b.md")
    assert not glob.matches(tmp_path / "docs2" / "b.md")
    assert ignore.covers_dir(tmp_path / "docs" / "old")
    assert ignore.covers_dir(tmp_path / "docs" / "old" / "deep")
    assert not ignore.covers_dir(tmp_path / "docs" / "new")
    assert not calls, "relative_to builds a Path for every test"


def test_yaml_loaders_use_libyaml_when_present():
    if not getattr(yaml, "__with_libyaml__", False):
        return
    assert issubclass(_VocabularyLoader, yaml.CSafeLoader)
    assert issubclass(_TypedLoader, yaml.CSafeLoader)


def test_one_assessment_per_index(tmp_path):
    (tmp_path / "ubiq.yaml").write_text('glossary: ["g/*.md"]\ndocs: ["**/*.md"]\n')
    built = build(tmp_path)
    assert assess_schemas(built.index, built.glossary) is assess_schemas(built.index, built.glossary)


def test_field_refs_reuse_the_parsed_frontmatter(tmp_path, monkeypatch):
    (tmp_path / "g").mkdir()
    (tmp_path / "g" / "t.md").write_text("---\nterm: thing\nid: T1\n---\n\nX.\n")
    (tmp_path / "w.md").write_text("---\nsolves: [T1]\n---\n\nBody.\n")
    (tmp_path / "ubiq.yaml").write_text(
        json.dumps({"glossary": ["g/*.md"], "docs": ["w.md"], "ref_fields": ["solves"]}))
    loads: list[str] = []
    real = records.load_vocabulary_yaml
    monkeypatch.setattr(records, "load_vocabulary_yaml", lambda text: loads.append(text) or real(text))
    build(Path(tmp_path))
    assert sum("solves" in text for text in loads) == 1
