---
name: code-records-goal
status: active
summary: One rule defined as data (AC4) and change impact derived from records (AC9)
priority: P3
criteria:
  AC4:
    assessment: deferred
    support: []
    gap: Every diagnostic is implemented in Python. Decision 0001 chose the rule language (JSON Schema plus selectors over a facts document, with W003 or E006 as the first rule), but no plan step builds the engine that runs it, so no test can show a record edit changing `ubiq check` yet.
  AC9:
    assessment: partial
    support:
      - feature: change-review
        implementation:
          path: src/ubiq/interactions.py
          anchor: 'def derive('
        check:
          path: tests/test_interactions.py
          anchor: 'def test_interaction_edges_are_derived_and_name_what_is_shared('
      - feature: change-review
        implementation:
          path: src/ubiq/feature_impact.py
          anchor: 'def involved('
        check:
          path: tests/test_feature_impact.py
          anchor: 'def test_ci_shows_the_feature_report_on_pull_requests_without_failing_the_job('
      - feature: change-review
        implementation:
          path: src/ubiq/breakage.py
          anchor: 'def breaking('
        check:
          path: tests/test_breaking_changes.py
          anchor: 'def test_a_removed_required_parameter_is_breaking_under_its_feature_and_its_dependents('
      - feature: change-review
        implementation:
          path: src/ubiq/collisions.py
          anchor: 'def collide('
        check:
          path: tests/test_collisions.py
          anchor: 'def test_two_pull_requests_adding_the_same_code_are_reported_with_both_numbers('
      - feature: change-review
        implementation:
          path: src/ubiq/feature_impact.py
          anchor: 'def conflicts('
        check:
          path: tests/test_feature_conflicts.py
          anchor: 'def test_a_one_sided_conflicts_with_fails_check('
    gap: Interactions are derived from shared symbols, configuration keys, and diagnostic codes, never declared; CI reports the features each pull request involves and breaks, and collisions between open pull requests; only `conflicts_with` is declared. A shared record kind does not make two features interact (`interactions.py` derives from three sources, decision 0004 names four). No review has judged the whole criterion.
    missing_checks: A test that two feature records sharing a record kind are reported as interacting, once interactions derive from record kinds.
    issues: [156]
---

# Goal: code as records

This goal defines outcomes and acceptance evidence. It does not claim that Ubiq
supports these outcomes today. It extends the [no-code specs goal](no-code-spec-goal.md)
from specs and tests to the code itself.

The [code-records-decisions](../plans/done/code-records-decisions.md) plan records the answers to its design questions.
The [feature-interactions](../plans/done/feature-interactions.md) plan built AC9 except interactions derived from record kinds.

## Objective

Everything in Ubiq's modeled domain can be described as a type or a typed
value. The distinction between a schema and data is relative to the level
of description, not a partition of artifacts into disjoint categories.

A contract describes a callable unit; the function, command, or script that
implements it is a typed value, not the schema itself. A function body is an
implementation of its contract. It can also be represented as data, such as
an abstract syntax tree, but need not be moved into a record. Records and
rules remain data checked by schemas; relationships have declared types and
semantics.

