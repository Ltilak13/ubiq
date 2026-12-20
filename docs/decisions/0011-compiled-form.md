---
name: compiled-form
question: 137
status: accepted
decided: 2026-12-05
by: Lucas accepted it in the 2026-12-05 design review
built: false
options: [each generator parses the English itself, ubiq core exports the compiled form as JSON with a JSON Schema versioned by the meaning-identity hash]
outcome:
  - Ubiq core parses and checks the whole record with Lark, and inflect supplies the English morphology. Lark and inflect install as an optional extra, as quick adoption AC3 asks of the Gherkin scenario checks. The core linker keeps only its own parsing dependencies.
  - "`ubiq export ir` writes the compiled form as JSON, and a JSON Schema describes that JSON."
  - Until the meaning-identity hash exists, the compiled form carries a plain schema version. The meaning-identity hash of the ubiquitous meaning goal then becomes its version.
  - The generator moves to its own repository after this decision lands, and it imports ubiq's schemas.
---

# Export the compiled form from ubiq core

The [markdown compiler design](../research/markdown-compiler.md#architecture)
puts the parser in ubiq core, so every generator reads one compiled form and
none parses English on its own. The compiled form is the typed tree of the
record, the intermediate representation that the design calls the IR. Ubiq
exports it as data, so a generator in another repository can read it without
Lark or the grammar.

## What changes

- Ubiq core owns parsing and checking of the whole record. A generator that
  needs the meaning of a record reads the export.
- The export is a JSON file, and the JSON Schema that ubiq publishes describes
  it. A generator checks its input against that schema.
- Until the meaning-identity hash exists, the export carries a plain schema
  version. The version then becomes the meaning-identity hash of a term's
  definition, as the [ubiquitous meaning goal](../goals/ubiquitous-meaning-goal.md#meaning-identity)
  defines it. A generator can then tell which meaning it was built from.
- Lark and inflect install as an optional extra. The core linker keeps only its
  own parsing dependencies, as [quick adoption](../goals/quick-adoption-goal.md)
  AC3 requires, and AC3 also asks that the Gherkin scenario checks install as
  an extra.

## What stays

- Contracts stay JSON Schema, and the Python signature stays a view, as
  [decision 0003](0003-symbol-records.md) says. The export adds a compiled
  form beside those schemas and does not replace them.
- The generator is still in this example until the format is decided. It moves
  only after this decision is accepted.

## Not decided here

- The shape of the JSON, the nodes of the IR, and the schema's layout. The
  research describes the IR, and the format is a later change.
- When the meaning-identity hash is computed. The goal lists it as a
  criterion, and this record does not make it a criterion. The plain schema
  version holds until then.
- The generator's new repository, its dependencies, and its targets. The
  [plan](../plans/done/code-records-decisions.md) orders those steps.
- No code is added. `ubiq export ir` does not exist yet.
