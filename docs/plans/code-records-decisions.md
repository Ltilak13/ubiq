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
    status: done
    review:
      by: Lucas decided
      note: Decision 0007 answers the question. A record owns the step phrase of each function.
      at: e27aea28a805002b037ba6966e4d9c3181af61cc
      date: 2026-12-03
      untestable: The question is a design choice, and no test can decide it. The decision record is the proof.
  english-source:
    requires: []
  function-forms:
    requires: []
  compiled-form:
    requires: []
  total-procedures:
    requires: []
  grammar-modules:
    requires: []
  attempto-research:
    requires: []
  pronoun-references:
    requires: []
---

# Open questions for code as records

These investigations support the [[goal:code-records-goal]]. The existing
[decision records](../decisions/README.md) capture the choices already made
about rule evaluation, test bindings, and symbol contracts.

The [Markdown compiler design](../research/markdown-compiler.md#direction)
sets a direction that these steps turn into decisions. Each step is done when a
decision record, or for research a research document, answers its question:

- `record-owned-phrases`: Should a record own the step phrase of each function? [Decision 0002](../decisions/0002-gherkin-binding.md) deferred this until literal phrases prove too weak. The design treats a phrase as the function's notation.
- `english-source`: In a module record, is the English the only edited source, with the frontmatter derived from it? This changes the [fact homes policy](../policies/fact-homes.md) for module records.
- `function-forms`: Does each function choose `bound`, `interpreted`, or `generated`, with `bound` as the default, and does existing code move up these forms one function at a time?
- `compiled-form`: Does ubiq core parse the whole record and export the compiled form as JSON with a JSON Schema, versioned by the meaning-identity hash? The generator moves to its own repository after this step.
- `total-procedures`: Are procedures total by default, with three loop patterns and an opt-in for a procedure that may not end?
- `grammar-modules`: Are sentence patterns records that expand to existing English, imported by a link and private unless exported, with rule shapes as patterns over a small quantified rule form?
- `attempto-research`: Which constructs of Attempto Controlled English can both Lean and Hypothesis check?
- `pronoun-references`: Pronouns are an error until this step ends. Can a pronoun be a link to the value that it names, which a pre-commit hook adds when one value fits? Or does the interpretation rule of Attempto, which the `attempto-research` step reads, work better?
