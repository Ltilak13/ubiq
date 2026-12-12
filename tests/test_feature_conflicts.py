"""`conflicts_with` declares a semantic clash between features, on both sides (decision 0004)."""
import json
from pathlib import Path

import pytest

from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / ".ubiq/schemas"


def feature(name: str, conflicts: str = "") -> str:
    field = f"conflicts_with: [{conflicts}]\n" if conflicts else ""
    return (f"---\nname: {name}\nrequires: []\n{field}codes: []\nconfig: []\n"
            f"docs: docs/{name}.md\nsummary: The {name} feature.\n---\n\n{name}.\n")


@pytest.fixture
def repository(tmp_path):
    from test_field_readers import copy_feature_schema
    copy_feature_schema(tmp_path)
    for name in ("primitives.yaml", "tracking.yaml"):
        (tmp_path / name).write_bytes((SCHEMAS / name).read_bytes())
    (tmp_path / "ubiq.yaml").write_text(
        'glossary: [{glob: "features/*.md", term_field: name, ns: feature}]\n'
        'docs: ["features/*.md"]\n'
        'schemas: [{schema: feature.yaml, files: ["features/*.md"], format: frontmatter}]\n'
    )
    (tmp_path / "features").mkdir()
    return tmp_path


def check(root: Path, capsys) -> tuple[int, list[dict]]:
    """The exit status and the errors: a lone feature is also an orphan term (W001)."""
    status = main(["check", "--root", str(root), "--json"])
    return status, [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["severity"] == "error"]


def test_a_one_sided_conflicts_with_fails_check(repository, capsys):
    (repository / "features/prose.md").write_text(feature("prose", "rewrite"))
    (repository / "features/rewrite.md").write_text(feature("rewrite"))
    status, diagnostics = check(repository, capsys)
    assert status == 1
    assert [(d["code"], d["file"], d["line"], d["message"]) for d in diagnostics] == [
        ("E009", "features/prose.md", 4, ("conflicts_with: prose names rewrite, but rewrite does not name "
         "prose; declare conflicts_with on both records"))]

    (repository / "features/rewrite.md").write_text(feature("rewrite", "prose"))
    assert check(repository, capsys) == (0, [])


def test_a_conflict_must_name_a_feature(repository, capsys):
    (repository / "features/prose.md").write_text(feature("prose", "missing"))
    status, diagnostics = check(repository, capsys)
    assert status == 1
    assert [d["code"] for d in diagnostics] == ["E006"]
