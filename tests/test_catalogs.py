"""A catalog derives its items from a glob and keeps hand-written entries for exceptions."""

import json

import pytest

from ubiq.build import build
from ubiq.check import run_checks
from ubiq.config import InvalidConfig, load_config


def repo(root, config, skills=("alpha", "beta"), catalog=None):
    for name in skills:
        add_skill(root, name)
    (root / "ubiq.yaml").write_text(
        'glossary:\n  - glob: "skills/*/SKILL.md"\n    term_field: name\n    ns: skill\n'
        "docs: []\ncatalogs:\n" + config)
    if catalog is not None:
        (root / "catalog.json").write_text(json.dumps(catalog))


def add_skill(root, name):
    folder = root / "skills" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SKILL.md").write_text(f"---\nname: {name}\n---\nA skill.\n")


def problems(root):
    built = build(root)
    return [d for d in built.diagnostics + run_checks(built.glossary, built.refs,
                                                      built.config.external_id_patterns)
            if d.is_error]


GLOB = '  - glob: "skills/*/SKILL.md"\n'


def test_catalog_items_derive_from_a_glob(tmp_path):
    repo(tmp_path, GLOB)
    built = build(tmp_path)
    listed = sorted(r.target for r in built.refs if r.kind == "catalog")
    assert listed == ["skill:alpha", "skill:beta"]
    assert problems(tmp_path) == []


def test_a_new_file_under_the_glob_needs_no_catalog_edit(tmp_path):
    repo(tmp_path, GLOB)
    before = (tmp_path / "ubiq.yaml").read_text()
    add_skill(tmp_path, "gamma")
    built = build(tmp_path)
    assert "skill:gamma" in {r.target for r in built.refs if r.kind == "catalog"}
    assert problems(tmp_path) == []
    assert (tmp_path / "ubiq.yaml").read_text() == before


def test_a_glob_that_matches_no_file_is_an_error(tmp_path):
    repo(tmp_path, '  - glob: "skills/*/SKILL.mdx"\n')
    diags = problems(tmp_path)
    assert [d.code for d in diags] == ["E005"]
    assert "skills/*/SKILL.mdx" in diags[0].message and "matches no file" in diags[0].message


def test_a_hand_written_entry_adds_a_record_outside_the_glob(tmp_path):
    repo(tmp_path, GLOB + "    file: catalog.json\n", catalog={"skills": ["delta"]})
    (tmp_path / "glossary").mkdir()
    (tmp_path / "glossary/delta.md").write_text("---\nterm: delta\n---\nA record.\n")
    config = (tmp_path / "ubiq.yaml").read_text().replace(
        "glossary:\n", 'glossary:\n  - "glossary/*.md"\n')
    (tmp_path / "ubiq.yaml").write_text(config)
    built = build(tmp_path)
    assert sorted(r.target for r in built.refs if r.kind == "catalog") == [
        "delta", "skill:alpha", "skill:beta"]
    assert problems(tmp_path) == []


def test_a_hand_written_entry_with_no_record_is_still_e006(tmp_path):
    repo(tmp_path, GLOB + "    file: catalog.json\n", catalog={"skills": ["missing"]})
    assert [d.code for d in problems(tmp_path)] == ["E006"]


def test_a_matched_file_that_defines_no_record_is_e006(tmp_path):
    repo(tmp_path, '  - glob: "docs/*.md"\n')
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/plain.md").write_text("No frontmatter.\n")
    diags = problems(tmp_path)
    assert [d.code for d in diags] == ["E006"]
    assert "docs/plain.md" in diags[0].message


def test_a_path_catalog_lists_every_matched_file(tmp_path):
    repo(tmp_path, '  - glob: "skills/*/SKILL.md"\n    term: path\n')
    assert problems(tmp_path) == []


def test_a_glob_catalog_takes_no_cover(tmp_path):
    repo(tmp_path, GLOB + '    cover: ["skills/*/SKILL.md"]\n')
    with pytest.raises(InvalidConfig, match="cover"):
        load_config(tmp_path)


def test_a_catalog_needs_a_file_or_a_glob(tmp_path):
    repo(tmp_path, "  - term: basename\n")
    with pytest.raises(InvalidConfig, match="file or a glob"):
        load_config(tmp_path)
