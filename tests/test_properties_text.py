"""Properties of the text-level helpers, checked on generated inputs.

Each test states a rule that a docstring or a caller relies on and lets Hypothesis search
small, bounded inputs for one that breaks it. A pass covers the inputs that were sampled,
not all of them: these are generated-input checks, not proofs. `test_properties.py` holds
the properties of the graph, record-name, and span helpers.
"""
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

# The minimum-dependencies and wheel jobs install no dev tools, so they skip this file.
pytest.importorskip("hypothesis")

from hypothesis import example, given
from hypothesis import strategies as st

from ubiq import markdown, proof
from ubiq.checked_tables import _cells
from ubiq.field_edits import LINK, Edits, Rewritten, assign, field_text, links, relabel
from ubiq.globs import Glob, _match
from ubiq.scan import label_text

# -- globs._match and globs.Glob -------------------------------------------------------

ROOT = Path("/r")
NAMES = st.sampled_from(["a", "b", "ab", "ba"])
PATHS = st.lists(NAMES, max_size=4)
PATTERNS = st.lists(st.one_of(NAMES, st.sampled_from(["*", "**", "a*", "*b"])), max_size=4)


def reference_match(parts, pattern):
    """Reference answer: one regular expression over the path written as `seg/seg/`."""
    def segment(part):
        if part == "**":
            return "(?:[^/]+/)*"
        return "[^/]*".join(map(re.escape, part.split("*"))) + "/"
    return re.fullmatch("".join(map(segment, pattern)), "".join(part + "/" for part in parts)) is not None


@given(PATHS, PATTERNS)
@example(["a", "b", "a"], ["**", "a"])
def test_match_agrees_with_a_regular_expression_over_the_whole_path(parts, pattern):
    assert _match(tuple(parts), tuple(pattern)) == reference_match(parts, pattern)


@given(PATHS, PATTERNS)
@example(["ab", "b"], ["a", "**"])  # a sibling whose name starts with the base's name
def test_a_parsed_glob_splits_at_the_first_wildcard_and_matches_as_the_reference_does(parts, pattern):
    glob = Glob.parse("/".join(pattern), ROOT)
    cut = next((i for i, part in enumerate(pattern) if "*" in part), len(pattern))
    assert (glob.base, glob.tail) == (ROOT.joinpath(*pattern[:cut]), tuple(pattern[cut:]))
    assert glob.matches(ROOT.joinpath(*parts)) == reference_match(parts, pattern)


@given(PATHS, PATHS)
def test_a_literal_pattern_matches_only_itself(parts, literal):
    assert _match(tuple(parts), tuple(literal)) == (parts == literal)
    assert Glob.parse("/".join(literal), ROOT).matches(ROOT.joinpath(*parts)) == (parts == literal)


@given(PATHS, PATHS, PATHS)
def test_a_double_star_stands_for_zero_or_more_directories(before, between, after):
    glob = Glob.parse("/".join([*before, "**", *after]), ROOT)
    assert glob.matches(ROOT.joinpath(*before, *between, *after))
    assert _match(tuple(before + between + after), (*before, "**", *after))


@given(PATHS, PATTERNS, PATHS)
@example(["a"], ["a", "*", "**"], [])  # `a` itself is under `a` and does not match
def test_a_covered_directory_has_only_matching_paths_below_it(parts, pattern, below):
    glob = Glob.parse("/".join(pattern), ROOT)
    if glob.covers_dir(ROOT.joinpath(*parts)):
        assert glob.matches(ROOT.joinpath(*parts, *below))
    under = Glob.parse("/".join([*parts, "**"]), ROOT)
    assert under.covers_dir(ROOT.joinpath(*below)) == (below[:len(parts)] == parts)


# -- markdown.fence_lines --------------------------------------------------------------

LINES = st.lists(st.one_of(
    st.text(alphabet="ab `~\\", max_size=6),
    st.sampled_from(["```", "~~~", "````", "~~~~", "```py", "~~~ py x", "   ```", "    ```", "``` `", "```  "]),
), max_size=6)
MARKDOWN = st.builds(lambda lines, end: "\n".join(lines) + end, LINES, st.sampled_from(["", "\n"]))


