"""`ubiq new` writes a stub that the bound schema accepts once its listed gaps are filled."""

import json
from pathlib import Path

import pytest
import yaml

from ubiq.cli import main
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.new import NewError, binding_for, stub, write

SCHEMA = """{
  "type": "object",
  "required": ["name", "status", "question", "decided", "options", "outcome"],
  "properties": {
    "name": {"type": "string"},
    "status": {"enum": ["proposed", "accepted"]},
    "question": {"type": "integer", "minimum": 1},
    "decided": {"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"},
    "options": {"type": "array"},
    "outcome": {"type": "array"},
    "closes": {"type": "boolean"}
  },
  "additionalProperties": false
}"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "decision.json").write_text(SCHEMA, encoding="utf-8")
    (tmp_path / "ubiq.yaml").write_text(
        'schemas:\n  - schema: "decision.json"\n    files: ["decisions/[0-9]*.md"]\n    format: frontmatter\n',
        encoding="utf-8")
    return tmp_path


def test_stub_takes_required_fields_from_the_bound_schema_and_lists_what_remains(repo: Path):
    text, todo = stub(Index(load_config(repo)), repo / "decisions" / "0001-rule-language.md")
    assert text == ("---\nname: rule-language\nstatus: proposed\nquestion: 0\ndecided: TODO\noptions: []\noutcome: []\n---\n\n"
                    "# 0001-rule-language\n")
    assert [item.split(":")[0] for item in todo] == ["decided", "question"]


def test_new_creates_the_file_and_never_overwrites_it(repo: Path, capsys):
    assert main(["new", "decisions/0002-x.md", "--root", str(repo)]) == 0
    out = capsys.readouterr().out
    assert "created decisions/0002-x.md" in out and "fill in decided" in out
    created = repo / "decisions" / "0002-x.md"
    created.write_text("mine", encoding="utf-8")
    assert main(["new", "decisions/0002-x.md", "--root", str(repo)]) == 1
    assert created.read_text(encoding="utf-8") == "mine"


def test_a_path_no_binding_selects_is_refused(repo: Path):
    with pytest.raises(NewError, match="found 0"):
        write(Index(load_config(repo)), repo / "notes" / "a.md")
    assert not (repo / "notes").exists()


def test_a_fixed_file_name_takes_its_record_name_from_the_directory(repo: Path):
    (repo / "ubiq.yaml").write_text(
        'schemas:\n  - schema: "decision.json"\n    files: ["skills/*/SKILL.md"]\n    format: frontmatter\n',
        encoding="utf-8")
    text, _ = stub(Index(load_config(repo)), repo / "skills" / "demo" / "SKILL.md")
    assert "name: demo\n" in text and text.endswith("# demo\n")


def test_track_work_starts_a_new_record_file_with_the_documented_command(repo: Path):
    skill = (Path(__file__).parent.parent / "skills" / "track-work" / "SKILL.md").read_text(encoding="utf-8")
    assert "run `ubiq new PATH`" in skill
    assert main(["new", "decisions/0003-documented.md", "--root", str(repo)]) == 0


def test_a_yaml_schema_gives_the_same_stub_as_its_json_form(repo: Path):
    expected = stub(Index(load_config(repo)), repo / "decisions" / "0004-yaml.md")
    (repo / "decision.yaml").write_text(yaml.safe_dump(json.loads(SCHEMA), sort_keys=False), encoding="utf-8")
    (repo / "decision.json").unlink()
    (repo / "ubiq.yaml").write_text(
        'schemas:\n  - schema: "decision.yaml"\n    files: ["decisions/[0-9]*.md"]\n    format: frontmatter\n',
        encoding="utf-8")
    assert stub(Index(load_config(repo)), repo / "decisions" / "0004-yaml.md") == expected


def test_this_repository_stubs_a_decision_from_its_yaml_schema():
    root = Path(__file__).parent.parent
    cfg = load_config(root)
    assert binding_for(cfg, root / "docs" / "decisions" / "9999-demo.md").schema == ".ubiq/schemas/decision.yaml"
    text, todo = stub(Index(cfg), root / "docs" / "decisions" / "9999-demo.md")
    assert text.startswith("---\nname: demo\n") and todo
