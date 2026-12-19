---
name: domain-schema-goal
status: active
summary: Concepts, identities, types, schemas, and supported formats
criteria:
  AC1:
    assessment: unassessed
    support: []
    gap: Criterion needs a recorded review against its acceptance text.
  AC2:
    assessment: partial
    support:
    - feature: frontmatter-schemas
      implementation:
        path: src/ubiq/schemas.py
        anchor: def assess_schemas(
      check:
        path: tests/test_schemas.py
        anchor: def test_native_schema_validates_domain_contract_and_reports_pointer(
    gap: Explicit contracts are supported. Domain inference still needs review.
    untestable: "Whether a domain-specific difference between schemas is justified is a judgment about the domain."
  AC3:
    assessment: unassessed
    support: []
    gap: Criterion needs a recorded review against its acceptance text.
  AC4:
    assessment: unassessed
    support: []
    gap: Criterion needs a recorded review against its acceptance text.
  AC5:
    assessment: partial
    support:
    - feature: record-graphs
      implementation:
        path: src/ubiq/integrity.py
        anchor: def assess_integrity(
      check:
        path: tests/test_integrity.py
        anchor: def test_graph_rejects_invalid_constraints(
    gap: Structural validation does not establish semantic completeness.
    untestable: "The tests check that validation runs and repeats. Whether its measurements describe the quality of a domain model is a judgment."
  AC6:
    assessment: unassessed
    support: []
    gap: Criterion needs a recorded review against its acceptance text.
  AC7:
    assessment: unassessed
    support: []
    gap: Criterion needs a recorded review against its acceptance text.
  AC8:
    assessment: unassessed
    support: []
    gap: Criterion needs a recorded review against its acceptance text.
  AC9:
    assessment: unassessed
    support: []
    gap: Criterion needs a recorded review against its acceptance text.
  AC10:
    assessment: unassessed
    support: []
    gap: Criterion needs a recorded review against its acceptance text.
---

# Goal: explicit domain models

Discovery identifies file groups and naming-field mappings.
[Native validation](../schema-validation.md) enforces explicit type schemas and declared graph integrity.
Domain inference and semantic completeness still require evidence and review.

## Objective

Make Ubiq discern a repository's domains, explain what each domain does and how
it interacts with others, and use that evidence to design explicit frontmatter
schemas. Those schemas should capture nearly all stable, relevant facts needed
to identify, understand, query, validate, and connect each file.

Frontmatter should have the quality of a completed form: named fields, clear
instructions, typed answers, required information, and checkable constraints.
Markdown should explain rationale, examples, and nuance that do not fit structured
fields. Avoid maintaining the same fact independently in both places.

## Scope and ownership

This goal owns domain discovery, record identities, types, schemas, and supported
file formats. Its stable record name remains `domain-schema-goal`.

The [contracts and evidence goal](checkable-contracts-evidence-goal.md) owns validation
outcomes and the limits of evidence. The [adoption and evolution goal](safe-adoption-evolution-goal.md)
owns setup, migration, and maintenance outcomes. Existing AC1–AC10 and their evidence
remain here as shared acceptance obligations. The goal index maps their ownership.

## Formats and taxonomy

Format controls storage, record type controls structure, and domain controls meaning.
Folder location organizes files. Markdown, YAML, and JSON can represent records
when their formats have declared support. Unsupported formats need explicit reporting.

Use existing material to propose concepts and types. Use schemas and relationship
checks to test those proposals, then refine them from the results. A taxonomy
classifies records. A graph also expresses reuse, constraints, and other relationships
across classifications. Neither a directory nor a schema alone proves a domain boundary.

Mixed-format acceptance belongs to AC9. Equivalent records in supported formats
must preserve identity, relevant facts, relationship meaning, and validation outcomes.
This requirement does not claim that arbitrary text formats are supported today.

## Types, values, and schemas

Treat a type as a description of admissible values. A schema is a concrete
representation of some structural or semantic constraints on those values.
A record is a value that can be checked against its declared schema. A schema
document is itself a value governed by a meta-schema. This is already visible
in the binding for schema documents in [ubiq.yaml](../../ubiq.yaml).

For example, an ADR is a value of an ADR record type. Its schema document is
a value checked by a meta-schema. The ADR may also declare constraints on
implementations, but conformance to an ADR is a different relationship from
being an instance of its record type. Identity, type membership, and semantic
relationships must not be conflated.

In a formal type system, types may themselves inhabit higher-level types.
[Lean's universes](https://lean-lang.org/doc/reference/latest/The-Type-System/Universes/)
illustrate how that hierarchy can avoid unrestricted self-reference.
[CUE](https://cuelang.org/docs/tour/basics/types-are-values/) illustrates a
different approach in which constraints and concrete values share a value
model. Neither example implies that a JSON Schema document is already a
dependent type or that Ubiq needs an unbounded hierarchy of meta-schemas.

Prefer modeling an artifact with existing types, schema composition, and
declared relationships before introducing a new primitive. Keep the
meta-model small and explicit; a value may satisfy multiple compatible
schemas, and its storage format does not determine its type. A type describes
possible values, not necessarily a unique domain identity.

This is a design foundation for new schema proposals, not a requirement to
migrate all existing artifacts or replace the current schema standard.

## Discover domains and responsibilities

Use file structure as an initial clue. Inspect file contents, existing glossaries,
metadata, code interfaces, ownership, and dependencies to establish domain boundaries.
Preserve distinctions when the same word has different meanings in different domains.

For each domain, identify:

- Its purpose, responsibilities, and concepts.
- Its inputs, outputs, contracts, and invariants.
- The other domains it depends on or serves.
- How those interactions occur, including calls, events, data exchange, and workflows where applicable.
- The files and observations that support these conclusions, plus unresolved ambiguity.

Separate observed facts from inferred proposals. Missing evidence must remain
visible. A directory name or a plausible description is not sufficient evidence
for a domain boundary or relationship.

## Derive explicit schemas from the files

Distinguish three dimensions: record type controls structure, domain context
controls meaning, and folder location organizes files. Catalog arrays inventory
records and bind them to types. They do not independently duplicate schema definitions.

Provide reusable, versioned schema definitions for each record type, with domain
specializations where the same type needs different fields or constraints.
Keep shared identity and relationship fields consistent across types.
Use an established machine-readable schema standard where it fits.

Inspect representative files and exceptional cases before proposing a schema.
The proposal must identify required and optional fields, data types, descriptions,
allowed values, defaults where justified, and constraints. It must also identify
relationship targets, cardinality, and cross-field or cross-record rules that need
validation beyond individual field types.

Examples of type-specific facts include skill inputs and outputs, rule scope and
enforcement, script arguments and side effects, and hook events and conditions.
Business-domain types need their own vocabulary and constraints. These examples
are starting points, not a closed list of supported types.

Aim for broad semantic coverage through composable schemas. Avoid one oversized
schema filled with fields that do not apply to most records. Unknown information
and intentionally absent information must have distinguishable representations.

## Build the knowledge tree and its relationships

Organize records by domain and type, with stable identities independent of paths.
Represent cross-domain relationships as explicit, typed references. The hierarchy
provides navigation; relationships form a graph across that hierarchy.

Make it possible to answer which records implement a responsibility, which rules
constrain them, what they consume and produce, and what depends on them without
extracting those facts from free prose on every query.

Check missing targets, invalid target types, and incompatible relationships.
Treat cycles according to the relationship's semantics rather than rejecting
all cycles. Preserve identities and reference integrity when files move.

## Make quality measurable

Report schema conformance separately from completeness and semantic coverage.
A populated field is not proof that its value is correct.

Measure at least:

- Record coverage: eligible files assigned to an appropriate type and domain.
- Completeness: required values supplied, with unknown values reported separately.
- Conformance: field types, allowed values, and constraints satisfied.
- Relationship integrity: references resolve and meet target and cardinality rules.
- Evidence coverage: domain and interaction claims trace to supporting sources.
- Semantic coverage: agreed questions about representative files can be answered from frontmatter.
- Drift: structured facts that conflict with their canonical source or schema version.

Define denominators, exclusions, and acceptance targets before evaluating a
representative repository. Do not claim near-complete coverage from a high count
of fields or a single successful example.

## Staged improvement loop

Use the [schema change workflow](../schema-workflow.md) for [schema-staging](../../glossary/schema-staging.md).
The setup or maintenance skill inspects repository changes and selects useful,
evidence-backed additions. It stages each schema change with the corresponding
record migration and tests. The skill tries the candidate against affected
records and invalid cases, then repairs or rejects unsupported changes.

A candidate becomes active through [schema-promotion](../../glossary/schema-promotion.md) only when its migration
passes and the normal checker enforces the new [domain-schema](../../glossary/domain-schema.md). Preserve prior
versions for recovery. Sample success alone does not authorize or establish promotion.

## Acceptance evidence

The goal is achieved when:

1. AC1: Setup can propose evidenced domains, responsibilities, interactions, and record types from repository files.
2. AC2: Each proposed type has an explicit, versioned schema with domain-specific differences where justified.
3. AC3: Users can review uncertain classifications and schema proposals before migration changes existing records.
4. AC4: A record author can use schema descriptions and constraints as a form, with actionable field-level validation errors.
5. AC5: Validation checks individual records and their relationships, with reproducible quality measurements.
6. AC6: Representative queries demonstrate that frontmatter captures most agreed facts about each file without reparsing its Markdown body.
7. AC7: Maintenance detects new types, missing records, schema drift, and changed domain relationships without silently reclassifying existing records.
8. AC8: Migration preserves file content, identities, aliases, and references, and reports unsupported cases explicitly.
9. AC9: Tests cover multiple domains, different schemas within a domain, shared types across domains, mixed file formats, and ambiguous evidence.
10. AC10: Setup and maintenance discover staged candidates, test useful additions, and distinguish rejected, staged, and successfully promoted changes.

Set the numerical coverage targets and representative repositories during design.
The measurements and acceptance criteria must stay visible when the implementation
is evaluated. This document defines the goal; it does not claim that these
capabilities are available today.

Each evidence diagram shows what a criterion tracks and what evidence its
record cites. The issue links track the work. The criterion's cited tests
decide whether it holds. Refresh these views with `ubiq maps --write`.

<details>
<summary>AC2 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC2 base=6ab7cf86b161 -->
```mermaid
flowchart TD
  accTitle: Does domain-schema-goal meet AC2, and what supports it?
  accDescr {
    AC2 is partial.
    Supported by frontmatter-schemas, which cites tests/test_schemas.py test_native_schema_validates_domain_contract_and_reports_pointer.
  }
  goal["domain-schema-goal"]
  criterion["AC2 (partial)"]
  feature_1["frontmatter-schemas"]
  check_1["tests/test_schemas.py#35;def test_native_schema_validates_domain_contract_and_reports_pointer("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  click feature_1 "../../src/ubiq/features/frontmatter-schemas.md"
  click check_1 "../../tests/test_schemas.py#L29"
```

**Open the records**

- [frontmatter-schemas](../../src/ubiq/features/frontmatter-schemas.md)
- [tests/test_schemas.py#def test_native_schema_validates_domain_contract_and_reports_pointer(](../../tests/test_schemas.py#L29)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC5 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC5 base=907eeac5b7c0 -->
```mermaid
flowchart TD
  accTitle: Does domain-schema-goal meet AC5, and what supports it?
  accDescr {
    AC5 is partial.
    Supported by record-graphs, which cites tests/test_integrity.py test_graph_rejects_invalid_constraints.
  }
  goal["domain-schema-goal"]
  criterion["AC5 (partial)"]
  feature_1["record-graphs"]
  check_1["tests/test_integrity.py#35;def test_graph_rejects_invalid_constraints("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  click feature_1 "../../src/ubiq/features/record-graphs.md"
  click check_1 "../../tests/test_integrity.py#L38"
```

**Open the records**

- [record-graphs](../../src/ubiq/features/record-graphs.md)
- [tests/test_integrity.py#def test_graph_rejects_invalid_constraints(](../../tests/test_integrity.py#L38)
<!-- /ubiq:map -->

</details>