The [type and value model](domain-schema-goal.md#types-values-and-schemas)
defines how schemas themselves fit this account. The implementation contract
remains the canonical description of the callable seam, not a claim that
the body is correct by construction.

Every unit of code is defined by a record. Frontmatter holds what a unit is:
its name, signature, vocabulary term, rules, and the scenarios that test it.
A small, generic engine holds how it runs. One controlled vocabulary names the
records, the prose, the Gherkin steps, and the code symbols, one to one.

A record defines its code in one of three forms:

| Form | The record holds | The code |
| --- | --- | --- |
| Interpreted | The whole behavior as data or a procedure, such as a check's pattern, scope, code, severity, and message | None per unit when the engine's run ships. When code is generated, the run is the model that code must match. |
| Generated | A contract, such as a schema or a command's arguments and exit codes | Generated from the record and kept current by `ubiq check` |
| Bound | The name, signature, term, and scenarios | A small hand-written function, checked against the record |

A symbol record declares its contract in frontmatter as JSON Schema, in an
OpenRPC-style shape: `params`, `result`, and `errors`, plus its `term`, `form`,
and `scenarios`. The Python signature is a generated or checked view of that
contract. The same shape covers CLI commands (options as params, exit codes as
errors) and skill scripts.

Records belong to registries, one per namespace. A record in a registry with an
ID is public and exported; anything else is private. `ubiq export schema`
writes a registry as one versioned JSON Schema bundle, and another repository
imports it by `$ref` to its IDs. Registries in other tools, such as Zod 4's
`z.registry()` and `z.toJSONSchema`, exchange through the same JSON Schema.

GitHub issues and comments are views too. An issue's body and its bot-written
comments (resolutions, decisions, closing notes) are generated from records;
discussion written by people stays on GitHub.

Work moves up the table over time. A behavior change should need only a record
edit wherever the engine supports it. The [Markdown authoring criterion](no-code-spec-goal.md#editing-software-through-markdown)
applies these forms to business logic. Local rules and generators carry supported
changes into the application. A bound function can expose new behavior once
its implementation and executable contract are available.

## Scope

In scope: Ubiq's own Python source, diagnostics, CLI commands, and tests, then
the pattern as something other repositories can adopt. Other languages, starting
with the shell scripts in skills, follow once the Python form is proven.

Out of scope: algorithm bodies written in frontmatter. A record names and
constrains a bound function; it does not contain a programming language.
Which form each function takes is proposed in
[decision 0009](../decisions/0009-function-forms.md).

Open decisions are tracked on the wayfinder map for this goal (#137). Accepted
decisions are records in [docs/decisions](../decisions/README.md).

## Acceptance evidence

The goal is achieved when:

1. AC4: At least one diagnostic's rule is defined entirely as record data, and a change to that record changes `ubiq check` behavior with no code edit, shown by a failing and then passing CI run.
2. AC9: Feature interactions are derived from shared symbols, configuration keys, diagnostic codes, and record kinds; every pull request reports the features it involves and breaks; and collisions between open pull requests are reported. Only semantic conflicts are declared.

Each evidence diagram shows what a criterion tracks and what evidence its
record cites. The issue links track the work. Refresh these views with
`ubiq maps --write`.

<details>
<summary>AC9 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC9 base=eca861e5d757 -->
```mermaid
flowchart TD
  accTitle: Does code-records-goal meet AC9, and what supports it?
  accDescr {
    AC9 is partial.
    Tracked by issue #156.
    Supported by change-review, which cites tests/test_interactions.py test_interaction_edges_are_derived_and_name_what_is_shared.
    Supported by change-review, which cites tests/test_feature_impact.py test_ci_shows_the_feature_report_on_pull_requests_without_failing_the_job.
    Supported by change-review, which cites tests/test_breaking_changes.py test_a_removed_required_parameter_is_breaking_under_its_feature_and_its_dependents.
    Supported by change-review, which cites tests/test_collisions.py test_two_pull_requests_adding_the_same_code_are_reported_with_both_numbers.
    Supported by change-review, which cites tests/test_feature_conflicts.py test_a_one_sided_conflicts_with_fails_check.
  }
  goal["code-records-goal"]
  criterion["AC9 (partial)"]
  issue_156["Tracking issue #35;156"]
  feature_1["change-review"]
  check_1["tests/test_interactions.py#35;def test_interaction_edges_are_derived_and_name_what_is_shared("]
  check_2["tests/test_feature_impact.py#35;def test_ci_shows_the_feature_report_on_pull_requests_without_failing_the_job("]
  check_3["tests/test_breaking_changes.py#35;def test_a_removed_required_parameter_is_breaking_under_its_feature_and_its_dependents("]
  check_4["tests/test_collisions.py#35;def test_two_pull_requests_adding_the_same_code_are_reported_with_both_numbers("]
  check_5["tests/test_feature_conflicts.py#35;def test_a_one_sided_conflicts_with_fails_check("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_156
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  feature_1 -->|cites| check_3
  feature_1 -->|cites| check_4
  feature_1 -->|cites| check_5
  click issue_156 "https://github.com/Ltilak13/ubiq/issues/156"
  click feature_1 "../../src/ubiq/features/change-review.md"
  click check_1 "../../tests/test_interactions.py#L66"
  click check_2 "../../tests/test_feature_impact.py#L130"
  click check_3 "../../tests/test_breaking_changes.py#L47"
  click check_4 "../../tests/test_collisions.py#L47"
  click check_5 "../../tests/test_feature_conflicts.py#L40"
```

**Open the records**

- [Tracking issue #156](https://github.com/Ltilak13/ubiq/issues/156)
- [change-review](../../src/ubiq/features/change-review.md)
- [tests/test_interactions.py#def test_interaction_edges_are_derived_and_name_what_is_shared(](../../tests/test_interactions.py#L66)
- [tests/test_feature_impact.py#def test_ci_shows_the_feature_report_on_pull_requests_without_failing_the_job(](../../tests/test_feature_impact.py#L130)
- [tests/test_breaking_changes.py#def test_a_removed_required_parameter_is_breaking_under_its_feature_and_its_dependents(](../../tests/test_breaking_changes.py#L47)
- [tests/test_collisions.py#def test_two_pull_requests_adding_the_same_code_are_reported_with_both_numbers(](../../tests/test_collisions.py#L47)
- [tests/test_feature_conflicts.py#def test_a_one_sided_conflicts_with_fails_check(](../../tests/test_feature_conflicts.py#L40)
<!-- /ubiq:map -->

</details>

## Exploration

### Type-theoretic architecture

Use the type and value model to guide future designs before adding new record
kinds, checks, or engines. A function of type A to B is a value of that type;
applying it to an admissible A produces a B in the pure, total case. Contracts
for real programs also describe failure, effects, and any required state.
A signature alone does not establish the implementation's behavior.

[Lean's type system](https://lean-lang.org/doc/reference/latest/The-Type-System/)
shows how dependent types and proofs can share a formal foundation. Its scope
is much stronger than Ubiq's current structural checks. Ubiq need not become
a programming language or theorem prover. Its distinctive responsibility is
to resolve identities, connect contracts to artifacts across tools and
formats, and retain the provenance and limits of each check.

Consider the compiler analogy as a sequence of independently useful stages:
parse records, link identities, check types and relationships, check declared
constraints, and connect claims to verification results. The original linker
remains useful without the later stages. Prefer an existing checker for each
stage when it can express the contract and return reproducible results.

Keep these questions open on the existing wayfinder map before expanding
implementation scope:

- Which parts of the existing JSON Schema symbol contract can model typed
  values and transformations without a new contract language?
- Which constraints can already be expressed in JSON Schema or CUE, and which
  require graph inference or a language-specific checker?
- Can a typed workflow reject incompatible composition without running agents?
- What would a minimal external proof or verification adapter need to record?
- Where would a more expressive type system impose costs without useful checks?

Use a small existing diagnostic and a small skill composition as candidate
experiments. Compare expressive power, failure reporting, compatibility,
maintenance cost, and the strength of guarantees before choosing an engine.
The [composition goal](composable-knowledge-goal.md#typed-transformations)
and [evidence goal](checkable-contracts-evidence-goal.md#strength-of-guarantees)
own the corresponding semantics and verification boundary.

These are architectural exploration questions, not additional acceptance
criteria, scheduled work, or a commitment to adopt Lean or any new language.

On 2026-11-28 the goal was narrowed to AC4 and AC9. These two prove the pattern
on one rule and on change impact, which other repositories can use without
adopting the rest. The outcomes below are not acceptance criteria. They wait
on AC4: none of them becomes a criterion until AC4 is `met` and a decision
record promotes it. The [code-records-decisions](../plans/done/code-records-decisions.md) plan answered the design
questions behind them, so the [wayfinder map](https://github.com/Ltilak13/ubiq/issues/137)
no longer tracks them. Their old labels (AC1–AC3 and AC5–AC8) are retired, not reused.

- Symbol records (#155): Every public symbol in Ubiq's source has a record that declares its contract as JSON Schema and names its form (interpreted, generated, or bound), and `ubiq check` reports a public symbol with no record, a record with no symbol, and a signature that differs from its contract.
- Code vocabulary (#68, #141): A controlled vocabulary maps one to one onto code symbols and Gherkin step phrases. Each code term names exactly one symbol, each public symbol name uses approved terms, and each step definition matches one step phrase. The [ubiquitous meaning goal](ubiquitous-meaning-goal.md) narrows the first step to links found through a symbol index, with code left in its source files.
- Gherkin behavior tests (#66, #67, #143): All behavior tests at public seams are Gherkin scenarios bound to records and run in CI with no agent.
- Generated code (#142): Generated code (types from schemas, CLI parsers from command records) is kept current by `ubiq check`, and a stale generated file is reported with its location.
- Record-owned step phrases: Each function's record declares its step phrase as the function's notation, and `ubiq check` matches each feature step to exactly one declared phrase. [Decision 0002](../decisions/0002-gherkin-binding.md) deferred this. The [Markdown compiler design](../research/markdown-compiler.md) proposes it.
- Markdown modules: A module record's English is its source. Ubiq checks it with no model, writes its frontmatter, and compiles its procedures, rules, and scenarios to tests, a reference model, generated code, and optional proofs. The [direction](../research/markdown-compiler.md#direction) lists the decisions it needs, which are steps of the wayfinder map.
- Rename sync (#134): Renaming a term in its record carries the rename to prose, step phrases, and code symbols through `ubiq sync`, and a dry run shows every edit first.
- Registries and schema export: Each namespace is a registry. Public records are exactly the registered ones, a link from outside a module to a private symbol fails `ubiq check`, and `ubiq export schema` writes a versioned JSON Schema bundle that another repository can import by `$ref`.
- Decision records (#152): Decisions, including wayfinder resolutions, are records, and the GitHub comments that announce them are generated from those records.
