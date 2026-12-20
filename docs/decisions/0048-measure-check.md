---
name: measure-check
question: 358
status: proposed
accept_on_merge: true
decided: 2026-12-19
by: "An agent proposed it for step measure-check-decision of plan measure-check"
options: [prove each measure in Lean, trust the measure sentence and let tests check the loop, check each measure by its syntax with no prover]
outcome:
  - "The compiler checks the measure of each \"Repeat while …\" loop by its syntax. No prover runs, and the check gives no proof obligation to a person or an agent."
  - "In \"The X decreases each time.\", X is a declared field. The type of X is a whole number with a minimum."
  - "Each path through the loop body has a step that lowers X by a positive amount: a whole number of 1 or more, or a value whose type has a minimum of 1 or more. No step in the body raises X or sets it."
  - "A guard before the step that lowers X shows that X stays at or above its minimum: the loop condition, or a step that stops or fails when X is too small. The guard discharges the range obligation of the step."
  - "A measure that the check cannot read is an error with a diagnostic that names the rule it breaks. It is not a proof obligation. The author rewrites the loop, or writes \"This procedure may not end.\" and gives up the termination proof."
  - "\"For each …\" and \"Repeat at most N times …\" need no measure, because their forms are finite. A procedure that says \"This procedure may not end.\" is exempt from the check."
  - "Lean stays optional. The Lean output may carry the measure and prove more, but no build needs Lean to accept a loop."
  - "This amends decision 0010. It answers the point that 0010 leaves open, how the compiler proves that a measure decreases. It does not supersede 0010, so the other outcomes of 0010 still hold."
---

# Check each loop measure by syntax, with no prover

[Decision 0010](0010-total-procedures.md) makes a procedure total by default. A loop takes
one of three forms, and "Repeat while …" must be followed by "The X decreases each time."
0010 leaves one point open, under "Not decided here": how the compiler proves that a
measure decreases. The research leaves it to the arithmetic work in
[what still needs work](../research/markdown-compiler.md#what-still-needs-work). This record
answers that point and amends 0010.

`question` is #358, the issue that 0010 answered. The question is the same question, so
the comment of this record goes on the same issue.

## The question

The measure sentence is a promise in English. Something must check it, or a "Repeat while"
loop that never ends passes the compiler as a total procedure. A proof assistant can check
it, but then each person and agent who writes a loop must read and write a proof. Ubiq checks
its records without an agent and without a person in the loop. A termination check that needs
a prover adds a second way to check a loop when one way is enough.

## Options

- **Prove each measure in Lean.** The compiler writes the measure as a Lean
  `termination_by` clause, and Lean proves that it decreases. A measure can be any
  expression. Every module with a loop then needs Lean, and a failed proof is a Lean error
  that a person or an agent must read and fix with tactics.
- **Trust the measure sentence.** The compiler accepts the sentence, and the scenarios and
  property tests run the loop. A loop that never ends hangs a test run, or passes because no
  test reaches it. "Total" then means "tested", which 0010 already gives to the opt-out.
- **Check each measure by syntax, with no prover.** This is the outcome. The grammar
  restricts what a measure can be, so a fixed set of rules on the parsed loop decides it.
  The check runs in the compiler and needs no tool. A loop that the rules cannot decide is an
  error, and the author rewrites it.

## How the check reads a loop

```markdown
1. Repeat while the remaining is more than 0. The remaining decreases each time.
   1. If the remaining is more than 5:
      1. Decrease the remaining by 2.
   2. Otherwise:
      1. Decrease the remaining by 1.
```

The check finds `remaining` in the declared fields and reads its type. Here the type is a
count, a whole number with a minimum of 0. The body has two paths, one for each branch of
the "If", and each path lowers `remaining` by a literal of 1 or more. On the first path,
the branch condition shows that `remaining` is at least 6 before it drops by 2. On the
second path, the loop condition shows that it is at least 1 before it drops by 1. Each
decrease keeps the value at or above 0, so the type holds and the loop ends.

The rules are syntactic, so each one names its own diagnostic:

| The loop | The diagnostic |
| --- | --- |
| "Repeat while" with no measure sentence | The loop has no measure |
| The measure names a word that is not a declared field | The measure is not a field |
| The type of the field has no minimum | The measure has no minimum |
| One path through the body does not lower the field | The path that does not lower it, by its branch conditions |
| A step lowers it by an amount that can be 0 | The amount is not positive |
| No guard shows the field stays at or above its minimum | The step and the guard that it needs |
| A step in the body raises or sets the field | The step |

A step that stops or fails ends its path. That path leaves the loop, so it need not lower
the measure.

## Why the guard

A whole number with a minimum is a well-founded order: it cannot drop forever. That holds
only while each value stays in the type. Without the guard, "Decrease the remaining by 2"
can take 1 to -1, and the decrease is no longer a step down a bounded order. The
[prototype](../research/prototypes/markdown-compiler/README.md) shows the same fault in its
arithmetic: Lean's subtraction on `Nat` stops at 0, and Python's goes below 0. The guard is
the "discharge each decrease with its guard" of the research's arithmetic work, done by
reading the condition instead of by a proof.

## The contrast with Rattle

Rattle, a verified Rust-like language from Anthropic, also asks for a measure on each loop
that it must prove ends. The measure is a term in the proof language AnTT, in the crate's
`proofs/Invariants.antt`, for example
`loop-index-measure = λ now. length now.bytes - now.index`. The prover then proves that the
term decreases, with a default tactic or a hand-written proof. A measure there can be any
expression, but each loop needs a proof file and a prover.

Ubiq makes the other trade. It restricts the grammar so that a syntactic check decides the
measure. A measure is one field, not an expression, so a loop that needs "the length minus
the index" names a field that holds that number. The check refuses what it cannot read
instead of passing it to a prover. If Rattle becomes a proof backend for ubiq, a measure
that this check accepts maps to one Rattle measure field, and the default tactic can prove
it again. That backend is not decided here.

## What this does not settle

- **Measures that are not one field.** A lexicographic measure, or a measure that is an
  expression, needs a later decision. Until then, such a loop is an error.
- **The exact English.** The grammar step of the compiler owns the sentence patterns. The
  rules above hold for any wording that the grammar gives to the same parts.
- **Running out of repeats.** 0010 makes it a declared error. How "Repeat at most N times"
  names that error is the grammar's work.
- **The real compiler.** The prototype of this decision is a small checker for the loop
  forms alone. Plan [measure-check](../plans/measure-check.md) moves the check into the
  compiler when the compiler has loops.
