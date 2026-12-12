"""W021: the command and feature lists in the docs are generated and checked."""
from pathlib import Path

from ubiq.build import check
from ubiq.cli import main, parser
from ubiq.reference_blocks import REFERENCE, generate

ROOT = Path(__file__).resolve().parent.parent


def test_every_subcommand_is_in_the_generated_command_list():
    names = {line.split("`")[1].removeprefix("ubiq ") for line in generate("commands", ROOT / "docs/guide.md")[2:]}
    choices = next(a.choices for a in parser()._actions if hasattr(a, "choices") and a.choices)
    assert names == set(choices)


def test_repository_docs_hold_current_reference_blocks():
    views = {block.attrs["view"] for doc in ("docs/guide.md", "docs/features.md")
             for block in REFERENCE.parse((ROOT / doc).read_text())}
    assert views == {"commands", "features"}
    assert [d for d in check(ROOT).diagnostics if d.code == "W021"] == []


def test_a_stale_block_is_reported_and_write_repairs_it(tmp_path, capsys):
    (tmp_path / "ubiq.yaml").write_text("docs: ['*.md']\n")
    doc = tmp_path / "doc.md"
    doc.write_text("# Doc\n\n<!-- ubiq:reference view=commands -->\nold\n<!-- /ubiq:reference -->\n")
    assert [d.code for d in check(tmp_path).diagnostics] == ["W021"]
    assert main(["reference", "--root", str(tmp_path), "--write"]) == 0
    assert "| `ubiq check` |" in doc.read_text()
    assert [d for d in check(tmp_path).diagnostics if d.code == "W021"] == []
