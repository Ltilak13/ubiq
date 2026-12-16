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


# A table whose marker names its source record once: every row is an edge of that record.
SOURCE = '<!-- ubiq:check source=work edges="Needs=requires" complete=true -->'
SOURCE_HEAD = ["| When you | Needs |", "| --- | --- |"]


def check_source(root, capsys, rows, marker=SOURCE):
    return check_table(root, capsys, table(rows, marker, SOURCE_HEAD))


def test_a_fixed_source_rows_resolve_and_ignore_links_to_non_records(tmp_path, capsys):
    rows = ["| Plan | [alpha](alpha.md) |",
            "| Read | [the config](../ubiq.yaml), [the schema](../schema.json) |",
            "| Both | first, beta |",
            "| Prose | [alpha](alpha.md) and [beta](beta.md) or [the spec](../ubiq.yaml) |"]
    assert check_source(tmp_path, capsys, rows) == []
    # `source=self` is the record of the file that holds the table.
    own = ['<!-- ubiq:check source=self edges="Needs=requires" -->', *SOURCE_HEAD, "| One | alpha |",
           "<!-- /ubiq:check -->"]
    (tmp_path / "g/work.md").write_text(GOOD.replace("Work.", "\n".join(own)))
    _, report = run(tmp_path, capsys, "check")
    assert errors(report, "W023") == []


def test_a_fixed_source_row_with_an_edge_the_record_lacks_is_reported_at_the_row(tmp_path, capsys):
    repo(tmp_path, GOOD, features=("alpha", "beta", "gamma"))
    rows = ["| Plan | alpha, beta |", "| Other | [gamma](gamma.md), alpha |"]
    [found] = check_source(tmp_path, capsys, rows)
    assert found["line"] == 9
    assert "no requires edge from goal:work to feature:gamma" in found["message"]


def test_a_fixed_source_complete_reports_a_missing_target_at_the_marker(tmp_path, capsys):
    [found] = check_source(tmp_path, capsys, ["| Plan | alpha |", "| Read | |"])
    assert found["line"] == 5
    assert "missing requires edge from goal:work to feature:beta" in found["message"]
    # Without `complete`, the table may show some of the edges.
    assert check_source(tmp_path, capsys, ["| Plan | alpha |"], SOURCE.replace(" complete=true", "")) == []


def test_a_source_with_a_record_or_without_one_is_an_unreadable_table(tmp_path, capsys):
    both = SOURCE.replace("source=work", "record=When source=work")
    unknown = SOURCE.replace("source=work", "source=nobody")
    neither = SOURCE.replace("source=work ", "")
    fields = SOURCE.replace("edges=", 'fields="Needs=status" edges=')
    rows = ["| Plan | alpha, beta |"]
    for marker, words in [(both, "both"), (unknown, "nobody"), (neither, "record= or source="),
                          (fields, "fields")]:
        [found] = check_source(tmp_path, capsys, rows, marker)
        assert found["line"] == 5 and found["message"].startswith("checked table: ") and words in found["message"]
    # `self` needs a file that defines a record: a document with no frontmatter has none.
    (tmp_path / "f/demo.md").write_text(table(rows, SOURCE.replace("source=work", "source=self"), SOURCE_HEAD))
    _, report = run(tmp_path, capsys, "check")
    [found] = errors(report, "W023")
    assert found["file"] == "f/demo.md" and found["line"] == 1 and "no record" in found["message"]


def test_as_table_is_the_default_and_another_structures_attribute_is_unreadable(tmp_path, capsys):
    explicit = MARKER.replace("record=Record", "as=table record=Record")
    assert check_table(tmp_path, capsys, table(["| alpha | shipped | ann, bo | | |"], explicit)) == []
    [found] = check_table(tmp_path, capsys, table(["| alpha | shipped | ann, bo | | |"],
                                                  MARKER.replace("record=Record", "record=Record edge=requires")))
    assert found["line"] == 5 and "attribute 'edge' does not apply to as=table" in found["message"]
