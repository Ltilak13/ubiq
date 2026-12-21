"""Step field-link-edits of plan view-sync: a changed field-link label carries back to its field."""
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
import yaml
from conftest import git

from ubiq.cli import main
from ubiq.config import load_config
from ubiq.field_edits import LINK, Cannot, Rewritten, assign, relabel
from ubiq.index import Index
from ubiq.scan import label_text

SCHEMA = {"type": "object", "properties": {
    "pct": {"type": "integer"}, "code": {"type": "string"}, "tags": {"type": "array", "items": {"type": "string"}}}}
RECORD = "---\nname: discount\npct: 10\ncode: '10'\ntags: [a, b]\n---\n\nThe discount is [10](#pct) percent.\n"
OTHER = "# Prices\n\nA [10](record.md#pct) percent discount, code [*10*](record.md#code), for [a, b](record.md#tags).\n"


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        status = main(list(argv))
    return status, out.getvalue(), err.getvalue()


def repository(root: Path, *, commit: bool = True) -> tuple[Path, Path]:
    (root / "ubiq.yaml").write_text("docs: ['*.md']\nschemas:\n  - schema: schema.json\n"
                                    "    files: ['record.md']\n    format: frontmatter\n")
    (root / "schema.json").write_text(json.dumps(SCHEMA))
    record, other = root / "record.md", root / "other.md"
    record.write_text(RECORD)
    other.write_text(OTHER)
    assert run("check", "--root", str(root))[0] == 0
    if commit:
        git(root, "init", "-q")
        git(root, "add", ".")
        git(root, "commit", "-q", "-m", "baseline")
    return record, other


def front(path: Path) -> dict:
    return yaml.safe_load(path.read_text().split("---\n")[1])


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new, 1))


def test_a_changed_label_updates_its_field_typed_through_the_schema(tmp_path):
    record, other = repository(tmp_path)
    edit(record, "[10](#pct)", "[15](#pct)")
    before = record.read_text(), other.read_text()
    status, out, err = run("sync", "--root", str(tmp_path))
    assert status == 1, out + err
    assert (record.read_text(), other.read_text()) == before, "a dry run wrote"
    assert "-pct: 10\n+pct: 15\n" in out
    assert "+A [15](record.md#pct) percent discount" in out  # the other view, in the same run
    assert run("sync", "--root", str(tmp_path), "--write")[0] == 0
    assert front(record)["pct"] == 15
    assert "A [15](record.md#pct) percent" in other.read_text()
    assert run("check", "--root", str(tmp_path))[0] == 0
    written = record.read_text(), other.read_text()
    status, out, _ = run("sync", "--root", str(tmp_path), "--write")
    assert status == 0 and out == ""
    assert (record.read_text(), other.read_text()) == written


def test_a_label_of_a_string_field_stays_a_string(tmp_path):
    record, other = repository(tmp_path)
    edit(other, "[*10*](record.md#code)", "[*15*](record.md#code)")
    assert run("sync", "--root", str(tmp_path), "--write")[0] == 0
    assert front(record)["code"] == "15"
    assert 'code: "15"\n' in record.read_text()


def test_a_label_of_a_list_field_becomes_its_items(tmp_path):
    record, other = repository(tmp_path)
    edit(other, "[a, b](record.md#tags)", "[a, b, c](record.md#tags)")
    assert run("sync", "--root", str(tmp_path), "--write")[0] == 0
    assert front(record)["tags"] == ["a", "b", "c"]


def test_a_changed_value_rewrites_every_label_and_keeps_its_emphasis(tmp_path):
    record, other = repository(tmp_path)
    edit(record, "code: '10'", "code: '20'")
    assert run("sync", "--root", str(tmp_path), "--write")[0] == 0
    assert "code [*20*](record.md#code)" in other.read_text()
    assert front(record)["code"] == "20"


@pytest.mark.parametrize("raw, value, label", [
    ("*x*", "]", "*\\]*"),                # a bracket is escaped inside kept emphasis
    ("*x*", "\\[", "*\\\\\\[*"),          # and so is a backslash
    ("x", "__init__", "\\__init__"),      # a leading mark would read as emphasis
    ("x", "`a`", "\\`a`"),                # or as a code span
    ("*x*", "*a*", "*\\*a**"),
    ("`x`", "*a*", "`*a*`"),              # a code span shows marks as written
    ("`x`", "a]", "a\\]"),                # but cannot hold an escape, so the span goes
    ("x", "snake_case", "snake_case"),    # a mark the reader keeps is left alone
])
def test_a_rewritten_label_is_one_link_label_that_reads_as_the_value(raw, value, label):
    assert relabel(raw, value) == label
    assert LINK.fullmatch(f"[{label}](#f)")
    assert label_text(label) == value