def reference_roles(lines):
    """Reference answer for `fence_lines`: scan each line's characters, with no pattern."""
    opened = None  # (fence character, run length, language)
    for line in lines:
        text = line.rstrip("\r\n")
        indent = len(text) - len(text.lstrip(" "))
        mark = text[indent:indent + 1]
        run = len(text) - indent - len(text[indent:].lstrip(mark)) if mark in ("`", "~") else 0
        info = text[indent + run:]
        fence = indent <= 3 and run >= 3
        if opened:
            closes = fence and mark == opened[0] and run >= opened[1] and not info.strip()
            yield "close" if closes else "body", opened[2]
            opened = None if closes else opened
        elif fence and not (mark == "`" and "`" in info):
            opened = (mark, run, (info.split() or [""])[0])
            yield "open", opened[2]
        else:
            yield "", ""


@given(MARKDOWN)
def test_fence_lines_keeps_every_line_and_places_it_as_a_character_scan_does(text):
    lines = text.splitlines(keepends=True)
    found = list(markdown.fence_lines(lines))
    assert [line for line, _, _ in found] == lines
    assert [(role, language) for _, role, language in found] == list(reference_roles(lines))


# -- markdown.blank_code, _blank_fences, _blank_inline ---------------------------------

PROSE = st.text(alphabet="ab \n", max_size=8)


@given(MARKDOWN)
def test_blank_code_only_turns_characters_into_spaces_and_keeps_every_newline(text):
    blanked = markdown.blank_code(text)
    assert len(blanked) == len(text)
    for before, after in zip(text, blanked, strict=True):
        assert after == before or (after == " " and before != "\n")
    if "`" not in text and "~~~" not in text:
        assert blanked == text
    # Outside fences, only what lies between two backticks can be code.
    fenced = markdown._blank_fences(text)
    first, last = max(fenced.find("`"), 0), fenced.rfind("`") + 1
    assert (blanked[:first], blanked[last:]) == (fenced[:first], fenced[last:])


@given(MARKDOWN)
def test_blank_fences_blanks_the_lines_of_a_fence_and_no_other(text):
    lines = text.splitlines(keepends=True)
    wanted = [markdown.blank(line) if role else line for line, role, _ in markdown.fence_lines(lines)]
    assert markdown._blank_fences(text) == "".join(wanted)


@given(PROSE, st.sampled_from(["```", "~~~", "````"]), st.sampled_from(["", "py", "sh"]),
       st.lists(st.text(alphabet="ab [", max_size=5) | st.sampled_from(["`x`", "  b", "``"]), max_size=3), PROSE)
def test_blank_code_hides_a_fenced_block_and_keeps_the_prose_around_it(before, fence, language, body, after):
    before = before + "\n" if before else ""
    opening = f"{fence}{language}\n"
    code = "".join(line + "\n" for line in body)
    fences: list[tuple[str, int, int]] = []
    blanked = markdown.blank_code(before + opening + code + fence + "\n" + after, fences)
    assert blanked == before + markdown.blank(opening + code + fence) + "\n" + after
    start = len(before + opening)
    assert fences == [(language, start, start + len(code))]


@given(PROSE, st.sampled_from(["`", "``"]), st.text(alphabet="ab \n", min_size=1, max_size=5), PROSE)
def test_blank_code_hides_an_inline_span_unless_its_opener_is_escaped(before, ticks, code, after):
    span = ticks + code + ticks
    assert markdown.blank_code(before + span + after) == before + markdown.blank(span) + after
    assert markdown.blank_code(before + "\\" + span + after) == before + "\\" + span + after


@given(MARKDOWN)
def test_each_blanking_pass_is_idempotent(text):
    fenced = markdown._blank_fences(text)
    assert markdown._blank_fences(fenced) == fenced
    inline = markdown._blank_inline(text)
    assert markdown._blank_inline(inline) == inline


