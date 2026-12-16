---
name: schema-contract
question: 89
status: accepted
decided: 2026-12-11
by: Lucas accepted it after reviewing pull request 486
built: true
options: [JSON Schema written as JSON, JSON Schema written as YAML, Pkl as the source, Zod as the source, CUE as the source, LinkML as the source]
outcome:
  - JSON Schema 2020-12 stays the contract that ubiq validates and exports. Decisions 0001, 0003, 0007, and 0011 stand.
  - A schema file may be YAML, and ubiq's own schemas in `.ubiq/schemas/` move to YAML.
  - A schema may be generated from another language when the generated JSON Schema is committed, bound, and keeps every required constraint. Ubiq core adds no dependency on that language.
  - Pkl is not adopted. It needs a JVM or a native binary and cannot export JSON Schema.
  - Whether LinkML becomes the source of ubiq's own schemas waits on the linkml-trial step of the schema-authoring plan.
closes: false
---

# Keep JSON Schema as the contract

The [schema languages research](../research/schema-languages.md) compares JSON
Schema with Zod, Pkl, CUE, and LinkML. Every recorded decision that touches
contracts names JSON Schema, and `jsonschema` is already a dependency, so the
contract stays. The cost of the current schemas is in writing and reading
them. YAML lowers that cost with no new dependency.

A generated schema follows the rule that the
[schema change workflow](../../skills/references/schema-workflow.md) already
sets for Zod: one canonical definition, and no lossy export of a required
constraint. Ubiq checks only the generated JSON Schema.

## What stays

- [Decision 0001](0001-rule-language.md): interpreted checks use JSON Schema
  plus selectors.
- [Decision 0003](0003-symbol-records.md): symbol contracts are JSON Schema.
- [Decision 0008](0008-english-source.md): a module record's English is its
  only edited source. A generated schema source applies only to records that
  are not modules.

## Not decided here

- Whether LinkML or CUE becomes the source of ubiq's own schemas. The
  [schema authoring plan](../plans/schema-authoring.md) tests LinkML first.
- How Gherkin step arguments name a schema location. The research describes
  the idea, and the [no-code dogfood plan](../plans/no-code-dogfood.md) would
  own it as a step.
- No code is added.

`closes` is `false` because question #89 is the domain model goal's AC2
criterion issue, which this decision answers only in part.