def test_a_value_that_looks_like_emphasis_is_escaped_and_the_next_run_changes_nothing(tmp_path):
    record, other = repository(tmp_path)
    edit(other, "[*10*](record.md#code)", "[10](record.md#code) or [*10*](record.md#code)")
    git(tmp_path, "commit", "-q", "-am", "plain label")
    edit(record, "code: '10'", "code: '__init__'")
    assert run("sync", "--root", str(tmp_path), "--write")[0] == 0
    assert "code [\\__init__](record.md#code) or [*__init__*](record.md#code)" in other.read_text()
    assert run("check", "--root", str(tmp_path))[0] == 0
    before = other.read_text()
    status, out, _ = run("sync", "--root", str(tmp_path), "--write")
    assert (status, out, other.read_text()) == (0, "", before)


def test_a_label_and_a_value_that_both_changed_conflict_and_nothing_is_written(tmp_path):
    record, other = repository(tmp_path)
    edit(record, "[10](#pct)", "[15](#pct)")
    edit(record, "pct: 10", "pct: 12")
    before = record.read_text(), other.read_text()
    for argv in ((), ("--write",)):
        status, out, err = run("sync", "--root", str(tmp_path), *argv)
        assert status == 2, out + err
        assert "record.md:8: conflict: the label '15' and pct '12' in record.md both changed since HEAD" in err
        assert out == ""
    assert (record.read_text(), other.read_text()) == before


def test_two_labels_changed_to_different_text_are_reported(tmp_path):
    record, other = repository(tmp_path)
    edit(record, "[10](#pct)", "[15](#pct)")
    edit(other, "[10](record.md#pct)", "[16](record.md#pct)")
    status, _, err = run("sync", "--root", str(tmp_path), "--write")
    assert status == 2
    assert "the labels of pct in record.md changed to different text (15, 16)" in err
    assert front(record)["pct"] == 10


def test_without_a_commit_the_field_wins(tmp_path):
    record, _ = repository(tmp_path, commit=False)
    edit(record, "[10](#pct)", "[15](#pct)")
    assert run("sync", "--root", str(tmp_path), "--write")[0] == 0
    assert front(record)["pct"] == 10
    assert "[10](#pct)" in record.read_text()


@pytest.mark.parametrize("text, label, expected", [
    ("---\npct: 10  # percent\nx: 1\n---\n", "15", "---\npct: 15\nx: 1\n---\n"),
    ("---\ntags:\n  - a\nx: 1\n---\n", "a, b", "---\ntags: [a, b]\nx: 1\n---\n"),
    ("---\npct: 10\n---\n", "fifteen", None),     # the schema types pct as an integer
    ("---\nother: 1\n---\n", "15", None),         # no such top-level field
])
def test_a_field_is_assigned_in_place_or_not_at_all(tmp_path, text, label, expected):
    repository(tmp_path, commit=False)
    name = "tags" if "tags" in text else "pct"
    got = assign(Index(load_config(tmp_path)), tmp_path / "record.md", name, label)(text)
    assert (got.text if isinstance(got, Rewritten) else None) == expected


def test_a_field_that_cannot_be_rewritten_says_why(tmp_path):
    repository(tmp_path, commit=False)
    edit = assign(Index(load_config(tmp_path)), tmp_path / "record.md", "pct", "5")
    assert edit("no frontmatter") == Cannot("no frontmatter")
    assert edit("---\ntags: [a]\n---\n") == Cannot("pct is not a top-level field")


NESTED_RECORD = "---\nname: discount\nlimits:\n  max: 5\n---\n\nThe limit is [5](#limits.max).\n"


def nested_repository(root: Path) -> tuple[Path, Path]:
    record, other = repository(root, commit=False)
    record.write_text(NESTED_RECORD)
    other.write_text("A cap of [5](record.md#limits.max).\n")
    assert run("check", "--root", str(root))[0] == 0
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "baseline")
    return record, other