# Finding: blanking the inline span of "```a`b`" leaves "```a", which opens a fence on a second pass.
@pytest.mark.xfail(strict=True, reason="blank_code turns a line into a fence opener")
@given(MARKDOWN)
@example("```a`b`\nx")
def test_blank_code_is_idempotent(text):
    blanked = markdown.blank_code(text)
    assert markdown.blank_code(blanked) == blanked


# -- markdown.escaped and markdown._slug -----------------------------------------------

@given(st.text(alphabet="\\a`", max_size=8), st.data())
def test_escaped_agrees_with_counting_the_backslashes_before_the_position(text, data):
    pos = data.draw(st.integers(0, len(text)))
    run = len(text[:pos]) - len(text[:pos].rstrip("\\"))
    assert markdown.escaped(text, pos) == (run % 2 == 1)


@given(st.lists(st.text(alphabet="abAB12-", min_size=1, max_size=4), min_size=1, max_size=4),
       st.text(alphabet="aB1 -_*`.!&;<>[]()#", max_size=12))
def test_slug_lowers_words_joins_them_with_hyphens_and_keeps_no_other_punctuation(words, heading):
    assert markdown._slug(" ".join(words)) == "-".join(word.lower() for word in words)
    assert re.fullmatch(r"[a-z0-9_-]*", markdown._slug(heading))


# -- checked_tables._cells -------------------------------------------------------------

CELL = st.text(alphabet="ab |\\", max_size=5).map(str.strip)


@given(st.lists(CELL, min_size=1, max_size=4), st.booleans(), st.sampled_from(["", " ", "  "]))
def test_cells_reads_back_the_cells_of_a_row_written_with_escaped_pipes(cells, closed, margin):
    row = "| " + " | ".join(cell.replace("|", "\\|") for cell in cells)
    # Without its closing pipe, a row cannot end in an empty cell.
    row += " |" if closed or not cells[-1] else ""
    assert _cells(margin + row + margin + "\n") == cells


# -- field_edits.links, Edits, relabel, assign -----------------------------------------

LABELS = st.sampled_from(["15", "a b", "*a*", "`c`", "\\[x\\]", ""])
PIECES = st.one_of(
    st.sampled_from(["ab", "x y", "![i](#f)", "[n](other.md)"]).map(lambda text: ("text", text)),
    st.tuples(LABELS, st.sampled_from(["f", "g"])),
)
DOCUMENT = st.lists(st.one_of(st.just("```"), st.lists(PIECES, max_size=3)), max_size=6)
DOC = Path("/r/doc.md")


def render(document, labels=None):
    """The text of a generated document, and (start, label, field) of each field link
    outside its fences. `labels` replaces the labels of those links, in order."""
    labels = iter(labels or ())
    text, found, fenced = "", [], False
    for line in document:
        if line == "```":
            fenced = not fenced
            text += line
        else:
            for kind, value in line:
                if kind == "text":
                    text += value
                elif fenced:
                    text += f"[{kind}](#{value})"
                else:
                    label = next(labels, kind)
                    found.append((len(text) + 1, label, value))
                    text += f"[{label}](#{value})"
                text += " "
        text += "\n"
    return text, found


@given(DOCUMENT)
def test_links_finds_each_field_link_outside_fences_at_its_label(document):
    text, wanted = render(document)
    found = links(text, DOC)
    assert [(link.start, link.raw, link.field) for link in found] == wanted
    seen: dict[str, int] = {}
    for link in found:
        assert text[link.start:link.end] == link.raw
        assert link.line == text.count("\n", 0, link.start) + 1
        assert link.index == seen.get(link.field, 0)
        seen[link.field] = link.index + 1


@given(DOCUMENT, st.data())
def test_label_edits_change_the_labels_they_name_and_nothing_else(document, data):
    text, _ = render(document)
    found = links(text, DOC)
    labels = [data.draw(st.one_of(st.just(link.raw), LABELS)) for link in found]
    edits = Edits(labels=[(link.start, link.end, label)
                          for link, label in zip(found, labels, strict=True) if label != link.raw])
    assert edits.apply(text) == (render(document, labels)[0], [])


