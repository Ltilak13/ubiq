---
name: logical-form
question: 137
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-19
by: proposed in a Claude Code session on 2026-12-19, for step logical-form of plan logical-form
built: false
options: [print no logical form, print the Lean theorem of each rule, print a first-order formula of each rule as a derived view, let authors write the rule in logical symbols as the source]
outcome:
  - "The Markdown compiler prints the logical form of each rule of a module record next to the rule, as a derived, read-only view. A person or an agent reads it to check that the compiler read the sentence as its author meant."
  - "The logical form is first-order notation: `∀`, `∃`, `¬`, `∧`, `∨`, `→`, `=`, and the relations of the types. A rule that is an invariant quantifies over the reachable states of the module. A rule that holds by type quantifies over every value and says that it holds by type."
  - "A formula names only the declared terms of the record, bound variables, and a small fixed set of printer words, such as `Reachable` and `ok`. The compiler prints a declared term in snake case, so the reader can find each word of the formula in the frontmatter."
  - "The English stays the only source that people and agents edit ([decision 0008](0008-english-source.md)). Nobody edits the logical form. The compiler writes it, and a stale logical form is an error, as a stale derived frontmatter is."
  - "The logical form is one more concrete syntax of the one intermediate representation, next to Gherkin, Lean, JSON Schema, and Python. It adds no node to the representation and no rule pattern to the grammar."
---

# Print the logical form of each rule

## The question

A module record states its rules in controlled English
([decision 0008](0008-english-source.md)). The compiler reads each sentence into one
typed tree and prints that tree as Lean, Python, and checks
([markdown compiler research](../research/markdown-compiler.md#one-model-several-notations)).
A reader of the record sees the sentence and, if a check fails, a counterexample. The reader
does not see what the compiler understood. A sentence can read well and still compile to a
weaker or a different rule than its author meant: "the total units of each item" can become
a rule about one item, and "never zero" a rule about negative numbers.

The Lean file shows the reading, but only to a reader who knows Lean, and among the types,
procedures, and proofs of the whole module. Attempto's parser has the same problem and answers
it with a paraphrase: it prints each sentence back in a fixed form, so the writer can check the
reading ([Attempto research](../research/attempto-controlled-english.md)).

Rattle's README lists the same problem as an open question, "contract legibility": how to make
contracts legible to human readers who do not know the proof language. This decision answers it
for ubiq from the other side. The source is the English that people read, and the formal view is
printed from it.

## Options

- **Print no logical form.** Nothing changes. The reader trusts the grammar, or reads the Lean
  file. A wrong reading shows only when a check fails, and a weaker rule can pass every check.
- **Print the Lean theorem of each rule.** The compiler has it already. It is exact, but it
  shows Lean's names, its `Except` type, and its binders. A reader must know Lean to check it,
  which is the problem that "contract legibility" names.
- **Print a first-order formula of each rule as a derived view.** The notation is old and
  widely taught. It shows the quantifiers, the scope of each one, and which state each term
  reads, in one line, with the record's own words. It does not depend on a proof assistant: the
  compiler prints it from the tree, as it prints Gherkin. This is the outcome.
- **Let authors write the rule in logical symbols as the source.** Rejected. It breaks
  [decision 0008](0008-english-source.md): the English would no longer be the one edited
  source, and two sources of one rule can disagree. Most readers of a record read English
  faster than symbols, so the source would get harder to read for the people it is for.

## What changes

The compiler writes the formula of each rule beside the rule, in a section that it owns, as it
owns the Definitions section today. CI fails when that section is stale. A formula names only
declared terms, bound variables, and the printer's fixed words, so it adds no vocabulary.

The record keeps one meaning in one place. The formula is an alternative presentation that
traces to the sentence it came from, and the staleness check detects drift. That is what AC5
of the [human and agent usability goal](../goals/human-agent-readability-goal.md) asks of an
alternative presentation. This decision does not change that criterion's assessment.

## What this does not settle

- Temporal and deontic words. "Eventually", "until", "must", and "may" have no logical form
  here, because the grammar does not read them yet. A later decision adds an operator for each
  one when the grammar does.
- The layout of the derived section: where it sits, whether a formula follows each rule or
  all formulas follow the list, and whether a preview folds it. The `logical-form-section`
  step of [plan logical-form](../plans/logical-form.md) settles it.
- Procedures and scenarios. This decision prints rules only. A procedure's pre- and
  postconditions can get a logical form later.
- Proof. A printed formula is a reading, not a proof. The scenarios, bounded checks, and Lean
  proofs that the compiler emits stay the evidence that a rule holds.
- The export format. The formula is printed from the compiled form that
  [decision 0011](0011-compiled-form.md) exports, and this decision adds no field to it.
