---
name: measure-check
status: active
steps:
  measure-check-decision:
    decides: measure-check
    requires: []
    branch: claude/measure-check-decision
    base: main
    pr: 973
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision measure-check by merging pull request 973."
      at: d9e3348caee16c65613d2e09703db265ea6271fa
      date: 2026-12-20
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  measure-check-prototype:
    requires: [measure-check-decision]
    branch: claude/measure-check-prototype
    base: claude/measure-check-decision
    pr: 972
    checks:
      - tests/test_measure_check_prototype.py:
          - test_a_repeat_while_loop_that_lowers_its_measure_behind_a_guard_on_every_path_passes
          - test_a_repeat_while_loop_with_no_measure_sentence_is_m001
          - test_a_measure_that_is_not_a_declared_field_is_m002
          - test_a_measure_whose_type_has_no_minimum_is_m003
          - test_a_measure_that_is_not_a_whole_number_is_m003
          - test_a_path_through_the_body_that_does_not_lower_the_measure_is_m004_naming_its_branch
          - test_lowering_the_measure_by_zero_is_m005
          - test_lowering_the_measure_by_a_value_that_can_be_zero_is_m005
          - test_a_decrease_with_no_guard_before_it_is_m006_naming_a_guard
          - test_a_step_that_raises_the_measure_is_m007
          - test_a_step_that_names_the_measure_in_a_form_the_check_cannot_read_is_m008
          - test_a_for_each_loop_and_a_repeat_at_most_loop_need_no_measure
          - test_a_procedure_that_may_not_end_is_exempt_from_the_measure_check
          - test_a_loop_that_is_not_one_of_the_three_forms_is_m009
  compiler-loop-forms:
    requires: [measure-check-prototype]
  lean-measure-output:
    requires: [compiler-loop-forms]
---

# Check loop measures by syntax

[Decision 0010](../decisions/0010-total-procedures.md) makes a procedure total by default,
with three loop forms. A "Repeat while" loop names a measure that decreases each time. This
plan decides how the compiler checks that measure with no proof assistant, shows the check
on a small checker, and then moves it into the compiler.

## Steps

- `measure-check-decision`: Accept or reject [decision 0048](../decisions/0048-measure-check.md),
  which checks each measure by its syntax: a declared field with a minimum, lowered by a
  positive amount on each path through the body, behind a guard. A decision is a judgment, so
  the step is done with a `review` when the owner accepts it.
- `measure-check-prototype`: A standalone checker for the three loop forms, beside the
  [markdown compiler prototype](../research/prototypes/markdown-compiler/README.md). It reads
  small module records and gives one diagnostic for each rule of the decision. A test for each
  rule asserts its diagnostic.
- `compiler-loop-forms`: Add the three loop forms to the grammar of the compiler, and run the
  measure check on each "Repeat while" loop that it parses.
- `lean-measure-output`: Write the measure of each checked loop into the Lean output as its
  termination measure, so a module that uses Lean can prove more. No build needs Lean to
  accept a loop.

A step gets `checks:` in the pull request that starts its work.

## Step order

Arrows point from prerequisites to the steps they unlock. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=b6f82288bc30 -->
```mermaid
flowchart LR
  accTitle: Which measure-check steps wait on which?
  accDescr {
    measure-check has 4 steps.
    No prerequisites: measure-check-decision.
    compiler-loop-forms waits on measure-check-prototype.
    lean-measure-output waits on compiler-loop-forms.
    measure-check-prototype waits on measure-check-decision.
    Nothing waits on lean-measure-output.
    Implemented by pull requests: measure-check-decision (#973) and measure-check-prototype (#972).
  }
  step_1["compiler-loop-forms"]
  step_2["lean-measure-output"]
  step_3["measure-check-decision"]
  step_4["measure-check-prototype"]
  pr_973["Pull request #35;973"]
  pr_972["Pull request #35;972"]
  step_4 --> step_1
  step_1 --> step_2
  step_3 --> step_4
  step_3 -->|implemented by| pr_973
  step_4 -->|implemented by| pr_972
  click pr_973 "https://github.com/Ltilak13/ubiq/pull/973"
  click pr_972 "https://github.com/Ltilak13/ubiq/pull/972"
```

**Open the records**

- [Pull request #973](https://github.com/Ltilak13/ubiq/pull/973)
- [Pull request #972](https://github.com/Ltilak13/ubiq/pull/972)
<!-- /ubiq:map -->
