---
name: code-records-decisions
status: active
issue: 137
trunk: main
steps:
  identifier-vocabulary:
    issue: 141
    requires: []
  code-generation-prototype:
    issue: 142
    requires: []
  test-migration-order:
    issue: 143
    requires: [identifier-vocabulary]
  skill-procedures:
    issue: 151
    requires: []
  record-owned-phrases:
    priority: P2
    requires: []
---

# Open questions for code as records

These investigations support the [[goal:code-records-goal]]. The existing
[decision records](../decisions/README.md) capture the choices already made
about rule evaluation, test bindings, and symbol contracts.

The `record-owned-phrases` step asks whether a record should own the step
phrase of each function. [Decision 0002](../decisions/0002-gherkin-binding.md)
deferred this until literal phrases prove too weak. The
[Markdown compiler design](../research/markdown-compiler.md#where-this-departs-from-recorded-decisions)
treats a phrase as the function's notation and proposes that the record own it.
The step is done when a decision record answers the question.
