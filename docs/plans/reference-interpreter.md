---
name: reference-interpreter
status: active
steps:
  reference-interpreter:
    decides: reference-interpreter
    requires: []
    branch: claude/reference-interpreter-decision
    base: main
    pr: 970
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision reference-interpreter by merging pull request 970."
      at: 72e08e2b3fb7e93ddb41dfa61622dadbd81d0daa
      date: 2026-12-20
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  interpreter-prototype:
    requires: [reference-interpreter]
    branch: claude/reference-interpreter-prototype
    base: claude/reference-interpreter-decision
    pr: 969
    checks:
      - tests/test_reference_interpreter_prototype.py:
          - test_the_interpreter_agrees_with_the_generated_model_on_every_sequence_up_to_depth_3
          - test_the_interpreter_passes_every_scenario_of_the_record
          - test_a_decrease_below_the_minimum_of_its_type_is_out_of_type_and_keeps_the_state
          - test_an_emitter_whose_subtraction_stops_at_0_is_caught_by_the_differential_test
          - test_the_generated_model_that_goes_below_0_is_caught_too
          - test_an_emitter_that_checks_each_decrease_agrees_with_and_without_the_guard
          - test_the_clamped_emitter_agrees_while_the_guard_makes_the_fault_unreachable
    advances:
      - goal: no-code-spec-goal
        criterion: AC10
---

# Plan: reference interpreter

The [markdown compiler prototype](../research/prototypes/markdown-compiler/README.md) emits
Python and Lean from one record, and the two targets give "decrease" two meanings. This plan
gives each operation of the compiled form one meaning: a reference interpreter that runs the
IR, and a differential test that holds each emitter to it.

## How to read the steps

- `reference-interpreter`: The owner accepts
  [decision 0046](../decisions/0046-reference-interpreter.md) by merging its pull request.
- `interpreter-prototype`: The prototype gets an interpreter that runs the procedures of the
  inventory record from the IR that `compile.py` parses. A differential test shows that the
  interpreter and the generated Python model agree on every action sequence up to depth 3.
  The same test catches an emitter whose subtraction stops at 0, as Lean's `Nat` does. A
  "decrease" below the minimum of its type is an out-of-type error in the interpreter.
  The step advances AC10 of the [no-code specs goal](../goals/no-code-spec-goal.md): an
  interpreted change runs with no agent, and a differential test checks the emitted code
  against it.

A step gets `checks:` in the pull request that starts its work. The step that moves the
interpreter into ubiq core waits for the compiled form of
[decision 0011](../decisions/0011-compiled-form.md), so this plan does not list it yet.
