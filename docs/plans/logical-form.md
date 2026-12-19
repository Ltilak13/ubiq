---
name: logical-form
status: active
steps:
  logical-form:
    requires: []
    branch: claude/logical-form-decision
    base: main
    pr: 979
  logical-form-prototype:
    requires: [logical-form]
    branch: claude/logical-form-prototype
    base: claude/logical-form-decision
    pr: 978
    checks:
      - tests/test_logical_form_prototype.py:
          - test_each_rule_of_the_record_prints_one_formula
          - test_a_formula_names_only_declared_terms_bound_variables_and_the_printers_fixed_words
          - test_a_one_word_edit_to_a_rule_changes_its_formula_and_no_other
          - test_the_output_is_deterministic_and_the_generated_file_is_current
  logical-form-section:
    requires: [logical-form-prototype]
  logical-form-stale-check:
    requires: [logical-form-section]
---

# Plan: print the logical form of each rule

A module record states its rules in controlled English. This plan makes the compiler print
the first-order reading of each rule next to it, so that a person or an agent can check that
the compiler read the sentence as its author meant. The English stays the only edited source.

[Decision 0045](../decisions/0045-logical-form.md) settles what the view is. It is
`proposed`: the pull request that adds it and this plan is the proposal, and the steps stacked
above it are its prototype
([propose and accept a decision](../decisions/README.md#propose-and-accept-a-decision)).
The plan works toward AC5 of the
[human and agent usability goal](../goals/human-agent-readability-goal.md): an alternative
presentation traces to its authoritative facts, with a check that detects drift. No step lists
that goal in `advances` yet, because AC5 is deferred and this plan does not restate it.

## Steps

- `logical-form`: The owner accepts [decision 0045](../decisions/0045-logical-form.md) by
  merging its pull request.
- `logical-form-prototype`: The
  [Markdown compiler prototype](../research/prototypes/markdown-compiler/README.md) prints each
  rule of its worked example as a formula that names only declared terms, and a one-word edit
  to a rule changes the printed formula. It is throwaway research code, not part of the ubiq
  package.
- `logical-form-section`: The compiler writes the formulas into a derived section of the
  record, and a decision settles where the section sits and whether a preview folds it.
- `logical-form-stale-check`: CI fails when the derived section does not match the rules, as
  it fails for stale derived frontmatter.

## Step map

<details>
<summary>Dependency diagram</summary>

Arrows point from prerequisites to the steps they unlock. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=7d0acc3d2f9f -->
```mermaid
flowchart LR
  accTitle: Which logical-form steps wait on which?
  accDescr {
    logical-form has 4 steps.
    No prerequisites: logical-form.
    logical-form-prototype waits on logical-form.
    logical-form-section waits on logical-form-prototype.
    logical-form-stale-check waits on logical-form-section.
    Nothing waits on logical-form-stale-check.
    Implemented by pull requests: logical-form (#979) and logical-form-prototype (#978).
  }
  step_1["logical-form"]
  step_2["logical-form-prototype"]
  step_3["logical-form-section"]
  step_4["logical-form-stale-check"]
  pr_979["Pull request #35;979"]
  pr_978["Pull request #35;978"]
  step_1 --> step_2
  step_2 --> step_3
  step_3 --> step_4
  step_1 -->|implemented by| pr_979
  step_2 -->|implemented by| pr_978
  click pr_979 "https://github.com/Ltilak13/ubiq/pull/979"
  click pr_978 "https://github.com/Ltilak13/ubiq/pull/978"
```

**Open the records**

- [Pull request #979](https://github.com/Ltilak13/ubiq/pull/979)
- [Pull request #978](https://github.com/Ltilak13/ubiq/pull/978)
<!-- /ubiq:map -->

</details>