VALUES = st.text(alphabet="ab1 *_`\\[]", min_size=1, max_size=5).map(lambda text: " ".join(text.split())).filter(bool)


RAW = st.sampled_from(["x", "*x*", "__x__", "`x`"])


# Finding: an emphasis or code wrapper is kept around a value whose brackets are not escaped.
@pytest.mark.xfail(strict=True, reason="relabel leaves ] unescaped inside a kept wrapper")
@given(RAW, VALUES)
@example("*x*", "]")
def test_a_relabelled_link_is_still_one_link_label(raw, value):
    assert LINK.fullmatch(f"[{relabel(raw, value)}](#f)")


# Finding: a value that looks like emphasis or code loses its marks when the label is read.
@pytest.mark.xfail(strict=True, reason="relabel does not escape emphasis, code marks, or wrapped escapes")
@given(RAW, VALUES)
@example("x", "__init__")
@example("*x*", "\\[")
def test_a_relabelled_link_reads_as_the_value_it_was_given(raw, value):
    assert label_text(relabel(raw, value)) == value


NO_SCHEMAS = SimpleNamespace(config=SimpleNamespace(schemas=[]))
FIELDS = st.lists(st.tuples(st.sampled_from(["title", "pct", "owner", "tags"]),
                            st.one_of(st.text(alphabet="ab ", min_size=1, max_size=5).map(str.strip).filter(bool),
                                      st.lists(st.sampled_from(["a", "b", "c"]), min_size=1, max_size=3))),
                  min_size=1, max_size=4, unique_by=lambda pair: pair[0])


@given(FIELDS, st.data(), st.text(alphabet="ab1 :#-[", max_size=5).map(lambda text: " ".join(text.split())),
       st.lists(st.sampled_from(["a", "b", "1"]), min_size=1, max_size=3), st.text(alphabet="ab \n", max_size=8))
def test_assign_sets_the_field_it_names_and_changes_no_other_line(fields, data, label, items, body):
    def written(name, value):
        return [f"{name}: {value}\n"] if isinstance(value, str) else [f"{name}:\n", *(f"  - {item}\n" for item in value)]
    at = data.draw(st.integers(0, len(fields) - 1))
    name, old = fields[at]
    label = label if isinstance(old, str) else ", ".join(items)
    above = [line for pair in fields[:at] for line in written(*pair)]
    below = [line for pair in fields[at + 1:] for line in written(*pair)]
    edited = assign(NO_SCHEMAS, DOC, name, label)("".join(["---\n", *above, *written(name, old), *below, "---\n", body]))
    assert isinstance(edited, Rewritten)
    assert field_text(edited.text, name) == label
    front, rest = edited.text.removeprefix("---\n").split("\n---\n", 1)
    front += "\n"
    line = front.removeprefix("".join(above)).removesuffix("".join(below))
    assert front == "".join([*above, line, *below]) and rest == body
    assert line.startswith(f"{name}: ") and line.count("\n") == 1
    assert type(yaml.safe_load(front)[name]) is type(old)


# -- proof.outcome ---------------------------------------------------------------------

NODES = ["t.py::a", "t.py::b", "t.py::ab"]
IDS = st.lists(st.sampled_from(NODES), max_size=3, unique=True)
FEATURE, TAG = "docs/plans/p.feature", "s1"
KEYS = [*((proof.CHECKS, node) for node in [*NODES, "t.py::a[1]", "t.py::a[2]", "t.py::ab[x]"]),
        (FEATURE, TAG), (FEATURE, NODES[0])]
RESULTS = st.fixed_dictionaries({}, optional=dict.fromkeys(
    KEYS, st.sampled_from(["passed", "passed", "passed", "failed", "skipped", "error"])))


