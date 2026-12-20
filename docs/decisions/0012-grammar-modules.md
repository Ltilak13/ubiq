---
name: grammar-modules
question: 137
status: accepted
decided: 2026-12-05
by: Lucas accepted it in the 2026-12-05 design review
built: false
options: [sentence patterns are records that expand to existing English, sentence patterns are fixed in the compiler]
outcome:
  - A grammar module is a set of pattern records. Each pattern is a sentence template that expands to existing English, so a new pattern needs no compiler change.
  - A module imports a grammar with a Markdown link. Patterns are private unless the registry exports them.
  - Two patterns that match one sentence are an error (C005).
  - Rule shapes are patterns that expand into a small core quantified rule form with "each", "no", and "at most one".
  - The quantified form grows toward a fragment of Attempto Controlled English one construct at a time, and a construct is added only when Lean and Hypothesis can both check it.
---

# Make sentence patterns records

The design review proposed that a grammar be a module, not a change to the
compiler. This record accepts that direction. The reasoning is in the
[markdown compiler research](../research/markdown-compiler.md#the-record).

## What changes

- A pattern is a record. It holds a sentence template and what that sentence expands to in the existing English.
- A grammar module is a set of pattern records, imported by a Markdown link from the module that uses it.
- Patterns stay private to their grammar unless the registry exports them.
- Two patterns that match one sentence fail with C005, so a sentence has one meaning.
- The rule shapes of the prototype become patterns that expand into the core quantified rule form.

## What stays

- The compiler gains no new node or emitter for a pattern that expands to existing English. [The research](../research/markdown-compiler.md#adding-a-target-or-a-pattern) counts that cost.
- The closed grammar of the compiler does not grow in this step.

## Not decided here

- Which constructs of Attempto Controlled English enter the core form. The [attempto-research step](../plans/done/code-records-decisions.md) answers that question.
- The Lark grammar that parses patterns, and the exact syntax of an import or an export. The [compiled-form](../plans/done/code-records-decisions.md) and grammar work decide those.
- Pronouns in rules. The [pronoun-references step](../plans/done/code-records-decisions.md) decides them.
