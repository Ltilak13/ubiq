"""A frontmatter plain scalar that a ` #` comment cuts short (W033)."""

from pathlib import Path

import pytest
from test_tracking import errors, run

from ubiq import frontmatter_comments
from ubiq.config import load_config
from ubiq.index import Index

ROOT = Path(__file__).resolve().parents[1]


def found(root, text, name="a.md"):
    """(line, message) of each W033 in a file `name` of `root` that holds `text`."""
    path = root / name
    path.write_text(text)
    return [(d.line, d.message) for d in frontmatter_comments.check([path], Index(load_config(root)))]


def test_a_value_cut_by_a_hash_and_a_word_is_reported_at_its_line(tmp_path):
    text = "---\nname: a\ngap: merged (PR #60) and more\nitems:\n  - done #61 too\n---\nbody #1\n"
    assert found(tmp_path, text) == [
        (3, 'the value "merged (PR" ends at " #60) and more", which YAML reads as a comment; quote the value'),
        (5, 'the value "done" ends at " #61 too", which YAML reads as a comment; quote the value')]


def test_a_real_comment_a_quoted_value_and_a_hash_inside_a_word_are_not_reported(tmp_path):
    text = ('---\nname: a # a real comment\nquoted: "in #69 here"\nsingle: \'in #70\'\n'
            'tag: issue#71\nblock: |\n  text #72 here\nfolded: >\n  more #73\n---\n')
    assert found(tmp_path, text) == []


def test_text_outside_the_frontmatter_and_files_without_it_are_not_read(tmp_path):
    assert found(tmp_path, "# Title\n\ngap: a #1\n") == []
    assert found(tmp_path, "---\nname: a\n---\ngap: a #1\n") == []
    assert found(tmp_path, "---\nname: [unclosed\n---\n") == []


def test_check_reports_w033_in_a_repository(tmp_path, capsys):
    (tmp_path / "ubiq.yaml").write_text('docs: ["*.md"]\n')
    (tmp_path / "a.md").write_text("---\ngap: merged in #5 and more\n---\n")
    (tmp_path / "b.md").write_text("---\ngap: fine # comment\n---\n")
    status, report = run(tmp_path, capsys, "check")
    assert status == 0
    assert [(d["file"], d["line"]) for d in errors(report, "W033")] == [("a.md", 2)]


@pytest.mark.repo
def test_no_record_in_this_repository_has_a_value_that_a_comment_cuts(capsys):
    _, report = run(ROOT, capsys, "check")
    assert errors(report, "W033") == []
