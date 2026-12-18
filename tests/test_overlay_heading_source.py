"""Overlays whose `source:` names a heading, so a section of a document is a record."""

import json

from ubiq.cli import main
from ubiq.config import load_config
from ubiq.index import Index


def check_json(root, capsys):
    status = main(["check", "--root", str(root), "--json"])
    return status, json.loads(capsys.readouterr().out)


def write(root, files, config="docs: [README.md]\n"):
    for name, body in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(body)
    (root / "ubiq.yaml").write_text(config)


CONCEPTS = "# Concepts\n\n## Discovery\n\nFinding records.\n\n## Linking\n\nJoining them.\n"


def test_heading_source_defines_a_record_named_after_the_heading(tmp_path, capsys):
    write(tmp_path, {
        "README.md": "Start with [[discovery]].\n",
        "CONCEPTS.md": CONCEPTS,
        ".ubiq/overlays/discovery.md": "---\nsource: CONCEPTS.md#discovery\n---\n",
    })
    status, result = check_json(tmp_path, capsys)
    assert status == 0 and result["terms"] == 1 and result["errors"] == 0


def test_link_to_the_heading_resolves_to_its_section_record(tmp_path, capsys):
    write(tmp_path, {
        "README.md": "See [finding](CONCEPTS.md#discovery), [joining](CONCEPTS.md#linking),"
                     " and the [whole file](CONCEPTS.md).\n",
        "CONCEPTS.md": CONCEPTS,
        ".ubiq/overlays/discovery.md": "---\nsource: CONCEPTS.md#discovery\n---\n",
        ".ubiq/overlays/linking.md": "---\nsource: CONCEPTS.md#Linking\nterm: joining\n---\n",
    })
    status, result = check_json(tmp_path, capsys)
    assert result["terms"] == 2 and result["diagnostics"] == [] and status == 0


def test_heading_source_naming_no_heading_is_e005(tmp_path, capsys):
    write(tmp_path, {
        "README.md": "Ordinary.\n",
        "CONCEPTS.md": CONCEPTS,
        ".ubiq/overlays/ghost.md": "---\nsource: CONCEPTS.md#ghost\n---\n",
    })
    status, result = check_json(tmp_path, capsys)
    [diag] = result["diagnostics"]
    assert status == 1 and diag["code"] == "E005" and "#ghost" in diag["message"]


def test_two_overlays_on_one_heading_are_e005(tmp_path, capsys):
    write(tmp_path, {
        "README.md": "Ordinary.\n",
        "CONCEPTS.md": CONCEPTS,
        ".ubiq/overlays/a.md": "---\nsource: CONCEPTS.md#discovery\n---\n",
        ".ubiq/overlays/b.md": "---\nsource: CONCEPTS.md#Discovery\n---\n",
    })
    status, result = check_json(tmp_path, capsys)
    assert status == 1 and [d["code"] for d in result["diagnostics"]] == ["E005"]


def test_a_section_record_and_its_file_record_resolve_apart(tmp_path, capsys):
    write(tmp_path, {
        "README.md": "See [concepts](CONCEPTS.md) and [finding](CONCEPTS.md#discovery).\n",
        "CONCEPTS.md": "---\nterm: concepts\n---\n" + CONCEPTS,
        ".ubiq/overlays/discovery.md": "---\nsource: CONCEPTS.md#discovery\n---\n",
    }, config='glossary: ["CONCEPTS.md"]\ndocs: [README.md]\n')
    status, result = check_json(tmp_path, capsys)
    assert result["terms"] == 2 and result["diagnostics"] == [] and status == 0


def test_a_section_record_does_not_take_its_files_ownership(tmp_path):
    from ubiq.graph import owners
    from ubiq.records import assemble_glossary

    skill = tmp_path / "skills/grill/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_text("---\nname: grill\n---\n# Grill\n\n## Usage\n\nAsk.\n")
    (skill.parent / "notes.md").write_text("Notes.\n")
    overlay = tmp_path / ".ubiq/overlays/usage.md"
    overlay.parent.mkdir(parents=True)
    overlay.write_text("---\nsource: skills/grill/SKILL.md#usage\nterm: grill usage\n---\n")
    glossary = assemble_glossary(tmp_path, [(skill, ("name",), "skill", "skills", None)],
                                 [overlay], ("term",), index=Index(load_config(tmp_path)))
    owner = owners(glossary, tmp_path)
    assert [t.term for t in glossary.terms] == ["grill", "grill usage"]
    assert owner(skill).term == "grill" and owner(skill.parent / "notes.md").term == "grill"
