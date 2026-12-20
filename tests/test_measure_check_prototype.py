"""The measure check of decision 0048 decides each loop by syntax and names a diagnostic for each rule.

The checker is the throwaway prototype docs/research/prototypes/markdown-compiler/measure_check.py.
Each test checks one fixture record in tests/fixtures/measure-check/.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/measure-check"
_spec = importlib.util.spec_from_file_location(
    "measure_check", ROOT / "docs/research/prototypes/markdown-compiler/measure_check.py")
assert _spec and _spec.loader
measure_check = importlib.util.module_from_spec(_spec)
sys.modules["measure_check"] = measure_check  # dataclasses read their module's annotations from it
_spec.loader.exec_module(measure_check)


def diagnostics(name: str) -> list[tuple[str, str]]:
    return [(d.code, d.message) for d in measure_check.check(FIXTURES / f"{name}.md")]


def only(name: str) -> tuple[str, str]:
    [found] = diagnostics(name)
    return found


def test_a_repeat_while_loop_that_lowers_its_measure_behind_a_guard_on_every_path_passes():
    """Branches, a guard step, and a positive field amount guarded by the loop condition all pass."""
    assert diagnostics("valid") == []


def test_a_repeat_while_loop_with_no_measure_sentence_is_m001():
    code, message = only("no-measure")
    assert code == "M001" and "The <field> decreases each time." in message


def test_a_measure_that_is_not_a_declared_field_is_m002():
    assert only("not-a-field") == ("M002", 'the measure "distance" is not a declared field')


def test_a_measure_whose_type_has_no_minimum_is_m003():
    code, message = only("no-minimum")
    assert code == "M003" and '"balance"' in message and '"amount"' in message and "minimum" in message


def test_a_measure_that_is_not_a_whole_number_is_m003():
    code, message = only("not-a-number")
    assert code == "M003" and '"label"' in message and "whole number" in message


def test_a_path_through_the_body_that_does_not_lower_the_measure_is_m004_naming_its_branch():
    assert only("path-not-lowered") == (
        "M004", 'the body does not lower "remaining" on the path where "not the remaining is more than 5"')


def test_lowering_the_measure_by_zero_is_m005():
    code, message = only("zero-amount")
    assert code == "M005" and "by 0" in message and "1 or more" in message


def test_lowering_the_measure_by_a_value_that_can_be_zero_is_m005():
    code, message = only("amount-can-be-zero")
    assert code == "M005" and '"the tries" can be 0' in message


def test_a_decrease_with_no_guard_before_it_is_m006_naming_a_guard():
    code, message = only("no-guard")
    assert code == "M006" and "below its minimum of 0" in message
    assert '"If the remaining is less than 1, stop."' in message


def test_a_step_that_raises_the_measure_is_m007():
    code, message = only("raises")
    assert code == "M007" and '"Increase the remaining by 2."' in message


def test_a_step_that_names_the_measure_in_a_form_the_check_cannot_read_is_m008():
    code, message = only("unreadable")
    assert code == "M008" and '"Halve the remaining."' in message and "cannot read" in message


def test_a_for_each_loop_and_a_repeat_at_most_loop_need_no_measure():
    assert diagnostics("finite-forms") == []


def test_a_procedure_that_may_not_end_is_exempt_from_the_measure_check():
    assert diagnostics("may-not-end") == []


def test_a_loop_that_is_not_one_of_the_three_forms_is_m009():
    code, message = only("not-a-loop-form")
    assert code == "M009" and '"Repeat until the remaining is 0:"' in message
