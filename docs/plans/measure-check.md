---
name: measure-check
status: active
steps:
  measure-check-decision:
    requires: []
    branch: claude/measure-check-decision
    base: main
    pr: 973
  measure-check-prototype:
    requires: [measure-check-decision]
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

<!-- ubiq:map preset=plan-prerequisites base=3a6e50c4ebe9 -->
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
    Implemented by pull requests: measure-check-decision (#973).
  }
  step_1["compiler-loop-forms"]
  step_2["lean-measure-output"]
  step_3["measure-check-decision"]
  step_4["measure-check-prototype"]
  pr_973["Pull request #35;973"]
  step_4 --> step_1
  step_1 --> step_2
  step_3 --> step_4
  step_3 -->|implemented by| pr_973
  click pr_973 "https://github.com/Ltilak13/ubiq/pull/973"
```

**Open the records**

- [Pull request #973](https://github.com/Ltilak13/ubiq/pull/973)
<!-- /ubiq:map -->
