"""Characterization of the `:support-table` and `:start`/`:end` marker styles.

These pin the bytes that each generated block writes and the blocks each reader accepts,
so that moving a reader onto `blocks.py` keeps them.
"""

from pathlib import Path

from test_field_values import check
from test_ubiq import make_repo

from ubiq import cli
from ubiq.adoption import measure, replace_block
from ubiq.build import build
from ubiq.config import load_config
from ubiq.decisions import INDEX_END, INDEX_START, index_rows, render_index
from ubiq.index import Index
from ubiq.support_check import check_support, load_entries, render_table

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
    assert cli.main(["maps", "--root", str(tmp_path)]) == 1
    assert "-stale\n+| Runtime |" in capsys.readouterr().out
    table = render_table(load_entries(load_config(tmp_path), load_config(tmp_path).support, Index(load_config(tmp_path)))[0]) + "\n"
    assert table.startswith("<!-- ubiq:support-table -->\n| Runtime |")
    assert table.endswith("<!-- /ubiq:support-table -->\n")

    assert cli.main(["maps", "--root", str(tmp_path), "--write"]) == 0
    assert guide.read_text() == "# Guide\n\n" + table + "after\n"
    assert not [d for d in check_support(load_config(tmp_path), index=Index(load_config(tmp_path))) if "support table" in d.message]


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


def test_adoption_graph_blocks_count_each_file_that_has_one(tmp_path):
    (tmp_path / "ubiq.yaml").write_text('glossary: []\ndocs: ["a.md", "b.md", "c.md"]\n')
    graph = "<!-- ubiq:graph target=x -->\n```mermaid\nflowchart LR\n```\n<!-- /ubiq:graph -->\n"
    (tmp_path / "a.md").write_text("# A\n\n" + graph + "\n" + graph)
    (tmp_path / "b.md").write_text("# B\n\n" + graph)
    (tmp_path / "c.md").write_text("# C\n")
    report = measure(build(tmp_path))
    [row] = [r for r in report["features"] if r["feature"] == "graph-blocks"]
    assert row["observations"] == 2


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


def test_readme_sections_ignore_fenced_marker_examples_inside_them(tmp_path, capsys):
    record = "---\nterm: feature\nreadme: README.md\nsummary: A feature.\n---\n"
    example = "```md\n<!-- ubiq:readme:start -->\n<!-- ubiq:readme:end -->\n```\n"
    section = "<!-- ubiq:readme:start -->\n" + example + README_LINK + "<!-- ubiq:readme:end -->\n"
    make_repo(tmp_path, {"feature.md": record}, {"README.md": "# R\n\n" + section}, 'docs: ["README.md"]\n')
    _, diags = check(tmp_path, capsys)
    assert membership(diags) == []


def index_block(decisions):
    """The generated list with its markers, as `ubiq maps --write` puts it in the README."""
    return "\n".join([INDEX_START, *index_rows(decisions, Path("d")), INDEX_END])


def test_decision_index_bytes_are_replaced_between_its_markers():
    decisions = [{"name": "use-blocks", "question": "marks", "status": "accepted",
                  "decided": "2026-01-02", "supersedes": "", "built": True,
                  "file": Path("d/0001-use-blocks.md")}]
    text = "# D\n\nintro\n<!-- ubiq-decisions:start -->\nold\n<!-- ubiq-decisions:end -->\n\ntail\n"
    assert render_index(text, decisions, Path("d")) == (
        "# D\n\nintro\n" + index_block(decisions) + "\n\ntail\n")
    assert index_block(decisions) == (
        "<!-- ubiq-decisions:start -->\n"
        "<!-- Generated by `ubiq maps --write`; edit the records, not this list. -->\n\n"
        "| Decision | Question | Status | Decided | Built |\n| --- | --- | --- | --- | --- |\n"
        "| [use-blocks](0001-use-blocks.md) | #marks | accepted | 2026-01-02 | yes |\n"
        "<!-- ubiq-decisions:end -->")
    assert render_index("# D\n", decisions, Path("d")) is None
    assert render_index(text + text, decisions, Path("d")) is None