def test_a_changed_nested_field_rewrites_its_labels(tmp_path):
    record, other = nested_repository(tmp_path)
    edit(record, "max: 5", "max: 7")
    assert run("sync", "--root", str(tmp_path), "--write")[0] == 0
    assert "The limit is [7](#limits.max)." in record.read_text()
    assert "A cap of [7](record.md#limits.max)." in other.read_text()
    assert run("check", "--root", str(tmp_path))[0] == 0


def test_an_edited_nested_label_is_reported_and_writes_nothing(tmp_path):
    record, other = nested_repository(tmp_path)
    edit(other, "[5](record.md#limits.max)", "[9](record.md#limits.max)")
    before = record.read_text(), other.read_text()
    status, out, err = run("sync", "--root", str(tmp_path), "--write")
    assert status == 2, out + err
    assert "nested field is not written back" in err
    assert (record.read_text(), other.read_text()) == before


def declaring_repository(root: Path) -> tuple[Path, Path]:
    """A record whose `pct` field the prose declares: both links say 10, the frontmatter lacks it."""
    record, other = repository(root)
    edit(record, "pct: 10\n", "")
    return record, other


def test_a_field_link_declares_its_missing_field_as_an_integer_through_the_schema(tmp_path):
    record, other = declaring_repository(tmp_path)
    assert run("check", "--root", str(tmp_path))[0] != 0  # E013 for the missing field
    before = record.read_text(), other.read_text()
    status, out, err = run("sync", "--root", str(tmp_path))
    assert status == 1, out + err
    assert (record.read_text(), other.read_text()) == before, "a dry run wrote"
    assert "+pct: 10\n" in out and '"10"' not in out
    assert run("sync", "--root", str(tmp_path), "--write")[0] == 0
    assert front(record)["pct"] == 10 and isinstance(front(record)["pct"], int)
    assert record.read_text().split("---\n")[1].splitlines()[-1] == "pct: 10", "appended as the last field"
    assert "[10](#pct)" in record.read_text() and "[10](record.md#pct)" in other.read_text()
    assert run("check", "--root", str(tmp_path))[0] == 0
    written = record.read_text(), other.read_text()
    status, out, _ = run("sync", "--root", str(tmp_path), "--write")
    assert status == 0 and out == ""
    assert (record.read_text(), other.read_text()) == written


def test_two_links_to_a_missing_field_with_different_labels_are_reported_and_nothing_is_written(tmp_path):
    record, other = declaring_repository(tmp_path)
    edit(other, "[10](record.md#pct)", "[11](record.md#pct)")
    before = record.read_text(), other.read_text()
    for argv in ((), ("--write",)):
        status, out, err = run("sync", "--root", str(tmp_path), *argv)
        assert status == 2, out + err
        assert "the labels of pct in record.md, which has no pct yet, are different text (10, 11)" in err
        assert out == ""
    assert (record.read_text(), other.read_text()) == before


def test_a_field_no_schema_defines_is_not_declared_and_stays_an_error(tmp_path):
    record, _other = repository(tmp_path)
    edit(record, "[10](#pct)", "[10](#pcnt)")
    before = record.read_text()
    status, out, err = run("sync", "--root", str(tmp_path), "--write")
    assert status == 0 and out == ""
    assert record.read_text() == before
    status, out, err = run("check", "--root", str(tmp_path))
    assert status != 0 and "E013" in out + err


def test_a_label_the_schema_rejects_for_the_missing_field_is_reported(tmp_path):
    record, other = declaring_repository(tmp_path)
    edit(record, "[10](#pct)", "[ten](#pct)")
    edit(other, "[10](record.md#pct)", "[ten](record.md#pct)")
    before = record.read_text()
    status, out, err = run("sync", "--root", str(tmp_path), "--write")
    assert status == 2, out + err
    assert "no form of 'ten' fits pct" in err
    assert record.read_text() == before


def test_a_link_from_another_document_alone_declares_the_field(tmp_path):
    record, _other = declaring_repository(tmp_path)
    edit(record, "[10](#pct)", "10")
    assert run("sync", "--root", str(tmp_path), "--write")[0] == 0
    assert front(record)["pct"] == 10
    assert run("check", "--root", str(tmp_path))[0] == 0
