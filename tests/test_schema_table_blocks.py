"""W021: a schema's field table in a document is generated from the schema and checked."""
import json
from pathlib import Path

import pytest
import yaml

from ubiq.build import check
from ubiq.cli import main
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.schema_diagram import SCHEMA_TABLE, generate_table

ROOT = Path(__file__).resolve().parent.parent
MARKER = "<!-- ubiq:schema-table schema=model.json -->"
HEADER = "| Field | Type | Required | Expected values | Description | Links to |"


def configure(root):
    config = {"docs": ["README.md"],
              "schemas": [{"schema": "model.json", "files": ["jobs/*.yaml"]},
                          {"schema": "other.json", "files": ["people/*.yaml"]}]}
    (root / "ubiq.yaml").write_text(yaml.safe_dump(config))
    (root / "model.json").write_text(json.dumps({
        "required": ["name"],
        "properties": {"name": {"type": "string", "description": "What it is called."},
                       "state": {"enum": ["open", "done"]}}}))
    (root / "other.json").write_text('{"properties": {"nickname": {}}}')
    (root / "jobs").mkdir()
    (root / "jobs/a.yaml").write_text("name: a\n")
    (root / "people").mkdir()
    (root / "people/b.yaml").write_text("nickname: b\n")


def write_doc(root, body, marker=MARKER):
    (root / "README.md").write_text(f"# Doc\n\n{marker}\n{body}<!-- /ubiq:schema-table -->\n")


def warnings(root, capsys):
    capsys.readouterr()  # what an earlier command printed
    assert main(["check", "--root", str(root), "--json"]) == 0
    return [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] == "W021"]


def test_the_block_holds_the_field_table_of_the_one_schema_it_names(tmp_path, capsys):
    configure(tmp_path)
    write_doc(tmp_path, "old\n")
    assert main(["maps", "--root", str(tmp_path), "--write"]) == 0
    lines = (tmp_path / "README.md").read_text().splitlines()
    assert lines[2:] == [
        MARKER, HEADER, "| --- | --- | --- | --- | --- | --- |",
        "| `name` | string | yes | | What it is called. | |",
        "| `state` | | no | one of `open`, `done` | | |",
        "<!-- /ubiq:schema-table -->"]
    assert generate_table("model.json", Index(load_config(tmp_path))) == lines[3:-1]
    assert warnings(tmp_path, capsys) == []


def test_a_stale_block_is_reported_at_its_marker_and_maps_write_repairs_it(tmp_path, capsys):
    configure(tmp_path)
    write_doc(tmp_path, "old\n")
    [stale] = warnings(tmp_path, capsys)
    assert stale["file"] == "README.md" and stale["line"] == 3
    assert "schema table model.json is out of date" in stale["message"]
    assert "ubiq maps --write" in stale["message"]
    assert main(["maps", "--root", str(tmp_path), "--write"]) == 0
    assert warnings(tmp_path, capsys) == []
    # A change to the schema makes the block stale again.
    (tmp_path / "model.json").write_text('{"properties": {"name": {}}}')
    [stale] = warnings(tmp_path, capsys)
    assert stale["line"] == 3
    assert main(["maps", "--root", str(tmp_path), "--write"]) == 0
    assert "`state`" not in (tmp_path / "README.md").read_text()


def test_a_marker_in_a_fenced_block_is_an_example(tmp_path, capsys):
    configure(tmp_path)
    text = f"# Doc\n\n```markdown\n{MARKER}\nold\n<!-- /ubiq:schema-table -->\n```\n"
    (tmp_path / "README.md").write_text(text)
    assert warnings(tmp_path, capsys) == []
    assert main(["maps", "--root", str(tmp_path), "--write"]) == 2  # nothing to generate
    assert (tmp_path / "README.md").read_text() == text


@pytest.mark.parametrize("marker, message", [
    ("<!-- ubiq:schema-table -->", "missing attribute schema="),
    ("<!-- ubiq:schema-table path=model.json -->", "unknown attribute"),
    ("<!-- ubiq:schema-table schema=missing.json -->", "no bound schema missing.json"),
])
def test_a_block_that_selects_no_bound_schema_is_reported(tmp_path, capsys, marker, message):
    configure(tmp_path)
    write_doc(tmp_path, "old\n", marker)
    [problem] = warnings(tmp_path, capsys)
    assert problem["line"] == 3 and message in problem["message"]


def test_a_block_without_a_closing_marker_is_reported(tmp_path, capsys):
    configure(tmp_path)
    (tmp_path / "README.md").write_text(f"# Doc\n\n{MARKER}\n| Field |\n")
    [problem] = warnings(tmp_path, capsys)
    assert "no closing <!-- /ubiq:schema-table --> marker" in problem["message"]


def test_a_schema_with_no_fields_says_so(tmp_path):
    configure(tmp_path)
    (tmp_path / "model.json").write_text("{}")
    assert generate_table("model.json", Index(load_config(tmp_path))) == ["No top-level fields."]


@pytest.mark.repo
def test_the_decisions_readme_holds_the_current_decision_field_table():
    readme = ROOT / "docs/decisions/README.md"
    [block] = SCHEMA_TABLE.parse(readme.read_text())
    assert block.attrs == {"schema": ".ubiq/schemas/decision.yaml"}
    assert block.body == generate_table(".ubiq/schemas/decision.yaml", Index(load_config(ROOT)))
    assert [d for d in check(ROOT).diagnostics if d.code == "W021"] == []


@pytest.mark.repo
def test_every_decision_field_says_what_it_means():
    schema = yaml.safe_load((ROOT / ".ubiq/schemas/decision.yaml").read_text())
    silent = [name for name, node in schema["properties"].items() if not node.get("description")]
    assert silent == []
