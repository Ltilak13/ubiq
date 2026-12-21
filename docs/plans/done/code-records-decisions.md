---
name: code-records-decisions
status: done
issue: 137
steps:
  identifier-vocabulary:
    decides: identifier-vocabulary
    issue: 141
    requires: []
    status: done
    review:
      by: Ltilak13
      note: Decision 0014 answers the identifier vocabulary question.
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
      untestable: This is a design choice; no executable test can decide the vocabulary rule.
    pr: 388
  code-generation-prototype:
    issue: 142
    requires: []
    status: done
    review:
      by: Ltilak13
      note: The code-generation prototype research answers the prototype question and records its limits.
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
      untestable: This is exploratory research; no executable test can decide whether the prototype is sufficient.
    pr: 388
  test-migration-order:
    decides: gherkin-migration-order
    issue: 143
    requires: [identifier-vocabulary]
    status: done
    review:
      by: Ltilak13
      note: Decision 0016 answers the order and boundary for migrating tests to Gherkin.
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
      untestable: This is a migration policy; no executable test can decide the ordering.
    pr: 387
  skill-procedures:
    decides: skill-procedures
    issue: 151
    requires: []
    status: done
    review:
      by: Ltilak13
      note: Decision 0015 answers where skill procedure records and their contracts live.
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
      untestable: This is a design choice; no executable test can decide the record placement.
    pr: 388
  record-owned-phrases:
    decides: record-owned-phrases
    priority: P2
    requires: []
    status: done
    review:
      by: Ltilak13
      note: Decision 0007 answers the question. A record owns the step phrase of each function.
      at: e27aea28a805002b037ba6966e4d9c3181af61cc
      date: 2026-12-03
      untestable: The question is a design choice, and no test can decide it. The decision record is the proof.
    issue: 354
    pr: 353
  english-source:
    decides: english-source
    requires: []
    status: done
    review:
      by: Ltilak13
      note: Decision 0008 answers the module source-of-truth question.
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
      untestable: This is a design choice; no executable test can decide the source policy.
    issue: 355
    pr: 388
  function-forms:
    decides: function-forms
    requires: []
    status: done
    review:
      by: Ltilak13
      note: Decision 0009 answers how functions choose their implementation form.
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
      untestable: This is a design choice; no executable test can decide the migration form.
    issue: 356
    pr: 388
  compiled-form:
    decides: compiled-form
    requires: []
    status: done
    review:
      by: Ltilak13
      note: Decision 0011 answers the compiled representation and versioning question.
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
      untestable: This is a design choice; no executable test can decide the representation.
    issue: 357
    pr: 388
  total-procedures:
    decides: total-procedures
    requires: []
    status: done
    review:
      by: Ltilak13
      note: Decision 0010 answers the total-procedure and loop-form question.
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
      untestable: This is a design choice; no executable test can decide the termination policy.
    issue: 358
    pr: 388
  grammar-modules:
    decides: grammar-modules
    requires: []
    status: done
    review:
      by: Ltilak13
      note: Decision 0012 answers the grammar module and pattern question.
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
      untestable: This is a design choice; no executable test can decide the grammar boundary.
    issue: 359
    pr: 388
  attempto-research:
    requires: []
    status: done
    review:
      by: Ltilak13
      note: The Attempto research answers which constructs both checkers can support and records its source limits.
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
      untestable: This is a research conclusion; no local executable test can reproduce the external comparison.
    issue: 360
    pr: 388
  pronoun-references:
    decides: pronoun-references
    requires: []
    status: done
    review:
      by: Ltilak13
      note: Decision 0013 answers whether pronouns may be introduced into records.
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
      untestable: This is a language design choice; no executable test can decide the interpretation rule.
    issue: 361
    pr: 388
---

# Investigations for code as records

These investigations support the [code-records-goal](../../goals/code-records-goal.md). The existing
[decision records](../../decisions/README.md) capture the choices already made
about rule evaluation, test bindings, and symbol contracts.

The [Markdown compiler design](../../research/markdown-compiler.md#direction)
sets a direction that these steps turn into decisions. Each step is done when a
decision record, or for research a research document, answers its question:

- `record-owned-phrases`: Should a record own the step phrase of each function? [Decision 0002](../../decisions/0002-gherkin-binding.md) deferred this until literal phrases prove too weak. The design treats a phrase as the function's notation.
- `english-source`: In a module record, is the English the only edited source, with the frontmatter derived from it? This changes the [fact homes policy](../../policies/fact-homes.md) for module records.
- `function-forms`: Does each function choose `bound`, `interpreted`, or `generated`, with `bound` as the default, and does existing code move up these forms one function at a time?
- `compiled-form`: Does ubiq core parse the whole record and export the compiled form as JSON with a JSON Schema, versioned by the meaning-identity hash? The generator moves to its own repository after this step.
- `total-procedures`: Are procedures total by default, with three loop patterns and an opt-in for a procedure that may not end?
- `grammar-modules`: Are sentence patterns records that expand to existing English, imported by a link and private unless exported, with rule shapes as patterns over a small quantified rule form?
- `attempto-research`: Which constructs of Attempto Controlled English can both Lean and Hypothesis check?
- `pronoun-references`: Pronouns are an error until this step ends. Can a pronoun be a link to the value that it names, which a pre-commit hook adds when one value fits? Or does the interpretation rule of Attempto, which the `attempto-research` step reads, work better?

## Investigation results

Completion records the answer to each investigation. Each decision retains its own acceptance status.

- `identifier-vocabulary` — [Derive identifiers from terms](../../decisions/0014-identifier-vocabulary.md).
- `code-generation-prototype` — [Code generation from records](../../research/code-generation-prototype.md).
- `test-migration-order` — [Order for migrating tests to Gherkin](../../decisions/0016-gherkin-migration-order.md).
- `skill-procedures` — [Records for skill scripts and procedures](../../decisions/0015-skill-procedures.md).
- `record-owned-phrases` — [Let records own step phrases](../../decisions/0007-record-owned-phrases.md).
- `english-source` — [Make the English the source for module records](../../decisions/0008-english-source.md).
- `function-forms` — [Choose a form for each function](../../decisions/0009-function-forms.md).
- `compiled-form` — [Export the compiled form from ubiq core](../../decisions/0011-compiled-form.md).
- `total-procedures` — [Make procedures total by default](../../decisions/0010-total-procedures.md).
- `grammar-modules` — [Make sentence patterns records](../../decisions/0012-grammar-modules.md).
- `attempto-research` — [Attempto Controlled English and the two checkers](../../research/attempto-controlled-english.md).
- `pronoun-references` — [Keep pronouns an error](../../decisions/0013-pronoun-references.md).
