---
name: safe-adoption-evolution-goal
status: active
summary: Setup, migration, maintenance, and recovery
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
          anchor: def test_schema_proposals_follow_file_metadata_and_keep_mixed_formats_separate(
      - feature: glossary
        implementation:
          path: src/ubiq/discovery.py
          anchor: def init_assets(
        check:
          path: tests/test_discovery.py
          anchor: def test_init_keeps_unnamed_assets_as_proposals_in_discovery_json(
    gap: "Candidate evidence: a private agent-configuration repository adopted Ubiq incrementally through v0.16.1, with a CI gate, 25 glossary records, and 72 overlays. On a fixture, discovery records the evidence behind each namespace (`frontmatter` or `directory-candidate`) and keeps an unnamed asset as a proposal in `.ubiq/discovery.json` instead of a record. No review records whether the real repository's observed facts stay separate from its uncertain classifications, and no test shows an unreviewed classification kept out of the checked records until the owner promotes it."
    missing_checks: "A test on an adopting fixture that an uncertain classification stays a proposal, outside the checked records, until the owner promotes it, and the owner's review of the real repository."
  AC2:
    assessment: unassessed
    support: []
    gap: Assessed with domain-schema-goal AC8, which states the same obligation.
    assessed_in:
      goal: domain-schema-goal
      criterion: AC8
  AC3:
    assessment: deferred
    support: []
    gap: "Deferred: no plan step schedules it, and plan restate-and-split routes only AC1 and AC6 of this goal. Issue #107 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence."
    issues: [107]
  AC4:
    assessment: unassessed
    support: []
    gap: Assessed with domain-schema-goal AC7, which states the same obligation.
    assessed_in:
      goal: domain-schema-goal
      criterion: AC7
  AC5:
    assessment: unassessed
    support: []
    gap: Assessed with domain-schema-goal AC10, which states the same obligation.
    assessed_in:
      goal: domain-schema-goal
      criterion: AC10
  AC6:
    assessment: partial
    support:
      - feature: glossary
        implementation:
          path: src/ubiq/discovery.py
          anchor: def starter_sources(
        check:
          path: tests/test_trial_layouts.py
          anchor: def test_first_init_and_check_scan_every_skill_and_command(
      - feature: glossary
        implementation:
          path: src/ubiq/discovery.py
          anchor: def discover(
        check:
          path: tests/test_discovery.py
          anchor: def test_discover_respects_config_ignore_and_does_not_invent_contexts(
    gap: "One method, `ubiq init` and `ubiq check`, adopts five repositories with different layouts (flat skills, skills under plugins, one skill with references, commands beside skills) with no error, and it invents no context from a generic folder name. All five hold skills, so none shows two domains. No test shows that the configuration for one repository carries no term or layout of another."
    missing_checks: "A test on two fixture repositories with different domains, such as a skills repository and a billing and ordering repository, that the same init gives each its own records and that neither configuration names a term or path of the other."
---

# Goal: safe adoption and evolution

Existing related evidence does not establish completion of this goal.

## Objective

Let existing repositories adopt and revise explicit domain models without losing
content, identities, aliases, or references. Keep uncertain classifications visible
and make migrations reviewable and recoverable.

The [domain model goal](domain-schema-goal.md) owns the model and supported formats.
This goal owns the process for introducing and changing that model. The
[contracts and evidence goal](checkable-contracts-evidence-goal.md) owns validation claims.

## Setup and maintenance

Inspect representative files and exceptions before proposing types or boundaries.
Use existing vocabulary, ownership, and interfaces as evidence. Keep inferred
classifications separate from observed facts. Let maintainers review uncertain proposals.

Adopt only the structure the repository needs. A folder can group related files,
but it does not define a domain by itself. Extract a shared part when it has a
coherent responsibility or useful reuse. Account for navigation and maintenance costs.

Use the [schema change workflow](../schema-workflow.md)
for [schema-staging](../../glossary/schema-staging.md) and [schema-promotion](../../glossary/schema-promotion.md). Preserve prior versions for recovery.
Detect new record types, missing records, and drift without silently reclassifying files.
Report unsupported formats and migrations before changing affected records.

Ubiq's own goals provide an adoption example. Other repositories choose their own
domains, record types, and layouts. Setup should reuse the method without requiring
them to copy this repository's taxonomy.

## Existing obligations and evidence

[Domain model AC3 and AC7–AC10](domain-schema-goal.md#acceptance-evidence) retain the
requirements for review, drift detection, preservation, mixed cases, and staged changes.
Their current assessments remain authoritative there. This goal adds end-to-end
adoption and recovery evidence without duplicating those assessments. AC2, AC4,
and AC5 below restate domain model AC8, AC7, and AC10, so their frontmatter sets
`assessed_in` to those criteria: they keep their labels, carry no evidence of their
own, and get no tracking issue.

## Acceptance evidence

The goal is achieved when:

1. AC1: A representative existing repository adopts a reviewed model incrementally, with observed facts separated from uncertain classifications.
2. AC2: A migration preserves content, identities, aliases, and references, and reports unsupported cases before modifying affected records.
3. AC3: A failed migration can restore the prior model and records through a demonstrated recovery procedure.
4. AC4: Maintenance detects new types, missing records, and schema or relationship drift without silently reclassifying existing records.
5. AC5: Staged changes include migrations and adverse checks, and reports distinguish rejected, staged, and successfully promoted candidates.
6. AC6: Two repositories with different domains and layouts adopt the same method without copying each other's taxonomy.

Each evidence diagram shows what a criterion tracks and what evidence its
record cites. Refresh these views with `ubiq maps --write`.

<details>
<summary>AC1 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC1 base=74769fa61c31 -->
```mermaid
flowchart TD
  accTitle: Does safe-adoption-evolution-goal meet AC1, and what supports it?
  accDescr {
    AC1 is partial.
    Supported by glossary, which cites tests/test_discovery.py test_schema_proposals_follow_file_metadata_and_keep_mixed_formats_separate.
    Supported by glossary, which cites tests/test_discovery.py test_init_keeps_unnamed_assets_as_proposals_in_discovery_json.
  }
  goal["safe-adoption-evolution-goal"]
  criterion["AC1 (partial)"]
  feature_1["glossary"]
  check_1["tests/test_discovery.py#35;def test_schema_proposals_follow_file_metadata_and_keep_mixed_formats_separate("]
  check_2["tests/test_discovery.py#35;def test_init_keeps_unnamed_assets_as_proposals_in_discovery_json("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click feature_1 "../../src/ubiq/features/glossary.md"
  click check_1 "../../tests/test_discovery.py#L80"
  click check_2 "../../tests/test_discovery.py#L273"
```

**Open the records**

- [glossary](../../src/ubiq/features/glossary.md)
- [tests/test_discovery.py#def test_schema_proposals_follow_file_metadata_and_keep_mixed_formats_separate(](../../tests/test_discovery.py#L80)
- [tests/test_discovery.py#def test_init_keeps_unnamed_assets_as_proposals_in_discovery_json(](../../tests/test_discovery.py#L273)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC6 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC6 base=7d8b0443b450 -->
```mermaid
flowchart TD
  accTitle: Does safe-adoption-evolution-goal meet AC6, and what supports it?
  accDescr {
    AC6 is partial.
    Supported by glossary, which cites tests/test_trial_layouts.py test_first_init_and_check_scan_every_skill_and_command.
    Supported by glossary, which cites tests/test_discovery.py test_discover_respects_config_ignore_and_does_not_invent_contexts.
  }
  goal["safe-adoption-evolution-goal"]
  criterion["AC6 (partial)"]
  feature_1["glossary"]
  check_1["tests/test_trial_layouts.py#35;def test_first_init_and_check_scan_every_skill_and_command("]
  check_2["tests/test_discovery.py#35;def test_discover_respects_config_ignore_and_does_not_invent_contexts("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click feature_1 "../../src/ubiq/features/glossary.md"
  click check_1 "../../tests/test_trial_layouts.py#L107"
  click check_2 "../../tests/test_discovery.py#L58"
```

**Open the records**

- [glossary](../../src/ubiq/features/glossary.md)
- [tests/test_trial_layouts.py#def test_first_init_and_check_scan_every_skill_and_command(](../../tests/test_trial_layouts.py#L107)
- [tests/test_discovery.py#def test_discover_respects_config_ignore_and_does_not_invent_contexts(](../../tests/test_discovery.py#L58)
<!-- /ubiq:map -->

</details>
