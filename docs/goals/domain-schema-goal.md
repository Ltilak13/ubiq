---
name: domain-schema-goal
status: active
summary: Concepts, identities, types, schemas, and supported formats
criteria:
  AC1:
    assessment: partial
    support:
    - feature: glossary
      implementation:
        path: src/ubiq/discovery.py
        anchor: def discover(
      check:
        path: tests/test_discovery.py
        anchor: def test_discover_groups_assets_and_distinguishes_context_evidence(
    - feature: glossary
      implementation:
        path: src/ubiq/discovery.py
        anchor: def discover(
      check:
        path: tests/test_discovery.py
        anchor: def test_discover_respects_config_ignore_and_does_not_invent_contexts(
    - feature: glossary
      implementation:
        path: src/ubiq/discovery.py
        anchor: def discover(
      check:
        path: tests/test_discovery.py
        anchor: def test_schema_proposals_follow_file_metadata_and_keep_mixed_formats_separate(
    gap: "Discovery proposes asset groups, candidate contexts with the kind of evidence for each (a directory or a glossary), and per-file schema proposals with the evidence for their namespace, and it invents no context from a generic folder name. It proposes no responsibilities or interactions, and no proposal says which observation supports it or leaves an ambiguity unresolved. No review has judged the whole criterion."
    missing_checks: "A test on a fixture repository that setup proposes a domain's responsibilities and its interactions with another domain, each with the files that support it, and lists a claim that no file supports as unresolved."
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
    assessment: partial
    support:
    - feature: glossary
      implementation:
        path: src/ubiq/discovery.py
        anchor: def init_assets(
      check:
        path: tests/test_discovery.py
        anchor: def test_init_keeps_unnamed_assets_as_proposals_in_discovery_json(
    - feature: glossary
      implementation:
        path: src/ubiq/discovery.py
        anchor: def init_assets(
      check:
        path: tests/test_discovery.py
        anchor: def test_init_preserves_existing_metadata_and_refuses_collisions(
    - feature: scope-review
      implementation:
        path: src/ubiq/candidates.py
        anchor: def find_candidates(
      check:
        path: tests/test_candidates.py
        anchor: def test_never_writes_files(
    gap: "Setup keeps an unnamed asset as a proposal in `.ubiq/discovery.json` instead of writing a record for it, refuses to overwrite existing metadata, and lists candidate terms without writing a file. A command that writes records shows its diff first (`--write` applies it). Nothing yet migrates existing records, so no test shows an uncertain classification or a schema proposal held for review before a migration changes a record."
    missing_checks: "A test that a schema proposal and its record migration wait for the user's review, and that a rejected proposal changes no existing record."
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
    - feature: typed-coverage
      implementation:
        path: src/ubiq/coverage.py
        anchor: def measure(
      check:
        path: tests/test_coverage.py
        anchor: def test_output_is_deterministic(
    - feature: typed-coverage
      implementation:
        path: src/ubiq/coverage.py
        anchor: def measure(
      check:
        path: tests/test_coverage.py
        anchor: def test_assessments_distinguish_invalid_data_from_absent_metadata(
    - feature: record-graphs
      implementation:
        path: src/ubiq/integrity.py
        anchor: def assess_integrity(
      check:
        path: tests/test_integrity.py
        anchor: def test_reference_to_wrong_kind_is_incompatible_not_unresolved(
    gap: "Records and their relationships are checked, and the coverage report gives a deterministic count with its denominator that keeps invalid data apart from absent metadata. Structural validation does not establish semantic completeness: no measure of completeness, evidence coverage, or semantic coverage exists, and no representative repository has its targets set."
    untestable: "The tests check that validation runs and repeats. Whether its measurements describe the quality of a domain model is a judgment."
  AC6:
    assessment: unassessed
    support: []
    gap: Criterion needs a recorded review against its acceptance text.
  AC7:
    assessment: partial
    support:
    - feature: typed-coverage
      implementation:
        path: src/ubiq/coverage.py
        anchor: def delta(
      check:
        path: tests/test_coverage.py
        anchor: def test_baseline_untracked_and_untyped_changes(
    - feature: typed-coverage
      implementation:
        path: src/ubiq/coverage.py
        anchor: def delta(
      check:
        path: tests/test_coverage.py
        anchor: def test_baseline_rename_is_neither_added_nor_removed(
    - feature: scope-review
      implementation:
        path: src/ubiq/candidates.py
        anchor: def find_candidates(
      check:
        path: tests/test_candidates.py
        anchor: def test_identifiers_in_two_docs_without_a_record(
    - feature: record-graphs
      implementation:
        path: src/ubiq/integrity.py
        anchor: def assess_integrity(
      check:
        path: tests/test_integrity.py
        anchor: def test_an_edit_inside_the_anchored_paragraph_is_drift_that_names_the_new_digest(
    gap: "Against a git baseline, typed coverage reports files that are new, untyped, renamed, or removed, candidate terms report names that no record defines, and a cited source whose paragraph changed is reported as drift. None of them changes a record. No check reports a new record type or a changed relationship between domains, and no test shows that a maintenance run leaves an existing classification as it was."
    missing_checks: "A test on a fixture repository that maintenance reports a new type and a changed domain relationship, and that an existing record keeps its type and domain."
  AC8:
    assessment: deferred
    support: []
    gap: "Deferred: no plan step builds the migration, so no test can show it. Setup writes no record and leaves source files as they were (`test_init_writes_no_asset_catalog_or_sidecars`), and a field-link or map edit carries back to frontmatter, but no command moves existing records to a new schema. To schedule it, add a plan step with a test on a fixture repository that a migration keeps each file's content, identity, aliases, and references and reports an unsupported case, and replace this gap."
  AC9:
    assessment: partial
    support:
    - feature: glossary
      implementation:
        path: src/ubiq/discovery.py
        anchor: def discover(
      check:
        path: tests/test_discovery.py
        anchor: def test_schema_proposals_follow_file_metadata_and_keep_mixed_formats_separate(
    - feature: glossary
      implementation:
        path: src/ubiq/discovery.py
        anchor: def discover(
      check:
        path: tests/test_discovery.py
        anchor: def test_discover_respects_config_ignore_and_does_not_invent_contexts(
    - feature: glossary
      implementation:
        path: src/ubiq/discovery.py
        anchor: def discover(
      check:
        path: tests/test_discovery.py
        anchor: def test_discover_groups_assets_and_distinguishes_context_evidence(
    gap: "Tests cover two contexts in one repository (`src/billing` and `src/ordering`), glossary records in Markdown, skills, and scripts with different schemas, files in more than one format, and a folder that gives no evidence of a context. They cover discovery only: no test covers a type shared by two domains, two different schemas for one type within a domain, or an ambiguous relationship between domains once schemas and records are proposed."
    missing_checks: "Tests on a fixture repository with a type shared by two domains, two schemas for one type within a domain, and evidence that supports two readings."
  AC10:
    assessment: deferred
    support: []
    gap: "Deferred: no plan step builds it. The schema change workflow describes staging, trying a candidate against affected records, and promotion, and the skills bundle it (`test_bundled_skills_include_schema_workflow`), but it is a procedure that an agent follows and no check tells a rejected, a staged, and a promoted change apart. To schedule it, add a plan step with a test of that distinction on a fixture repository, and replace this gap."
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
<summary>AC1 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC1 base=9d968fef5bd7 -->
```mermaid
flowchart TD
  accTitle: Does domain-schema-goal meet AC1, and what supports it?
  accDescr {
    AC1 is partial.
    Supported by glossary, which cites tests/test_discovery.py test_discover_groups_assets_and_distinguishes_context_evidence.
    Supported by glossary, which cites tests/test_discovery.py test_discover_respects_config_ignore_and_does_not_invent_contexts.
    Supported by glossary, which cites tests/test_discovery.py test_schema_proposals_follow_file_metadata_and_keep_mixed_formats_separate.
  }
  goal["domain-schema-goal"]
  criterion["AC1 (partial)"]
  feature_1["glossary"]
  check_1["tests/test_discovery.py#35;def test_discover_groups_assets_and_distinguishes_context_evidence("]
  check_2["tests/test_discovery.py#35;def test_discover_respects_config_ignore_and_does_not_invent_contexts("]
  check_3["tests/test_discovery.py#35;def test_schema_proposals_follow_file_metadata_and_keep_mixed_formats_separate("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  feature_1 -->|cites| check_3
  click feature_1 "../../src/ubiq/features/glossary.md"
  click check_1 "../../tests/test_discovery.py#L18"
  click check_2 "../../tests/test_discovery.py#L58"
  click check_3 "../../tests/test_discovery.py#L80"
```

**Open the records**

- [glossary](../../src/ubiq/features/glossary.md)
- [tests/test_discovery.py#def test_discover_groups_assets_and_distinguishes_context_evidence(](../../tests/test_discovery.py#L18)
- [tests/test_discovery.py#def test_discover_respects_config_ignore_and_does_not_invent_contexts(](../../tests/test_discovery.py#L58)
- [tests/test_discovery.py#def test_schema_proposals_follow_file_metadata_and_keep_mixed_formats_separate(](../../tests/test_discovery.py#L80)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC3 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC3 base=f2c0ca2d4ea5 -->
```mermaid
flowchart TD
  accTitle: Does domain-schema-goal meet AC3, and what supports it?
  accDescr {
    AC3 is partial.
    Supported by glossary, which cites tests/test_discovery.py test_init_keeps_unnamed_assets_as_proposals_in_discovery_json.
    Supported by glossary, which cites tests/test_discovery.py test_init_preserves_existing_metadata_and_refuses_collisions.
    Supported by scope-review, which cites tests/test_candidates.py test_never_writes_files.
  }
  goal["domain-schema-goal"]
  criterion["AC3 (partial)"]
  feature_1["glossary"]
  check_1["tests/test_discovery.py#35;def test_init_keeps_unnamed_assets_as_proposals_in_discovery_json("]
  check_2["tests/test_discovery.py#35;def test_init_preserves_existing_metadata_and_refuses_collisions("]
  feature_2["scope-review"]
  check_3["tests/test_candidates.py#35;def test_never_writes_files("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_3
  click feature_1 "../../src/ubiq/features/glossary.md"
  click check_1 "../../tests/test_discovery.py#L273"
  click check_2 "../../tests/test_discovery.py#L50"
  click feature_2 "../../src/ubiq/features/scope-review.md"
  click check_3 "../../tests/test_candidates.py#L49"
```

**Open the records**

- [glossary](../../src/ubiq/features/glossary.md)
- [tests/test_discovery.py#def test_init_keeps_unnamed_assets_as_proposals_in_discovery_json(](../../tests/test_discovery.py#L273)
- [tests/test_discovery.py#def test_init_preserves_existing_metadata_and_refuses_collisions(](../../tests/test_discovery.py#L50)
- [scope-review](../../src/ubiq/features/scope-review.md)
- [tests/test_candidates.py#def test_never_writes_files(](../../tests/test_candidates.py#L49)
<!-- /ubiq:map -->

</details>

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

<!-- ubiq:map preset=criterion-evidence key=AC5 base=118fae6295bb -->
```mermaid
flowchart TD
  accTitle: Does domain-schema-goal meet AC5, and what supports it?
  accDescr {
    AC5 is partial.
    Supported by record-graphs, which cites tests/test_integrity.py test_graph_rejects_invalid_constraints.
    Supported by typed-coverage, which cites tests/test_coverage.py test_output_is_deterministic.
    Supported by typed-coverage, which cites tests/test_coverage.py test_assessments_distinguish_invalid_data_from_absent_metadata.
    Supported by record-graphs, which cites tests/test_integrity.py test_reference_to_wrong_kind_is_incompatible_not_unresolved.
  }
  goal["domain-schema-goal"]
  criterion["AC5 (partial)"]
  feature_1["record-graphs"]
  check_1["tests/test_integrity.py#35;def test_graph_rejects_invalid_constraints("]
  feature_2["typed-coverage"]
  check_2["tests/test_coverage.py#35;def test_output_is_deterministic("]
  check_3["tests/test_coverage.py#35;def test_assessments_distinguish_invalid_data_from_absent_metadata("]
  check_4["tests/test_integrity.py#35;def test_reference_to_wrong_kind_is_incompatible_not_unresolved("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_2
  feature_2 -->|cites| check_3
  feature_1 -->|cites| check_4
  click feature_1 "../../src/ubiq/features/record-graphs.md"
  click check_1 "../../tests/test_integrity.py#L38"
  click feature_2 "../../src/ubiq/features/typed-coverage.md"
  click check_2 "../../tests/test_coverage.py#L182"
  click check_3 "../../tests/test_coverage.py#L203"
  click check_4 "../../tests/test_integrity.py#L117"
```

**Open the records**

- [record-graphs](../../src/ubiq/features/record-graphs.md)
- [tests/test_integrity.py#def test_graph_rejects_invalid_constraints(](../../tests/test_integrity.py#L38)
- [typed-coverage](../../src/ubiq/features/typed-coverage.md)
- [tests/test_coverage.py#def test_output_is_deterministic(](../../tests/test_coverage.py#L182)
- [tests/test_coverage.py#def test_assessments_distinguish_invalid_data_from_absent_metadata(](../../tests/test_coverage.py#L203)
- [tests/test_integrity.py#def test_reference_to_wrong_kind_is_incompatible_not_unresolved(](../../tests/test_integrity.py#L117)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC7 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC7 base=0386fa986d30 -->
```mermaid
flowchart TD
  accTitle: Does domain-schema-goal meet AC7, and what supports it?
  accDescr {
    AC7 is partial.
    Supported by typed-coverage, which cites tests/test_coverage.py test_baseline_untracked_and_untyped_changes.
    Supported by typed-coverage, which cites tests/test_coverage.py test_baseline_rename_is_neither_added_nor_removed.
    Supported by scope-review, which cites tests/test_candidates.py test_identifiers_in_two_docs_without_a_record.
    Supported by record-graphs, which cites tests/test_integrity.py test_an_edit_inside_the_anchored_paragraph_is_drift_that_names_the_new_digest.
  }
  goal["domain-schema-goal"]
  criterion["AC7 (partial)"]
  feature_1["typed-coverage"]
  check_1["tests/test_coverage.py#35;def test_baseline_untracked_and_untyped_changes("]
  check_2["tests/test_coverage.py#35;def test_baseline_rename_is_neither_added_nor_removed("]
  feature_2["scope-review"]
  check_3["tests/test_candidates.py#35;def test_identifiers_in_two_docs_without_a_record("]
  feature_3["record-graphs"]
  check_4["tests/test_integrity.py#35;def test_an_edit_inside_the_anchored_paragraph_is_drift_that_names_the_new_digest("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_3
  criterion -->|supported by| feature_3
  feature_3 -->|cites| check_4
  click feature_1 "../../src/ubiq/features/typed-coverage.md"
  click check_1 "../../tests/test_coverage.py#L317"
  click check_2 "../../tests/test_coverage.py#L276"
  click feature_2 "../../src/ubiq/features/scope-review.md"
  click check_3 "../../tests/test_candidates.py#L19"
  click feature_3 "../../src/ubiq/features/record-graphs.md"
  click check_4 "../../tests/test_integrity.py#L243"
```

**Open the records**

- [typed-coverage](../../src/ubiq/features/typed-coverage.md)
- [tests/test_coverage.py#def test_baseline_untracked_and_untyped_changes(](../../tests/test_coverage.py#L317)
- [tests/test_coverage.py#def test_baseline_rename_is_neither_added_nor_removed(](../../tests/test_coverage.py#L276)
- [scope-review](../../src/ubiq/features/scope-review.md)
- [tests/test_candidates.py#def test_identifiers_in_two_docs_without_a_record(](../../tests/test_candidates.py#L19)
- [record-graphs](../../src/ubiq/features/record-graphs.md)
- [tests/test_integrity.py#def test_an_edit_inside_the_anchored_paragraph_is_drift_that_names_the_new_digest(](../../tests/test_integrity.py#L243)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC9 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC9 base=fa5adaee7b0d -->
```mermaid
flowchart TD
  accTitle: Does domain-schema-goal meet AC9, and what supports it?
  accDescr {
    AC9 is partial.
    Supported by glossary, which cites tests/test_discovery.py test_schema_proposals_follow_file_metadata_and_keep_mixed_formats_separate.
    Supported by glossary, which cites tests/test_discovery.py test_discover_respects_config_ignore_and_does_not_invent_contexts.
    Supported by glossary, which cites tests/test_discovery.py test_discover_groups_assets_and_distinguishes_context_evidence.
  }
  goal["domain-schema-goal"]
  criterion["AC9 (partial)"]
  feature_1["glossary"]
  check_1["tests/test_discovery.py#35;def test_schema_proposals_follow_file_metadata_and_keep_mixed_formats_separate("]
  check_2["tests/test_discovery.py#35;def test_discover_respects_config_ignore_and_does_not_invent_contexts("]
  check_3["tests/test_discovery.py#35;def test_discover_groups_assets_and_distinguishes_context_evidence("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  feature_1 -->|cites| check_3
  click feature_1 "../../src/ubiq/features/glossary.md"
  click check_1 "../../tests/test_discovery.py#L80"
  click check_2 "../../tests/test_discovery.py#L58"
  click check_3 "../../tests/test_discovery.py#L18"
```

**Open the records**

- [glossary](../../src/ubiq/features/glossary.md)
- [tests/test_discovery.py#def test_schema_proposals_follow_file_metadata_and_keep_mixed_formats_separate(](../../tests/test_discovery.py#L80)
- [tests/test_discovery.py#def test_discover_respects_config_ignore_and_does_not_invent_contexts(](../../tests/test_discovery.py#L58)
- [tests/test_discovery.py#def test_discover_groups_assets_and_distinguishes_context_evidence(](../../tests/test_discovery.py#L18)
<!-- /ubiq:map -->

</details>
