"""Hand-written tables behind `<!-- ubiq:check -->`, checked row by row against the records (W023)."""

from test_tracking import GOOD, errors, repo, run

MARKER = '<!-- ubiq:check record=Record fields="Status=status,Owners=owners" edges="Needs=requires" -->'
HEAD = ["| Record | Status | Owners | Needs | Note |", "| --- | --- | :-: | --- | --- |"]


def table(rows, marker=MARKER, head=HEAD):
    return "\n".join([marker, *head, *rows, "<!-- /ubiq:check -->"]) + "\n"


def check_table(root, capsys, text):
    """The W023 of a repository whose `f/demo.md` holds `text` from line 5."""
    if not (root / "f").exists():
        repo(root, GOOD)
    (root / "f/alpha.md").write_text(
        "---\nname: alpha\naliases: [first]\nstatus: shipped\nowners: [ann, bo]\nstable: true\n---\n")
    (root / "f/demo.md").write_text("---\nname: demo\n---\n\n" + text)
    _, report = run(root, capsys, "check")
    return errors(report, "W023")


def test_rows_resolve_records_field_values_and_edges(tmp_path, capsys):
    rows = ["| [the goal](../g/work.md) |  |  | [alpha](alpha.md), `feature:beta` | free text \\| here |",
            "| first | `shipped` | bo, ann |  | an empty edge cell claims nothing |",
            "| **feature:beta** | | | | |"]
    assert check_table(tmp_path, capsys, table(rows)) == []


def test_a_boolean_field_is_written_as_yaml_writes_it(tmp_path, capsys):
    marker = '<!-- ubiq:check record=Record fields="Stable=stable" -->'
    head = ["| Record | Stable |", "| --- | --- |"]
    assert check_table(tmp_path, capsys, table(["| alpha | true |"], marker, head)) == []
    [wrong] = check_table(tmp_path, capsys, table(["| alpha | false |"], marker, head))
    assert "stable of feature:alpha is 'true', not 'false'" in wrong["message"]


def test_a_wrong_value_a_missing_edge_and_an_unknown_record_point_at_their_rows(tmp_path, capsys):
    rows = ["| alpha | planned | ann, bo | work | |",
            "| missing | shipped | | | |",
            "| work | | ann | alpha, [nothing](../ubiq.yaml) | |"]
    found = check_table(tmp_path, capsys, table(rows))
    assert [(d["file"], d["line"]) for d in found] == [("f/demo.md", n) for n in (8, 8, 9, 10, 10)]
    messages = [d["message"] for d in found]
    assert "status of feature:alpha is 'shipped', not 'planned'" in messages[0]
    assert "no requires edge from feature:alpha to goal:work" in messages[1]
    assert "missing" in messages[2]
    assert "owners of goal:work is '', not 'ann'" in messages[3]
    assert "../ubiq.yaml" in messages[4] and "no record" in messages[4]


def test_complete_reports_a_recorded_edge_that_the_row_omits(tmp_path, capsys):
    marker = '<!-- ubiq:check record=Record edges="Needs=requires" complete=true -->'
    head = ["| Record | Needs |", "| --- | --- |"]
    assert check_table(tmp_path, capsys, table(["| work | alpha, beta |", "| alpha | |"], marker, head)) == []
    [missing] = check_table(tmp_path, capsys, table(["| alpha | |", "| work | first |"], marker, head))
    assert missing["line"] == 9
    assert "missing requires edge from goal:work to feature:beta" in missing["message"]
    # Without `complete`, a row may show some of its record's edges.
    assert check_table(tmp_path, capsys, table(["| work | first |"], marker.replace(" complete=true", ""), head)) == []


def test_an_unreadable_table_is_reported_and_a_fenced_marker_is_an_example(tmp_path, capsys):
    good = table(["| alpha | shipped | | | |"])
    text = "\n".join([
        "````md\n" + table(["| missing | | | | |"]) + "````",                        # an example
        table(["| missing | | | | |"]).replace("ubiq:check", "ubiq:example"),         # another marker
        "| missing | unmarked |\n| --- | --- |\n",
        good.replace("record=Record", "record=Name"),                                 # line 21
        good.replace("Needs=requires", "Wants=requires"),                             # line 27
        good.replace("Status=status", "Status"),                                      # line 33
        good.replace(HEAD[0], "Some prose."),                                         # line 39
        good.replace("| alpha | shipped | | | |", "| alpha | shipped |"),             # row on line 48
        MARKER + "\n" + "\n".join(HEAD) + "\n",                                       # line 51, never closed
    ])
    found = check_table(tmp_path, capsys, text)
    assert [d["line"] for d in found] == [21, 27, 33, 39, 48, 51]
    for d, words in zip(found, ["no column 'Name'", "no column 'Wants'", "Status", "one table", "5 cells",
                                "no closing"]):
        assert d["message"].startswith("checked table: ") and words in d["message"], d


def test_the_same_column_cannot_be_mapped_twice(tmp_path, capsys):
    marker = '<!-- ubiq:check record=Record fields="Record=name" -->'
    [found] = check_table(tmp_path, capsys, table(["| alpha |"], marker, ["| Record |", "| --- |"]))
    assert found["line"] == 5 and "'Record' is mapped twice" in found["message"]
