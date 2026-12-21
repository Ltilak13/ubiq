---
name: assumption-report
status: active
steps:
  assumption-report-decision:
    decides: assumption-report
    requires: []
    branch: claude/assumption-report-decision
    base: main
    pr: 976
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision assumption-report by merging pull request 976."
      at: c3dc5b6b6cd55738288c7c8843feee8c495e3d09
      date: 2026-12-20
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  trusted-base:
    requires: [assumption-report-decision]
    branch: claude/assumption-report-trusted-base
    base: claude/assumption-report-decision
    pr: 975
    checks:
      - tests/test_assumption_report_prototype.py:
          - test_the_trusted_base_names_each_third_party_module_that_the_compiler_imports
          - test_the_trusted_base_names_the_emitter_of_each_generated_file
          - test_a_page_that_omits_an_imported_module_is_caught
  assumption-json:
    requires: [assumption-report-decision]
    branch: claude/assumption-report-prototype
    base: claude/assumption-report-trusted-base
    pr: 974
    checks:
      - tests/test_assumption_report_prototype.py:
          - test_a_bound_function_is_listed_with_its_contract_taken_as_given
          - test_an_adapter_names_the_scenarios_that_call_it_and_the_rules_over_every_action
          - test_a_procedure_that_may_not_end_is_listed_with_no_termination_proof
          - test_the_search_does_not_run_an_adapter_and_each_rule_says_so
          - test_the_bounded_check_reports_the_depth_and_cases_that_compile_py_explores
          - test_the_worked_example_assumes_no_adapter_and_no_procedure_that_may_not_end
          - test_a_function_without_a_procedure_that_is_not_bound_is_still_an_error
          - test_the_command_writes_the_report_as_json
  assumptions-in-compiled-form:
    requires: [assumption-json]
---

# Plan: assumption report

A compiled result says what kind of check passed: [decision 0030](../decisions/0030-evidence-citations.md)
names its strength. This plan makes the result also say what the check took as given, such as
the contract of a hand-written adapter, a procedure with no termination proof, and the depth
of a bounded check. It works toward criterion AC3 of the
[checkable contracts and evidence goal](../goals/checkable-contracts-evidence-goal.md#acceptance-evidence).
No step lists that goal in `advances`, because its criteria are deferred.

[Decision 0047](../decisions/0047-assumption-report.md) is `proposed`. The pull request that
adds it and this plan is the proposal, and the steps stacked above it are its prototype
([propose and accept a decision](../decisions/README.md#propose-and-accept-a-decision)).

## Steps

- `assumption-report-decision`: The owner accepts
  [decision 0047](../decisions/0047-assumption-report.md) by merging its pull request.
- `trusted-base`: A page in the Markdown compiler prototype lists each part that the compiler
  trusts, and what a bug in each part would let through. A test fails when the compiler imports
  a third-party module that the page does not list.
- `assumption-json`: A prototype script reads a module record with the prototype compiler and
  writes its assumptions as JSON: the contract of each `bound` function, each procedure that may
  not end, and each bounded check with its depth and argument values.
- `assumptions-in-compiled-form`: The compiled form that `ubiq export ir` writes
  ([decision 0011](../decisions/0011-compiled-form.md)) carries the assumption list of each
  module. This step waits on the format of the compiled form.

A step gets `checks:` in the pull request that starts its work.

## Step order

Arrows point from prerequisites to the steps they unlock. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=40cef86183a8 -->
```mermaid
flowchart LR
  accTitle: Which assumption-report steps wait on which?
  accDescr {
    assumption-report has 4 steps.
    No prerequisites: assumption-report-decision.
    assumption-json waits on assumption-report-decision.
    assumptions-in-compiled-form waits on assumption-json.
    trusted-base waits on assumption-report-decision.
    Nothing waits on assumptions-in-compiled-form and trusted-base.
    Implemented by pull requests: assumption-json (#974), assumption-report-decision (#976) and trusted-base (#975).
  }
  step_1["assumption-json"]
  step_2["assumption-report-decision"]
  step_3["assumptions-in-compiled-form"]
  step_4["trusted-base"]
  pr_974["Pull request #35;974"]
  pr_976["Pull request #35;976"]
  pr_975["Pull request #35;975"]
  step_2 --> step_1
  step_1 --> step_3
  step_2 --> step_4
  step_1 -->|implemented by| pr_974
  step_2 -->|implemented by| pr_976
  step_4 -->|implemented by| pr_975
  click pr_974 "https://github.com/Ltilak13/ubiq/pull/974"
  click pr_976 "https://github.com/Ltilak13/ubiq/pull/976"
  click pr_975 "https://github.com/Ltilak13/ubiq/pull/975"
```

**Open the records**

- [Pull request #974](https://github.com/Ltilak13/ubiq/pull/974)
- [Pull request #976](https://github.com/Ltilak13/ubiq/pull/976)
- [Pull request #975](https://github.com/Ltilak13/ubiq/pull/975)
<!-- /ubiq:map -->
