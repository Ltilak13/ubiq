"""`ubiq graph --format mermaid` and `<!-- ubiq:graph -->` blocks (W009)."""

import json

from test_graph import CFG, part, repo, skill

from ubiq.cli import main

BLOCK = """<!-- ubiq:graph {attrs} -->
```mermaid
{body}
```
<!-- /ubiq:graph -->
"""
NOTES = "skills/ship/notes.md"


def graph_repo(tmp_path, notes):
    return repo(tmp_path, {
        "skills/ship/SKILL.md": skill("ship", "Ship it.", uses=["push"]),
        "skills/push/SKILL.md": skill("push", "Follow [checkout](../_shared/checkout.md)."),
        "skills/_shared/checkout.md": part("checkout", "Check out the branch."),
        NOTES: notes,
    })


def mermaid_out(tmp_path, capsys, *argv):
    status = main(["graph", *argv, "--format", "mermaid", "--root", str(tmp_path)])
    return status, capsys.readouterr().out.splitlines()


def acc(title, description):
    return [f"  accTitle: {title}", f"  accDescr: {description}"]


def w008(tmp_path, capsys):
    main(["check", "--root", str(tmp_path), "--json"])
    out = json.loads(capsys.readouterr().out)
    return [d for d in out["diagnostics"] if d["code"] == "W009"]


def test_format_is_sorted_and_labels_mixed_kinds(tmp_path, capsys):
    graph_repo(tmp_path, "x\n")
    status, lines = mermaid_out(tmp_path, capsys, "--kind", "include")
    assert status == 0
    assert lines == ["flowchart LR", *acc("Composition graph", "2 records joined by 1 include edge."),
                     "  push --> checkout"]
    _, lines = mermaid_out(tmp_path, capsys)
    assert lines == ["flowchart LR",
                     *acc("Composition graph", "3 records joined by 2 include and invoke edges."),
                     "  push -->|include| checkout", "  ship -->|invoke| push"]
    _, lines = mermaid_out(tmp_path, capsys, "ship", "--depth", "1")
    assert lines == ["flowchart LR", *acc("Dependencies of skill:ship", "2 records joined by 1 invoke edge."),
                     "  ship --> push"]


def test_title_names_callers_and_empty_selection_says_so(tmp_path, capsys):
    graph_repo(tmp_path, "x\n")
    _, lines = mermaid_out(tmp_path, capsys, "push", "--callers")
    assert lines[1:3] == acc("Callers of skill:push", "2 records joined by 1 invoke edge.")
    _, lines = mermaid_out(tmp_path, capsys, "checkout", "--kind", "invoke")
    assert lines == ["flowchart LR", *acc("Dependencies of part:checkout", "No edges selected.")]


def test_rejects_json(tmp_path):
    graph_repo(tmp_path, "x\n")
    assert main(["graph", "--format", "mermaid", "--json", "--root", str(tmp_path)]) == 2


def test_matching_block_is_clean_and_stale_block_warns_with_line(tmp_path, capsys):
    body = "\n".join(["flowchart LR", *acc("Dependencies of skill:ship", "2 records joined by 1 invoke edge."),
                       "  ship --> push"])
    notes = "intro\n\n" + BLOCK.format(attrs="target=ship depth=1", body=body)
    graph_repo(tmp_path, notes)
    assert w008(tmp_path, capsys) == []
    (tmp_path / NOTES).write_text(
        "intro\n\n" + BLOCK.format(attrs="target=ship depth=1", body=body.replace("--> push", "--> other")))
    found = w008(tmp_path, capsys)
    assert len(found) == 1
    assert found[0]["file"].endswith(NOTES) and found[0]["line"] == 4
    assert "ubiq graph ship --depth 1 --format mermaid" in found[0]["message"]


def test_invalid_markers_warn_and_fenced_examples_are_skipped(tmp_path, capsys):
    example = "~~~markdown\n" + BLOCK.format(attrs="target=ship", body="stale") + "~~~\n"
    graph_repo(tmp_path, example)
    assert w008(tmp_path, capsys) == []
    for attrs, text in [("target=nope", "no record"), ("kind=bogus", "unknown edge kind"),
                        ("color=red", "unknown attribute")]:
        (tmp_path / NOTES).write_text(BLOCK.format(attrs=attrs, body="x"))
        found = w008(tmp_path, capsys)
        assert len(found) == 1 and text in found[0]["message"] and found[0]["line"] == 1
    (tmp_path / NOTES).write_text("<!-- ubiq:graph target=ship -->\nno fence\n")
    assert "no closing" in w008(tmp_path, capsys)[0]["message"]


def test_reserved_and_colliding_names_get_unique_ids(tmp_path, capsys):
    repo(tmp_path, {
        "skills/a/SKILL.md": skill("a", "x", uses=["end"]),
        "skills/end/SKILL.md": skill("end", "x"),
    })
    status, lines = mermaid_out(tmp_path, capsys)
    assert status == 0
    assert lines == ["flowchart LR", *acc("Composition graph", "2 records joined by 1 invoke edge."),
                     '  skill_end["skill:end"]', "  a --> skill_end"]



