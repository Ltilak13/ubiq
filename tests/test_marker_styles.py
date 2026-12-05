"""Characterization of the `:support-table` and `:start`/`:end` marker styles.

These pin the bytes that each generated block writes and the blocks each reader accepts,
so that moving a reader onto `blocks.py` keeps them.
"""

from test_field_values import check
from test_ubiq import make_repo

from ubiq import cli
from ubiq.adoption import replace_block
from ubiq.config import load_config
from ubiq.support_check import check_support

README_LINK = "[A feature.](glossary/feature.md#summary)\n"


def membership(diags):
    return [d for d in diags if d["code"] == "E015"]


def test_support_table_bytes_are_replaced_between_its_markers(tmp_path, capsys):
    guide = tmp_path / "guide.md"
    guide.write_text("# Guide\n\n<!-- ubiq:support-table -->\nstale\n<!-- /ubiq:support-table -->\nafter\n")
    (tmp_path / "ubiq.yaml").write_text(
        "glossary: []\ndocs: []\nsupport:\n  records: '.ubiq/support/*.md'\n  table: guide.md\n")
    record = tmp_path / ".ubiq/support/python-3.12.md"
    record.parent.mkdir(parents=True)
    record.write_text("---\nname: python-3.12\nruntime: python\nversion: '3.12'\n"
                      "status: supported\neol: 2028-10-31\nreason: Current.\n---\n")
    capsys.readouterr()
    assert cli.main(["support", "--root", str(tmp_path)]) == 0
    table = capsys.readouterr().out
    assert table.startswith("<!-- ubiq:support-table -->\n| Runtime |")
    assert table.endswith("<!-- /ubiq:support-table -->\n")

    assert cli.main(["support", "--root", str(tmp_path), "--write"]) == 0
    assert guide.read_text() == "# Guide\n\n" + table + "after\n"
    assert not [d for d in check_support(load_config(tmp_path)) if "support table" in d.message]


def test_adoption_section_bytes_are_replaced_between_its_markers():
    text = "# T\n\n<!-- ubiq:adoption:start -->\nold\n<!-- ubiq:adoption:end -->\n\ntail\n"
    assert replace_block(text, "| a |\n| b |") == (
        "# T\n\n<!-- ubiq:adoption:start -->\n| a |\n| b |\n<!-- ubiq:adoption:end -->\n\ntail\n")
    assert replace_block(text, "") == (
        "# T\n\n<!-- ubiq:adoption:start -->\n\n<!-- ubiq:adoption:end -->\n\ntail\n")
    for bad in ("# no markers\n", text + text):
        try:
            replace_block(bad, "x")
        except ValueError as exc:
            assert str(exc) == "expected exactly one ordered adoption marker pair"
        else:
            raise AssertionError(f"accepted {bad!r}")


def test_readme_sections_accept_indented_standalone_markers_outside_comments(tmp_path, capsys):
    record = "---\nterm: feature\nreadme: README.md\nsummary: A feature.\n---\n"
    section = "<!-- ubiq:readme:start -->\n" + README_LINK + "<!-- ubiq:readme:end -->\n"
    make_repo(tmp_path, {"feature.md": record}, {"README.md": "# R\n\n  " + section}, 'docs: ["README.md"]\n')
    _, diags = check(tmp_path, capsys)
    assert membership(diags) == []

    make_repo(tmp_path, {"feature.md": record},
              {"README.md": "# R\n\n<!--\n" + section + "-->\n"}, 'docs: ["README.md"]\n')
    _, diags = check(tmp_path, capsys)
    assert [d["file"] for d in membership(diags)] == ["glossary/feature.md"]
