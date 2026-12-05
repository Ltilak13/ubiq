"""Characterization of the `:support-table` marker style.

These pin the bytes that the generated support table writes, so that moving its reader
onto `blocks.py` keeps them.
"""

from ubiq import cli
from ubiq.config import load_config
from ubiq.support_check import check_support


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