def reference_outcome(results, ids):
    """Reference answer: group the cited-test rows by the test each one is a case of."""
    if results is None or not ids:
        return None
    rows = {node: [value for (space, test), value in results.items()
                   if space == proof.CHECKS and test.partition("[")[0] == node] for node in ids}
    if any("failed" in found for found in rows.values()):
        return "failed"
    return "passed" if all(found and set(found) == {"passed"} for found in rows.values()) else None


@given(st.none() | RESULTS, IDS)
@example({(proof.CHECKS, "t.py::a"): "passed", (proof.CHECKS, "t.py::ab"): "failed"}, ["t.py::a"])
@example({(proof.CHECKS, "t.py::a"): "passed", (FEATURE, "t.py::a"): "failed"}, ["t.py::a"])
def test_outcome_agrees_with_grouping_the_results_by_cited_test(results, ids):
    assert proof.outcome(results, ids) == reference_outcome(results, ids)


@given(RESULTS, IDS.filter(bool), st.data())
def test_one_failed_cited_test_fails_the_outcome_whatever_else_passed(results, ids, data):
    node = data.draw(st.sampled_from(ids)) + data.draw(st.sampled_from(["", "[1]", "[z]"]))
    assert proof.outcome({**results, (proof.CHECKS, node): "failed"}, ids) == "failed"


# -- proof.judge -----------------------------------------------------------------------

REVIEW = {"by": "a", "note": "n", "at": "0" * 40, "date": "2026-01-01"}
REVIEWS = st.sampled_from([
    REVIEW, {**REVIEW, "untestable": "why"},
    {**REVIEW, "note": " "}, {**REVIEW, "at": "0" * 39}, {**REVIEW, "date": "2026-1-1"},
    {key: value for key, value in REVIEW.items() if key != "by"}, "reviewed",
])


@st.composite
def specs(draw, executable):
    spec = {"status": draw(st.sampled_from(["open", "done"]))}
    if draw(st.booleans()):
        spec["review"] = draw(REVIEWS)
    if executable:
        spec["checks"] = draw(IDS)
        spec["scenario"] = draw(st.booleans()) or not spec["checks"]
    else:
        spec.update(draw(st.sampled_from([{}, {"checks": []}, {"scenario": False}, {"scenario": "true"}])))
    return spec


@given(specs(executable=True), st.none() | RESULTS, st.booleans())
@example({"status": "open", "checks": ["t.py::a"], "scenario": True}, {(FEATURE, TAG): "passed"}, False)
def test_a_record_with_executable_proof_is_proved_by_its_run_and_never_by_a_review(spec, results, claimed):
    judged = proof.judge(spec, TAG, FEATURE, results, claimed=claimed)
    bare = {key: value for key, value in spec.items() if key != "review"}
    assert judged == proof.judge(bare, TAG, FEATURE, results, claimed=claimed)
    if results is None:
        assert judged == proof.Judgment(None)
    declared = [(results or {}).get((FEATURE, TAG))] if spec["scenario"] else []
    declared += [reference_outcome(results, spec["checks"])] if spec["checks"] else []
    assert judged.proved == all(found == "passed" for found in declared)
    assert bool(judged.text) == judged.proved


@given(specs(executable=True), RESULTS, st.data())
def test_one_failed_declared_proof_fails_the_record(spec, results, data):
    keys = [(proof.CHECKS, node) for node in spec["checks"]] + [(FEATURE, TAG)] * spec["scenario"]
    failed = {**results, data.draw(st.sampled_from(keys)): "failed"}
    assert proof.judge({**spec, "review": REVIEW}, TAG, FEATURE, failed, claimed=True) == proof.Judgment("failed")


@given(specs(executable=False), st.none() | RESULTS, st.booleans())
def test_a_record_without_executable_proof_is_proved_only_by_a_complete_review_of_a_claim(spec, results, claimed):
    judged = proof.judge(spec, TAG, FEATURE, results, claimed=claimed)
    review = spec.get("review")
    complete = isinstance(review, dict) and {key: review.get(key) for key in REVIEW} == REVIEW
    assert judged.proved == (claimed and complete)
    assert judged.outcome in ("passed", None)
    assert bool(judged.text) == judged.proved
