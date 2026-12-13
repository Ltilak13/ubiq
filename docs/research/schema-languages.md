# Schema languages for ubiq's contracts

Status: research. This document compares JSON Schema with other schema
languages for ubiq's record contracts, and says how schemas could relate to
Gherkin scenarios. [Decision 0018](../decisions/0018-schema-contract.md)
proposes its outcome, and the [schema authoring plan](../plans/schema-authoring.md)
orders the work. It answers, in part, two open questions of the
[code records goal](../goals/code-records-goal.md): which constraints JSON Schema
or CUE can already express, and where a more expressive type system would cost
more than it checks.

## Sources and limits

The project facts come from these records:

- [Decision 0001](../decisions/0001-rule-language.md) chose JSON Schema plus a
  selector form for interpreted checks, and rejected CUE because it needs a Go binary.
- [Decision 0003](../decisions/0003-symbol-records.md) declares symbol contracts as
  JSON Schema, partly because OpenRPC, MCP tool definitions, and Zod 4 registries
  exchange JSON Schema.
- [Decision 0007](../decisions/0007-record-owned-phrases.md) and
  [decision 0011](../decisions/0011-compiled-form.md) both keep contracts in JSON Schema.
- The [schema change workflow](../../skills/references/schema-workflow.md) already
  allows a Zod source that exports JSON Schema, and rejects a lossy export.
- The [Markdown compiler design](markdown-compiler.md) makes JSON Schema one output
  of the record's English, not a language that people write.

The tool facts come from these pages, read on 2026-12-11:

