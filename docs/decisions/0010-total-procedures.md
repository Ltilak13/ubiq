---
name: total-procedures
question: 137
status: accepted
decided: 2026-12-05
by: Lucas accepted it in the 2026-12-05 design review
built: false
options: [procedures are total by default, with three loop forms and an opt-in for a procedure that may not end, every procedure may loop without a bound and only tests check it]
outcome:
  - A procedure is total by default. A proof of its termination is required, and the compiler checks the loop forms below.
  - A loop takes one of three forms. "For each …" goes over a finite collection. "Repeat while …" must be followed by "The X decreases each time.", which names a measure. "Repeat at most N times …" gives a fixed limit.
  - Running out of repeats is a declared error. The procedure does not stop silently.
  - A procedure that says "This procedure may not end." is exempt from the termination proof. Only tests check it.
---

# Make procedures total by default

The [markdown compiler design](../research/markdown-compiler.md#direction) says
that procedures are total by default, and its
[departures table](../research/markdown-compiler.md#where-this-departs-from-recorded-decisions)
lists this record as the change to the
[code-records scope](../goals/code-records-goal.md#scope). That scope says that
a record holds no algorithm bodies in frontmatter and no programming language.
This record does not change that scope. It decides what the English of a
procedure may promise about termination.

## What changes

- A procedure in the English is total unless it says otherwise.
- Each loop is one of the three forms in the outcome. Any other loop is an error
  until a later decision adds a form.
- The opt-in sentence, "This procedure may not end.", gives up the proof for that
  procedure. Its scenarios and property tests still run.

## What stays

- Contracts and scenarios keep their current form. A procedure still cannot
  reach the frontmatter, and the English stays the only edited source.
- The rule of the [code-records scope](../goals/code-records-goal.md#scope) that
  bodies stay out of frontmatter still holds.

## Not decided here

- Whether a procedure is `bound`, `interpreted`, or `generated`. That is the
  `function-forms` step of the [code-records-decisions plan](../plans/done/code-records-decisions.md),
  and another pull request argues it. This record does not depend on its outcome.
- How the compiler proves a measure decreases. The research leaves that to the
  arithmetic work in
  [what still needs work](../research/markdown-compiler.md#what-still-needs-work).
- The exact English of the loop forms. The grammar step owns the sentence patterns.
- Whether a procedure with the opt-in may be used by a total procedure.
