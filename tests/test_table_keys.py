"""No two rows of a generated or checked table share a key (W028)."""

from pathlib import Path

import pytest
from test_tracking import GOOD, errors, repo, run

from ubiq.checked import table_keys

ROOT = Path(__file__).resolve().parents[1]
HOST = "---\nname: demo\n---\n\n"


def found(text):
    """The message and line of each repeated key in the marked tables of `text`."""
    return [hit for block, key in table_keys.table_blocks(text) for hit in table_keys.duplicates(block, key)]


def table(marker, rows, close=None):
    close = close or f"<!-- /ubiq:{marker.split()[1].removeprefix('ubiq:')} -->"
    return "\n".join([marker, *rows, close]) + "\n"


def test_a_repeated_first_column_is_reported_at_the_later_row():
    rows = ["| Code | Name |", "| --- | --- |", "| `W021` | proposed-goal |", "| `W022` | proposed-decision |",
            "| `W021` | reference-block |"]
    text = table("<!-- ubiq:reference view=diagnostics -->", rows)
    assert found(text) == [("table row repeats the key Code=`W021` of line 4", 6)]
    # The same rows with distinct codes are fine.
    assert found(text.replace("`W021` | reference-block", "`W024` | reference-block")) == []


def test_a_declared_key_of_several_columns_allows_a_repeated_first_column():
    rows = ["| Runtime | Version | Status |", "| --- | --- | --- |", "| Python | 3.11 | supported |",
            "| Python | 3.12 | supported |"]
    marker = '<!-- ubiq:check record=Runtime key="Runtime, Version" -->'
    assert found(table(marker, rows)) == []
    assert found(table(marker, [*rows, "| Python | 3.12 | dropped |"])) == [
        ("table row repeats the key Runtime=Python, Version=3.12 of line 5", 6)]
    # Without key=, the first column alone is the key.
    assert [line for _, line in found(table("<!-- ubiq:check record=Runtime -->", rows))] == [5]
    # A key column that the table lacks is reported at the marker.
    assert found(table('<!-- ubiq:check record=Runtime key="Runtime,Release" -->', rows)) == [
        ("key column 'Release' is not a column of the table", 1)]


def test_generated_blocks_pairs_and_the_support_table_use_their_own_key():
    rows = ["| A | B |", "| --- | --- |", "| x | 1 |", "| x | 2 |"]
    for marker, close in [("<!-- ubiq:related target=v1 edge=introduced_in -->", None),
                          ("<!-- ubiq:schema-table schema=s.yaml -->", None),
                          ("<!-- ubiq:adoption:start -->", "<!-- ubiq:adoption:end -->")]:
        assert [line for _, line in found(table(marker, rows, close))] == [5], marker
    support = ["| Runtime | Version | Status |", "| --- | --- | --- |", "| Python | 3.11 | x |", "| Python | 3.12 | x |"]
    assert found(table("<!-- ubiq:support-table -->", support)) == []


def test_lists_unmarked_tables_fenced_markers_and_unclosed_blocks_are_not_checked():
    rows = ["| A |", "| --- |", "| x |", "| x |"]
    text = "\n".join([
        "\n".join(rows),                                                              # unmarked
        "````md\n" + table("<!-- ubiq:check record=A -->", rows) + "````",            # an example
        table("<!-- ubiq:reference view=commands -->", ["- x", "- x"]),               # a list
        "<!-- ubiq:check record=A -->\n" + "\n".join(rows),                           # never closed
    ])
    assert found(text) == []


def test_check_reports_w028_in_a_repository(tmp_path, capsys):
    repo(tmp_path, GOOD)
    rows = ["| Record | Note |", "| --- | --- |", "| alpha | one |", "| alpha | two |"]
    (tmp_path / "f/demo.md").write_text(HOST + table("<!-- ubiq:check record=Record -->", rows))
    _, report = run(tmp_path, capsys, "check")
    assert [(d["file"], d["line"]) for d in errors(report, "W028")] == [("f/demo.md", 9)]


@pytest.mark.repo
def test_no_marked_table_in_this_repository_repeats_a_key(capsys):
    _, report = run(ROOT, capsys, "check")
    assert errors(report, "W028") == []
    # The support matrix repeats its first column, so its key must be the pair.
    guide = (ROOT / "docs/guide.md").read_text()
    [(block, key)] = [(b, k) for b, k in table_keys.table_blocks(guide) if k]
    assert key == ("Runtime", "Version")
    assert sum(line.startswith("| Python") for line in block.body) > 1