- [How CUE works with JSON Schema](https://cuelang.org/docs/concept/how-cue-works-with-json-schema/)
  and [converting CUE to JSON Schema](https://cuelang.org/docs/tutorial/converting-cue-to-json-schema/)
- [Pkl's `org.json_schema` package](https://pkl-lang.org/package-docs/pkg.pkl-lang.org/pkl-pantry/org.json_schema/1.0.5/index.html),
  [the Pkl issue on JSON Schema](https://github.com/apple/pkl/issues/92), and
  [pkl-python on PyPI](https://pypi.org/project/pkl-python/)
- [LinkML's JSON Schema generator](https://linkml.io/linkml/generators/json-schema.html)
  and [LinkML slots](https://linkml.io/linkml/schemas/slots.html)

Only LinkML was run against this repository, in the
[LinkML trial](#linkml-trial-results). The other verdicts are judgments from the
pages above and from the records.

## What JSON Schema costs here

Ubiq's own schemas in `.ubiq/schemas/` are 18 files and about 1,150 lines of
JSON. The cost is in writing and reading them, not in what they can express.
Field checks, enums, patterns, `dependentRequired`, and `if`/`then` cover the
single-record rules. Two needs fall outside JSON Schema, and ubiq already
covers both:

- Rules across records: the `x-ubiq` extension and the `x-ubiq-ref` annotation
  ([native schema validation](../schema-validation.md)).
- Richer rules across fields: CUE in the [no-code checks recipe](../no-code-checks.md).

`schemas.py` loads a YAML schema file as well as a JSON one, so the verbosity
has a fix that adds no dependency.

## The candidates

| Language | Runs in | Exports JSON Schema | Fit for ubiq |
| --- | --- | --- | --- |
| JSON Schema 2020-12 | Python (`jsonschema`, already a dependency) | It is JSON Schema | The contract that decisions 0001, 0003, 0007, and 0011 name. |
| Zod 4 | TypeScript, at run time | Yes, `z.toJSONSchema` | Wrong runtime for a Python linker. Useful as a source in a TypeScript repository, as the schema change workflow already allows. |
| Pkl | A JVM or a native binary. The Python binding is a third-party v0 package. | No. Pkl imports JSON Schema through `org.json_schema`, and the maintainers listed no generator for the other direction. | It has the same binary cost that decision 0001 refused for CUE, and it cannot export the contract. It is not a fit. |
| CUE | A Go binary | Yes, `cue def --out jsonschema`, which is experimental and writes Draft 2020-12 | Already the cross-field checker in the no-code recipe. It could be a source, but its export may change between releases. |
| LinkML | Python | Yes, `gen-json-schema` | Written in YAML. It has classes, typed slot ranges, and cardinality, which overlap `x-ubiq-ref` and the record graph. Its generator rolls inherited slots down into each class. |

TypeSpec, KCL, Nickel, Dhall, and JSON Type Definition were not compared in
detail. Each is tied to its own toolchain or expresses less than JSON Schema.

### Why LinkML is worth a trial

The [domain model goal](../goals/domain-schema-goal.md) asks for typed relationships
between records, their cardinality, and domain specializations of shared types.
Ubiq builds these by hand in `x-ubiq` and `x-ubiq-ref`. LinkML models them
directly, generates JSON Schema from them, and runs in Python.

The trial must answer these questions:

- Does the generated JSON Schema keep every constraint that the current schema
  requires? The schema change workflow rejects a lossy export.
- Can `x-ubiq-ref` travel through LinkML annotations into the generated schema?
  The generator docs do not say how annotations are written out.
- Is the dependency acceptable as an optional extra for authors only, so that
  `ubiq check` still reads only the generated JSON Schema?
- Does a second source language conflict with [decision 0008](../decisions/0008-english-source.md),
  which makes a module record's English its only edited source? For module records,
  the English is the source. A LinkML source could only apply to records that are
  not modules.

## Gherkin and schemas

The [fact homes policy](../policies/fact-homes.md) gives values and contracts to
frontmatter and schemas, and behavior to Gherkin. Ubiq already connects the two
in two places:

- [Decision 0002](../decisions/0002-gherkin-binding.md) has `ubiq check` report
  unknown field names in step text, and the `fence-field-checks` step of the
  [no-code dogfood plan](../plans/no-code-dogfood.md) checks field names in
  configured fenced blocks.
- [Decision 0007](../decisions/0007-record-owned-phrases.md) puts each step phrase
  on the function's symbol record, whose params are JSON Schema. A step's
  arguments therefore already have a contract.

Two further links would keep each fact in its home:

1. **Schema-typed step arguments.** A step argument, docstring, or data table can
   name a schema location, such as `plan.yaml#/properties/steps`. `ubiq check` then
   validates the scenario's data against it before any scenario runs. Most scenario
   setup in this repository is frontmatter, so this check would cover much of it.
   It extends `fence-field-checks` from field names to values.
2. **Invalid schema examples as Scenario Outlines.** Step 6 of the schema change
   workflow asks for invalid examples. For a repository's own domain schemas, these
   can be `Examples:` rows of input, expected code, and JSON Pointer. This applies
   only to user-authored schemas. [Decision 0016](../decisions/0016-gherkin-migration-order.md)
   keeps ubiq's own schema and diagnostic tests in Python.

## Findings

- JSON Schema stays the contract. Every recorded decision names it, it runs with
  the existing dependency, and other tools exchange it.
- The verbosity is fixed most cheaply by writing schemas in YAML, which ubiq
  already loads.
- Pkl and Zod are not sources for ubiq's own schemas. Zod remains an option for
  TypeScript repositories that use ubiq.
- CUE and LinkML can each generate JSON Schema. LinkML matches the domain model
  goal more closely and runs in Python, so it gets a trial first.
- Schema-typed step arguments are the most direct link between Gherkin and
  schemas. They belong after `fence-field-checks` in the no-code dogfood plan.
- LinkML 1.12.1 failed the trial (below). It is not a source for ubiq's own
  schemas; [decision 0019](../decisions/0019-linkml-source.md) records that outcome.

## LinkML trial results

The `linkml-trial` step of the [schema authoring plan](../plans/schema-authoring.md)
wrote the plan schema (`plan.yaml` with the `tracking.yaml` and `primitives.yaml`
parts it uses) in LinkML, generated JSON Schema from it with `gen-json-schema
--closed`, and validated the same values against both. The source, the comparison
script, and the commands are in [docs/research/prototypes/linkml-trial](prototypes/linkml-trial/README.md).
The trial ran LinkML 1.12.1 on 2026-12-12.

The generated schema agreed with `plan.yaml` on 11 of 24 cases:

- It rejects 6 of the 10 plan records in `docs/plans/` that `plan.yaml` accepts,
  for two reasons: 57 steps give `pr` as one number, and 16 steps set
  `scenario: true`.
- A step's `pr` may be one number or a list. A LinkML slot is either single or
  multivalued, so the generated schema accepts only the list.
- `scenario: true` is rejected. LinkML has no boolean constant: `equals_string`
  writes the string `"true"` as the `const` of a boolean, and `equals_expression`
  writes no constraint at all.
- It accepts 5 values that `plan.yaml` rejects: a step key that is not a slug, a
  step written as a bare list (LinkML's compact dictionary form), repeated
  `requires` or `checks` entries, and an explicit `null` for an optional field.
  `list_elements_unique` is not written out as `uniqueItems`.
- `moved_from` without `issue`, an unknown field, an empty `steps`, an unknown
  step status, and `scenario: false` agree. LinkML's `rules` became `if`/`then`.

The trial questions:

- **Does the generated schema keep every required constraint?** No. It loses the
  step key pattern, `uniqueItems`, the single-or-list `pr`, the boolean constant,
  and the ban on `null`. The schema change workflow rejects a lossy export.
- **Can `x-ubiq-ref` travel through LinkML annotations?** No. An annotation's value
  must be a scalar, so the edge must be a JSON string, and the generator writes no
  annotation into the JSON Schema. Every relationship ubiq checks would be lost.
- **Is the dependency acceptable as an author-only extra?** It installs from PyPI
  into its own environment, and `ubiq check` would read only the generated file,
  so the dependency itself is not the obstacle. The output is: the generator writes
  Draft 2019-09, and ubiq reports E008 for any dialect but 2020-12.
- **Does a second source conflict with decision 0008?** Not for plan records, which
  are not modules. The question is moot once LinkML is rejected.

Each loss could be patched by post-processing the generated file. That would make
the post-processor the real source, with LinkML adding a second language and no
check that the YAML schema does not already give.
