"""Marked blocks: `<!-- ubiq:<name> -->` markers shared by graph blocks and related views."""

import pytest

from ubiq.blocks import Marker, Pair, replace
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.mermaid import GRAPH
from ubiq.related import VIEW

DEMO = Marker("demo", "W999", "demo block", ("target", "depth", "callers"),
              flags=("callers",), required=("target",),
              validate=lambda attrs: "depth must be 1" if attrs.get("depth", "1") != "1" else "")


def test_markers_inside_fenced_code_are_examples():
    lines = [
        "~~~markdown", "<!-- ubiq:demo target=a -->", "<!-- /ubiq:demo -->", "~~~",
        "````", "```", "<!-- ubiq:demo target=b -->", "<!-- /ubiq:demo -->", "```", "````",
        # A fence line with an info string does not close a fence.
        "```", "```python", "<!-- ubiq:demo target=c -->", "<!-- /ubiq:demo -->", "```",
        "```", "~~~", "<!-- ubiq:demo target=x -->", "<!-- /ubiq:demo -->", "```",
        "<!-- ubiq:demo target=d -->", "body", "<!-- /ubiq:demo -->",
    ]
    [block] = DEMO.parse("\n".join(lines))
    assert (block.line, block.attrs, block.problem, block.body, block.end) == (
        21, {"target": "d"}, "", ["body"], 23)


@pytest.mark.parametrize("marker", [GRAPH, VIEW])
def test_graph_and_related_markers_keep_their_spellings(marker):
    name = marker.name
    lines = [
        f"<!--ubiq:{name} target=a-->", f"<!--/ubiq:{name}-->",
        f"  <!--   ubiq:{name}   target='a b'   -->  ", "x", f"\t<!--  /ubiq:{name}  -->",
        f"<!-- ubiq:{name}s target=c -->", f"<!-- ubiq:{name} --> trailing text",
    ]
    blocks = marker.parse("\n".join(lines))
    assert [(b.line, b.attrs.get("target"), b.body, b.end) for b in blocks] == [
        (1, "a", [], 2), (3, "a b", ["x"], 5)]


@pytest.mark.parametrize("attrs, problem", [
    ("depth=1", "missing attribute target="),
    ("target=a colour=red", "unknown attribute 'colour=red' (use target=, depth=, callers=)"),
    ("target=a target=b", "attribute 'target' given twice"),
    ("target=", "unknown attribute 'target='"),
    ("target='a", "unreadable attributes (No closing quotation)"),
    ("target=a callers=false", "callers takes only the value true"),
    ("target=a depth=2", "depth must be 1"),
])
def test_attribute_problems_make_a_block_unreadable(attrs, problem):
    [block] = DEMO.parse(f"<!-- ubiq:demo {attrs} -->\n<!-- /ubiq:demo -->\n")
    assert block.problem.startswith(problem)


def test_a_block_needs_its_own_closing_marker():
    text = "<!-- ubiq:demo target=a -->\n<!-- ubiq:demo target=b -->\nx\n<!-- /ubiq:demo -->\n"
    first, second = DEMO.parse(text)
    assert (first.problem, first.end) == ("no closing <!-- /ubiq:demo --> marker", 0)
    assert (second.problem, second.body, second.end) == ("", ["x"], 4)
    [unclosed] = DEMO.parse("<!-- ubiq:demo colour=red -->\n")
    assert unclosed.problem.startswith("unknown attribute")


def test_check_reports_unreadable_unselectable_and_stale_blocks(tmp_path):
    doc = tmp_path / "notes.md"
    lines = [
        "<!-- ubiq:demo target=bad -->", "<!-- /ubiq:demo -->",
        "<!-- ubiq:demo target=gone -->", "<!-- /ubiq:demo -->",
        "<!-- ubiq:demo target=old -->", "old", "<!-- /ubiq:demo -->",
        "<!-- ubiq:demo target=new -->", "new", "<!-- /ubiq:demo -->",
        "<!-- ubiq:demo -->",
    ]
    doc.write_text("\n".join(lines))
    other = tmp_path / "notes.txt"
    other.write_text("<!-- ubiq:demo -->\n")

    def stale(block):
        if block.attrs["target"] == "gone":
            raise LookupError("no record 'gone'")
        if block.attrs["target"] == "bad":
            return "demo block: bad", block.line
        return None if block.body == ["new"] else ("stale", block.line + 1)

    found = [(d.code, d.message, d.line) for d in DEMO.check([doc, other, tmp_path / "missing.md"], stale, Index(load_config(tmp_path)))]
    assert found == [
        ("W999", "demo block: bad", 1),
        ("W999", "demo block: no record 'gone'", 3),
        ("W999", "stale", 6),
        ("W999", "demo block: missing attribute target=", 11),
    ]


def test_replace_rewrites_only_the_lines_between_the_markers():
    text = "intro\r\n<!-- ubiq:demo target=a -->\r\nold\r\nolder\r\n<!-- /ubiq:demo -->\r\nend"
    [block] = DEMO.parse(text)
    assert replace(text, block, ["new"]) == (
        "intro\r\n<!-- ubiq:demo target=a -->\r\nnew\r\n<!-- /ubiq:demo -->\r\nend")
    assert replace(text, block, []) == "intro\r\n<!-- ubiq:demo target=a -->\r\n<!-- /ubiq:demo -->\r\nend"
    [unclosed] = DEMO.parse("<!-- ubiq:demo target=a -->\n")
    with pytest.raises(ValueError, match="no closing marker"):
        replace("<!-- ubiq:demo target=a -->\n", unclosed, ["x"])


@pytest.mark.parametrize("attrs, problem", [
    ("view=schema callers=false", "view=schema must be the only selection"),
    ("view=workflows depth=2", "view=workflows must be the only selection"),
    ("depth=0 callers=no", "depth must be a positive integer"),
])
def test_graph_markers_report_the_selection_problem_before_the_callers_flag(attrs, problem):
    [block] = GRAPH.parse(f"<!-- ubiq:graph {attrs} -->\n<!-- /ubiq:graph -->\n")
    assert block.problem == problem


def test_pair_markers_in_fenced_code_inside_a_pair_are_examples():
    lines = [
        "<!-- demo:start -->", "a", "```md", "<!-- demo:end -->", "<!-- demo:start -->", "```",
        "b", "<!-- demo:end -->",
    ]
    [block] = Pair("demo").parse("\n".join(lines))
    assert (block.line, block.problem, block.body, block.end) == (1, "", lines[1:7], 8)


FENCE_CASES = {
    "backtick fence with a backtick in its info string is no fence": ("```a`b", "```", False),
    "tilde fence with a backtick in its info string opens a fence": ("~~~ a`b", "~~~", True),
    "tab-indented fence is no fence": ("\t```", "```", False),
    "a closing line with an info string does not close": ("```", "```python\n```", True),
}


@pytest.mark.parametrize("opening, closing, hides", FENCE_CASES.values(), ids=FENCE_CASES)
def test_every_reader_of_fences_agrees(opening, closing, hides, tmp_path):
    from ubiq.field_edits import links
    from ubiq.markdown import blank_code, fence_lines

    example = "<!-- ubiq:demo target=a -->\n<!-- /ubiq:demo -->"
    link = "[x](rec.md#field)"
    text = f"{opening}\n{example}\n{link}\n{closing}\n"
    assert [r == "body" for _, r, _ in fence_lines(text.splitlines())][1] is hides
    assert (not DEMO.parse(text)) is hides
    assert (not links(text, tmp_path / "doc.md")) is hides
    assert (link not in blank_code(text)) is hides
