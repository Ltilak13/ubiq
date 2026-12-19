"""Properties checked on generated inputs.

Each test states a rule that must hold for every input and lets Hypothesis search for
one that breaks it. A pass covers the inputs that were sampled, not all of them: this is
behavioral verification, not proof.
"""
from itertools import pairwise

import pytest

# The minimum-dependencies and wheel jobs install no dev tools, so they skip this file.
pytest.importorskip("hypothesis")

from hypothesis import given
from hypothesis import strategies as st

from ubiq import markdown, xref
from ubiq.records import normalize
from ubiq.tracking.ready import ready_work

NODES = st.sampled_from("abcdef")
GRAPHS = st.dictionaries(NODES, st.lists(NODES, max_size=4), max_size=6)


def has_cycle(edges):
    """Reference answer: strip nodes with no remaining edge out until none is left to strip."""
    graph = {node: set(targets) for node, targets in edges.items()}
    for targets in edges.values():
        for target in targets:
            graph.setdefault(target, set())
    while True:
        sinks = [node for node, targets in graph.items() if not targets]
        if not sinks:
            return bool(graph)
        for node in sinks:
            del graph[node]
        for targets in graph.values():
            targets.difference_update(sinks)


# -- xref.find_cycles ------------------------------------------------------------------

@given(GRAPHS)
def test_find_cycles_reports_a_cycle_exactly_when_one_exists(edges):
    assert bool(xref.find_cycles(edges)) == has_cycle(edges)


@given(GRAPHS)
def test_find_cycles_reports_only_real_loops(edges):
    for loop in xref.find_cycles(edges):
        ring = loop[:-1]
        assert loop[0] == loop[-1] == min(ring)
        assert len(set(ring)) == len(ring)
        assert all(after in edges[before] for before, after in pairwise(loop))


@given(GRAPHS, st.randoms(use_true_random=False))
def test_find_cycles_ignores_the_order_edges_were_declared_in(edges, random):
    items = [(node, random.sample(targets, len(targets))) for node, targets in edges.items()]
    random.shuffle(items)
    assert xref.find_cycles(dict(items)) == xref.find_cycles(edges)


# -- records.normalize -----------------------------------------------------------------

@given(st.text(alphabet="aB _-:/", max_size=12))
def test_normalize_is_idempotent(name):
    once = normalize(name)
    assert normalize(once) == once


# -- markdown.mask and markdown.covers -------------------------------------------------

SPANS = st.lists(st.tuples(st.integers(0, 20), st.integers(0, 20)).map(sorted).map(tuple), max_size=5)
TEXT = st.text(alphabet="ab \n`", max_size=20)


@given(TEXT, SPANS)
def test_mask_keeps_offsets_newlines_and_unmasked_text(text, spans):
    masked = markdown.mask(text, spans)
    inside = markdown.covers(spans)
    assert len(masked) == len(text)
    for pos, (before, after) in enumerate(zip(text, masked, strict=True)):
        if before == "\n" or not inside(pos):
            assert after == before
        else:
            assert after == " "


@given(SPANS, st.integers(-1, 21))
def test_covers_agrees_with_checking_each_span(spans, pos):
    assert markdown.covers(spans)(pos) == any(start <= pos < end for start, end in spans)


# -- ready.ready_work ------------------------------------------------------------------

STEP_NAMES = ["s1", "s2", "s3", "s4"]
REVIEW = {"by": "a", "note": "n", "at": "0" * 40, "date": "2026-01-01"}


@st.composite
def plans(draw):
    names = draw(st.lists(st.sampled_from(STEP_NAMES), min_size=1, unique=True))
    steps = {}
    for name in names:
        spec = {"status": draw(st.sampled_from(["open", "done"])),
                "requires": draw(st.lists(st.sampled_from(STEP_NAMES), max_size=2, unique=True))}
        if draw(st.booleans()):
            spec["review"] = REVIEW
        steps[name] = spec
    status = draw(st.sampled_from(["active", "proposed", "done"]))
    return [{"name": "p", "path": "docs/plans/p.md", "status": status, "steps": steps}]


@given(plans())
def test_a_ready_step_is_open_and_every_step_it_requires_is_proved(plan_list):
    steps = plan_list[0]["steps"]
    proved = {name for name, spec in steps.items() if spec["status"] == "done" and "review" in spec}
    for entry in ready_work(plan_list):
        ready = {row["step"] for row in entry["ready"]}
        assert ready == {name for name, spec in steps.items()
                         if name not in proved and set(spec["requires"]) <= proved}