def test_quoted_record_name_uses_mermaid_entities(tmp_path, capsys):
    repo(tmp_path, {
        "skills/ship/SKILL.md": skill("ship", "Follow [checkout](../_shared/checkout.md)."),
        "skills/_shared/checkout.md": part('check"out', "Check out the branch."),
    })
    status, lines = mermaid_out(tmp_path, capsys, "--kind", "include")
    assert status == 0
    assert '  check_out["part:check#34;out"]' in lines


def test_priority_classes_use_effective_fields_and_sanitized_ids(tmp_path, capsys):
    repo(tmp_path, {
        "skills/ship/SKILL.md": skill("ship", uses=["end", "other", "added"]),
        "skills/end/SKILL.md": part("end", "x", "priority: P1\n"),
        "skills/other/SKILL.md": part("other", "x", "priority: [invalid]\n"),
        "skills/added/SKILL.md": "---\npriority: P3\n---\n",
        "overlays/added.md": "---\nsource: skills/added/SKILL.md\nterm: added\n---\n",
        "overlays/end.md": "---\nsource: skills/end/SKILL.md\npriority: P2\n---\n",
    }, cfg=CFG + 'overlays: ["overlays/*.md"]\n')
    status, lines = mermaid_out(tmp_path, capsys)
    assert status == 0
    assert lines[2].endswith(" Priorities: skill:added (P3), skill:end (P2).")
    assert [line for line in lines if line.startswith("  class")] == [
        "  classDef priorityP2 stroke-width:2px",
        "  classDef priorityP3 stroke-width:1px",
        "  class added priorityP3",
        "  class skill_end priorityP2",
    ]


def test_a_configured_repository_gives_each_record_a_click_to_its_file(tmp_path, capsys):
    """GitHub draws a diagram in a frame on another host, so a click needs an absolute address."""
    graph_repo(tmp_path, "x\n")
    _, lines = mermaid_out(tmp_path, capsys, "--kind", "include")
    assert not [line for line in lines if "click" in line]  # no repository is named
    with (tmp_path / "ubiq.yaml").open("a") as config:
        config.write('sync: {repo: o/r, records: [{glob: "plans/*.md", kind: plan}]}\n')
    _, lines = mermaid_out(tmp_path, capsys, "--kind", "include")
    assert lines[-2:] == ['  click checkout "https://github.com/o/r/blob/HEAD/skills/_shared/checkout.md"',
                          '  click push "https://github.com/o/r/blob/HEAD/skills/push/SKILL.md"']


def test_a_record_of_another_repository_or_outside_the_root_has_no_click(tmp_path):
    from types import SimpleNamespace

    from ubiq import mermaid

    address = mermaid.addresses("o/r", tmp_path)
    assert address(SimpleNamespace(file=tmp_path / "a b.md", repository=None)) == \
        "https://github.com/o/r/blob/HEAD/a%20b.md"
    assert address(SimpleNamespace(file=tmp_path / "a.md", repository="upstream")) is None
    assert address(SimpleNamespace(file=tmp_path.parent / "a.md", repository=None)) is None
    assert mermaid.addresses(None, tmp_path)(SimpleNamespace(file=tmp_path / "a.md", repository=None)) is None


def test_write_rewrites_a_stale_block_and_leaves_a_current_one_alone(tmp_path, capsys):
    """An edit in a web editor leaves a block stale; one command brings every block back."""
    stale = BLOCK.format(attrs="target=ship depth=1", body="flowchart LR\n  ship --> other")
    empty = "<!-- ubiq:graph target=push kind=include -->\n<!-- /ubiq:graph -->\n"
    spaced = stale.replace("-->\n```mermaid", "-->\n\n```mermaid").replace("```\n<!--", "```\n\n<!--")
    graph_repo(tmp_path, "intro\n\n" + stale + "\ntext\n\n" + empty + "\n" + spaced + "\nend\n")
    assert len(w008(tmp_path, capsys)) == 3
    assert main(["graph", "--write", "--root", str(tmp_path)]) == 0
    assert capsys.readouterr().out == f"updated: {NOTES}\n"
    assert w008(tmp_path, capsys) == []
    text = (tmp_path / NOTES).read_text()
    assert text.startswith("intro\n\n<!-- ubiq:graph target=ship depth=1 -->\n```mermaid\nflowchart LR\n")
    assert "\ntext\n" in text and text.endswith("```\n\n<!-- /ubiq:graph -->\n\nend\n")  # prose and spacing stay
    assert text.count("  ship --> push") == 2 and "  push --> checkout" in text
    assert main(["graph", "--write", "--root", str(tmp_path)]) == 0
    assert capsys.readouterr().out == ""


def test_write_leaves_a_block_it_cannot_draw_and_takes_no_selection(tmp_path, capsys):
    unknown = BLOCK.format(attrs="target=missing", body="flowchart LR")
    prose = "<!-- ubiq:graph target=ship -->\nA person wrote this.\n<!-- /ubiq:graph -->\n"
    graph_repo(tmp_path, unknown + "\n" + prose)
    before = (tmp_path / NOTES).read_text()
    assert main(["graph", "--write", "--root", str(tmp_path)]) == 0
    assert capsys.readouterr().out == "" and (tmp_path / NOTES).read_text() == before
    assert main(["graph", "ship", "--write", "--root", str(tmp_path)]) == 2
