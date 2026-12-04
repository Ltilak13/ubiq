---
name: function-forms
question: 137
closes: false
status: proposed
decided: 2026-12-04
by: Proposed from the 2026-12-03 design review
options: [every function stays bound, each function chooses a form with bound as the default, a whole module moves to generated at once]
outcome:
  - Each function's symbol record declares one `form` that is `bound`, `interpreted`, or `generated`. A function that declares no form is `bound`.
  - Bound means hand-written and checked against its record. Interpreted makes the procedure a reference model. Generated makes the procedure the shipped code.
  - Existing code moves up the forms one function at a time. Each step must pass the checks of the step before it, so the model and the old code agree before generated code replaces the old code.
---

# Choose a form for each function

The [markdown compiler design](../research/markdown-compiler.md#depth-and-evidence)
gives each function a form. Today every symbol record is `bound`. The
[symbol schema](../../.ubiq/schemas/symbol.json) already allows the three
values, but it requires `form`, so letting a function omit it and default to
`bound` is a later schema change.

## What changes

- A function moves to `interpreted` or `generated` only in its own step, and
  only when its procedure is in the record's English.
- Bodies stay out of frontmatter. The [code as records goal](../goals/code-records-goal.md#scope)
  still holds: a procedure is English in the record, and the frontmatter names
  the function and its contract.

## What stays

- [Decision 0003](0003-symbol-records.md) holds: contracts are JSON Schema, and
  the Python signature is a view.
- Bound functions keep their checks: phrases, scenarios, and generated property
  tests.

## Not decided here

- Whether the schema makes `form` optional. The symbol schema requires it today,
  so a default of `bound` needs a schema change in a later pull request.
- What `interpreted` means in the goal. The [code as records goal](../goals/code-records-goal.md#scope)
  table describes Interpreted as data run by a generic engine. This design uses
  the word for a procedure checked as a reference model. One meaning has to win
  before the table changes.
- Loops, termination, and which function moves first. Procedures being total by
  default is a separate step, `total-procedures`.
