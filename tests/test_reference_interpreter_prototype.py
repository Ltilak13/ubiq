"""The reference interpreter prototype of decision 0046 defines each IR operation once.

The interpreter in docs/research/prototypes/markdown-compiler runs the inventory record's procedures
from the IR that compile.py parses. A differential test holds each Python emitter to it.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.repo

HERE = Path(__file__).resolve().parents[1] / "docs/research/prototypes/markdown-compiler"
RECORD = HERE / "inventory.md"
GUARD = "3. If the quantity is more than the available units of the item, fail with insufficient stock.\n"


def _load():
    spec = importlib.util.spec_from_file_location("reference_interpreter_prototype", HERE / "interpreter.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


ri = _load()


@pytest.fixture
def unguarded(tmp_path):
    """The record with its stock guard deleted, so a reserve can decrease below 0."""
    text = RECORD.read_text()
    assert GUARD in text
    path = tmp_path / "inventory.md"
    path.write_text(text.replace(GUARD, ""))
    return path


def test_the_interpreter_agrees_with_the_generated_model_on_every_sequence_up_to_depth_3():
    m = ri.compiled(RECORD)
    assert ri.differ(m, ri.load(m), 3) == []


def test_the_interpreter_passes_every_scenario_of_the_record():
    m = ri.compiled(RECORD)
    it = ri.Interpreter(m)
    for sc in m.scenarios:
        state, outcome = it.empty(), None
        for st in sc.steps:
            kind, name, args = st.match
            if kind == "instance":
                state = it.instance(name)
            elif kind == "action":
                try:
                    state, outcome = it.run(name, state, args), "ok"
                except ri.Failure as f:
                    outcome = f.args[0]
            elif kind == "query":
                assert it.run(name, state, args) == args["result"], (sc.name, st.line)
            elif kind == "it succeeds":
                assert outcome == "ok", (sc.name, st.line)
            elif kind == "it fails":
                assert outcome == args["error"], (sc.name, st.line)


def test_a_decrease_below_the_minimum_of_its_type_is_out_of_type_and_keeps_the_state(unguarded):
    it = ri.Interpreter(ri.compiled(unguarded))
    stock = it.instance("opening stock")
    with pytest.raises(ri.OutOfType, match="available units of 'widget' would be -1, which is not a count"):
        it.run("reserve", stock, {"quantity": 6, "item": "widget", "label": "r1"})
    assert stock == it.instance("opening stock")


def test_an_emitter_whose_subtraction_stops_at_0_is_caught_by_the_differential_test(unguarded):
    m = ri.compiled(unguarded, ri.ClampedEmitter)
    found = ri.differ(m, ri.load(m), 3)
    assert found
    assert "reserve(quantity=6, item='widget', label='r1'): interpreter out of type, emitted ok" in "\n".join(found)
    assert "'widget': 0" in next(line for line in found if "quantity=6, item='widget'" in line)


def test_the_generated_model_that_goes_below_0_is_caught_too(unguarded):
    m = ri.compiled(unguarded)
    found = ri.differ(m, ri.load(m), 3)
    assert "'widget': -1" in next(line for line in found if "quantity=6, item='widget'" in line)


def test_an_emitter_that_checks_each_decrease_agrees_with_and_without_the_guard(unguarded):
    for path in (RECORD, unguarded):
        m = ri.compiled(path, ri.CheckedEmitter)
        assert ri.differ(m, ri.load(m), 3) == [], path


def test_the_clamped_emitter_agrees_while_the_guard_makes_the_fault_unreachable():
    """With the guard, no decrease goes below 0, so stopping at 0 changes nothing that a run can see."""
    m = ri.compiled(RECORD, ri.ClampedEmitter)
    assert ri.differ(m, ri.load(m), 3) == []
