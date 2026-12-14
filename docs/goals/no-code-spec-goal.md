---
name: no-code-spec-goal
status: proposed
criteria:
  AC1:
    assessment: partial
    support:
    - feature: graph-blocks
      implementation:
        path: src/ubiq/mermaid.py
        anchor: def check(
      check:
        path: tests/test_mermaid.py
        anchor: def test_matching_block_is_clean_and_stale_block_warns_with_line(
    gap: Diagrams (#59), values and contracts (schema bindings), and relationships have a home and a named check. Behavior has no `.feature.md` home inside a record yet (goal scenarios sit in a `<goal>.feature` file beside the goal), and the rationale check (Vale) runs only on the sample repository, not on Ubiq's own prose. No review has judged the whole criterion.
    issues: [59]
  AC2:
    support:
    - feature: no-code-checks
      implementation:
        path: docs/no-code-checks.md
        anchor: '## Pre-commit'
      check:
        path: tests/test_no_code_checks.py
        anchor: def test_sample_passes_ubiq_check(
    - feature: no-code-checks
      implementation:
        path: examples/no-code-checks/.pre-commit-config.yaml
        anchor: 'id: cue-vet'
      check:
        path: scripts/check_no_code_recipe.sh
        anchor: npm run cucumber
    issues: [72]
    checks:
      - tests/test_no_code_checks.py::test_the_no_code_recipe_passes_with_no_agent
      - tests/test_no_code_checks.py::test_the_sample_runs_every_check_in_pre_commit
      - tests/test_no_code_checks.py::test_ci_runs_the_recipe_on_every_push_and_pull_request
      - tests/test_no_code_checks.py::test_sample_passes_ubiq_check
  AC3:
    assessment: partial
    support:
    - feature: restated-values
      implementation:
        path: src/ubiq/overlap.py
        anchor: def find_overlap(
      check:
        path: tests/test_restated.py
        anchor: def test_reports_each_restated_field_once_outside_code_and_links(
    - feature: field-links
      implementation:
        path: src/ubiq/kinds.py
        anchor: 'Policy("value", "value", by_file, "E013", Context.COMMENT)'
      check:
        path: tests/test_field_values.py
        anchor: def test_stale_null_and_non_text_fields_fail(
    gap: "Restated-value warnings (PR #60) and checked field links that fail when stale (PR #61) are merged. A field link cannot yet declare its own field (#63 is open), which the criterion requires."
    issues: [63, 65]
  AC4:
    support:
    - feature: criterion-scenarios
      implementation:
        path: src/ubiq/scenarios.py
        anchor: def load_results(
      check:
        path: tests/test_criterion_scenarios.py
        anchor: def test_a_passing_scenario_closes_the_criterion_issue(
    - feature: field-links
      implementation:
        path: src/ubiq/markdown.py
        anchor: def _blank_fences(
      check:
        path: tests/test_fences.py
        anchor: def test_configured_fences_check_field_names_and_count_term_uses(
    issues: [66, 67]
    checks:
      - tests/test_criterion_scenarios.py::test_a_bound_criterion_without_a_scenario_is_e016
      - tests/test_criterion_scenarios.py::test_results_must_cover_all_declared_cases
      - tests/test_criterion_scenarios.py::test_a_passing_scenario_closes_the_criterion_issue
      - tests/test_criterion_scenarios.py::test_without_a_passing_result_the_criterion_stays_open
      - tests/test_fences.py::test_configured_fences_check_field_names_and_count_term_uses
      - tests/test_fences.py::test_commented_fences_do_not_report_fields_or_count_terms
  AC5:
    assessment: unassessed
    support: []
    gap: No controlled vocabulary record type or Vale rule export exists (#68).
    issues: [68]
  AC6:
    support:
    - feature: feature-planning
      implementation:
        path: src/ubiq/plan.py
        anchor: def order(
      check:
        path: tests/test_plan.py
        anchor: def test_shipped_features_form_a_valid_order(
    - feature: feature-planning
      implementation:
        path: src/ubiq/plan.py
        anchor: def next_steps(
      check:
        path: tests/test_plan.py
        anchor: def test_plan_next_for_a_repo_using_some_features(
    issues: [70]
    checks:
      - tests/test_plan.py::test_shipped_features_form_a_valid_order
      - tests/test_plan.py::test_plan_next_for_a_repo_using_some_features
      - tests/test_plan.py::test_shipped_feature_codes_match_the_spec
  AC7:
    assessment: unassessed
    support: []
    gap: "The checks sample and inventory application run scenarios from separate .feature files. The worked example in #69 still needs to execute a scenario from its Markdown record in CI."
    issues: [69]
  AC8:
    assessment: unassessed
    support: []
    gap: No check compares a generated file or section with the output of the command that writes it.
  AC9:
    assessment: unassessed
    support: []
    gap: No check reports a section that should be its own record file.
  AC10:
    assessment: unassessed
    support: []
    gap: The inventory example has separate Markdown requirements and executable scenarios. A repeatable agentless change from an approved record through generation and behavioral verification is still needed.
    issues: [213]
  AC11:
    assessment: unassessed
    support: []
    gap: No check reads what uses a schema field. The constant-field warning and declared field readers are steps in the no-code dogfood plan.
---

# Goal: no-code specs

This goal defines outcomes and acceptance evidence. It replaces the tracking
issue #64. It does not claim that Ubiq supports these outcomes today.
The sequence of work that proves the outcomes, with each step's issue and
blockers, is in [no-code-dogfood](../plans/no-code-dogfood.md) (issue #113).

The [no-code-spec-views](../plans/no-code-spec-views.md) plan tracks checked diagrams and tables.

## Objective

Let a repository use each Markdown record as its spec, its docs, and its tests
at once. Every check runs in CI with no agent. The rule underneath: each fact has
one home.

| Fact | Home | Checked by |
| --- | --- | --- |
| Values and contracts | Frontmatter | `ubiq check` (JSON Schema bindings), CUE for cross-field rules |
| Behavior | Gherkin scenarios in the record (`.feature.md`) | Cucumber, with generic steps |
| Rationale | Prose | Vale for writing rules, plus Ubiq's own checks |
| Diagrams | Generated from records, or checked against them | Ubiq (#59) |

The [fact homes policy](../policies/fact-homes.md) states where each fact
lives, when it gets its own file, and how derived files and diagrams stay current.

### Editing software through Markdown

The intended authoring interface for a bug fix, policy change, or new feature is
a Markdown record. A maintainer describes the behavior using the project's
vocabulary and executable examples. The record owns the expected outcomes.
Typed dependencies in frontmatter connect a feature to the contracts and
behaviors it uses. A tool can propose those links and derive the affected
checks from the accepted relationships.

For supported changes, local tools interpret the rule or regenerate the affected
code, tests, and documentation. The author can inspect the diff and run the same
commands as CI. Both regeneration and verification must work with no agent,
model service, or model credentials. An agent can help draft the Markdown.
When a phrase needs a new binding or two expectations conflict, the command
identifies the declaration that needs attention before writing derived files.

A behavioral check takes its expected outcome from the approved record and
observes the actual application. Existing promises still apply unless the
author changes them. The [inventory demonstration](../plans/no-code-dogfood.md#inventory-change-from-markdown)
defines how to exercise this workflow.

## Scope

Pre-commit hooks, CI, Vale, CUE, and Cucumber stay outside Ubiq. Ubiq documents
how to combine them as a recipe.

Out of scope: proving that prose is true. Ubiq makes risky sentences visible
(restated values, and claim-word rules in Vale) and moves facts into frontmatter
or scenarios. What remains is for review.

Tabled: a renderer for field references (PR #62). Checked links read well in
GitHub previews, so it is not needed now.

## Acceptance evidence

The goal is achieved when:

1. AC1: Each fact kind (values and contracts, behavior, rationale, and diagrams) has one home in a record, and a named check reads it there.
2. AC2: All checks (`ubiq check`, `cue vet`, `vale`, and `cucumber`) run in pre-commit and CI with no agent, following a documented recipe.
3. AC3: Prose cannot silently restate a frontmatter value. A restatement warns, a field link shows the value and fails when it is stale, and a field link can declare its field.
4. AC4: Spec criteria link to the Gherkin scenarios that test them, names inside configured fenced blocks are checked, and test results verify the criteria.
5. AC5: Controlled vocabulary lives in checkable records and exports Vale rules, so prose and step definitions use checked terms.
6. AC6: Ubiq's own features are records, and the adoption order derives from their declared dependencies.
7. AC7: A worked example repository applies this pattern, and all of its checks pass in CI.
8. AC8: Each generated file or section names the command that writes it, and pre-commit and CI fail when it is stale.
9. AC9: A check reports a section that other files link to by name, or that has checked fields, when it is not its own record file.
10. AC10: Starting with a Markdown-only author edit for a bug, a policy change, or a new feature, a clean checkout can regenerate or interpret each supported change and run its new and affected existing checks without an agent. The inventory demonstration rejects a rewrite that satisfies the new return value and violates an existing stock invariant.
11. AC11: Each schema field names what reads it: a check, a generator, or people. `ubiq check` fails on a field with no reader or a reader that does not exist, and warns on a field that has the same value in every record.

Each evidence diagram shows what a criterion tracks and what evidence its
record cites. The issue links track the work. The criterion's cited tests
decide whether it holds. Refresh these views with `ubiq maps --write`.

<details>
<summary>AC1 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC1 -->
```mermaid
flowchart TD
  accTitle: Does no-code-spec-goal meet AC1, and what supports it?
  accDescr {
    AC1 is partial.
    Tracked by issue #59.
    Supported by graph-blocks, which cites tests/test_mermaid.py test_matching_block_is_clean_and_stale_block_warns_with_line.
  }
  goal["no-code-spec-goal"]
  criterion["AC1 (partial)"]
  issue_59["Tracking issue #35;59"]
  feature_1["graph-blocks"]
  check_1["tests/test_mermaid.py#35;def test_matching_block_is_clean_and_stale_block_warns_with_line("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_59
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  click issue_59 "https://github.com/Ltilak13/ubiq/issues/59"
  click feature_1 "../../src/ubiq/features/graph-blocks.md"
  click check_1 "../../tests/test_mermaid.py#L70"
```

**Open the records**

- [Tracking issue #59](https://github.com/Ltilak13/ubiq/issues/59)
- [graph-blocks](../../src/ubiq/features/graph-blocks.md)
- [tests/test_mermaid.py#def test_matching_block_is_clean_and_stale_block_warns_with_line(](../../tests/test_mermaid.py#L70)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC2 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC2 base=ae00036e1a80 -->
```mermaid
flowchart TD
  accTitle: Does no-code-spec-goal meet AC2, and what supports it?
  accDescr {
    AC2 is checked by cited tests.
    Tracked by issue #72.
    Supported by no-code-checks, which cites tests/test_no_code_checks.py test_sample_passes_ubiq_check.
    Supported by no-code-checks, which cites scripts/check_no_code_recipe.sh npm run cucumber.
  }
  goal["no-code-spec-goal"]
  criterion["AC2 (checked by cited tests)"]
  issue_72["Tracking issue #35;72"]
  feature_1["no-code-checks"]
  check_1["tests/test_no_code_checks.py#35;def test_sample_passes_ubiq_check("]
  check_2["scripts/check_no_code_recipe.sh#35;npm run cucumber"]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_72
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click issue_72 "https://github.com/Ltilak13/ubiq/issues/72"
  click feature_1 "../../src/ubiq/features/no-code-checks.md"
  click check_1 "../../tests/test_no_code_checks.py#L19"
  click check_2 "../../scripts/check_no_code_recipe.sh#L38"
```

**Open the records**

- [Tracking issue #72](https://github.com/Ltilak13/ubiq/issues/72)
- [no-code-checks](../../src/ubiq/features/no-code-checks.md)
- [tests/test_no_code_checks.py#def test_sample_passes_ubiq_check(](../../tests/test_no_code_checks.py#L19)
- [scripts/check_no_code_recipe.sh#npm run cucumber](../../scripts/check_no_code_recipe.sh#L38)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC3 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC3 base=ecfeef4339bb -->
```mermaid
flowchart TD
  accTitle: Does no-code-spec-goal meet AC3, and what supports it?
  accDescr {
    AC3 is partial.
    Tracked by issue #63 and issue #65.
    Supported by restated-values, which cites tests/test_restated.py test_reports_each_restated_field_once_outside_code_and_links.
    Supported by field-links, which cites tests/test_field_values.py test_stale_null_and_non_text_fields_fail.
  }
  goal["no-code-spec-goal"]
  criterion["AC3 (partial)"]
  issue_63["Tracking issue #35;63"]
  issue_65["Tracking issue #35;65"]
  feature_1["restated-values"]
  check_1["tests/test_restated.py#35;def test_reports_each_restated_field_once_outside_code_and_links("]
  feature_2["field-links"]
  check_2["tests/test_field_values.py#35;def test_stale_null_and_non_text_fields_fail("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_63
  criterion -->|tracked by| issue_65
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_2
  click issue_63 "https://github.com/Ltilak13/ubiq/issues/63"
  click issue_65 "https://github.com/Ltilak13/ubiq/issues/65"
  click feature_1 "../../src/ubiq/features/restated-values.md"
  click check_1 "../../tests/test_restated.py#L19"
  click feature_2 "../../src/ubiq/features/field-links.md"
  click check_2 "../../tests/test_field_values.py#L50"
```

**Open the records**

- [Tracking issue #63](https://github.com/Ltilak13/ubiq/issues/63)
- [Tracking issue #65](https://github.com/Ltilak13/ubiq/issues/65)
- [restated-values](../../src/ubiq/features/restated-values.md)
- [tests/test_restated.py#def test_reports_each_restated_field_once_outside_code_and_links(](../../tests/test_restated.py#L19)
- [field-links](../../src/ubiq/features/field-links.md)
- [tests/test_field_values.py#def test_stale_null_and_non_text_fields_fail(](../../tests/test_field_values.py#L50)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC4 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC4 base=0942fc7ef753 -->
```mermaid
flowchart TD
  accTitle: Does no-code-spec-goal meet AC4, and what supports it?
  accDescr {
    AC4 is checked by cited tests.
    Tracked by issue #66 and issue #67.
    Supported by criterion-scenarios, which cites tests/test_criterion_scenarios.py test_a_passing_scenario_closes_the_criterion_issue.
    Supported by field-links, which cites tests/test_fences.py test_configured_fences_check_field_names_and_count_term_uses.
  }
  goal["no-code-spec-goal"]
  criterion["AC4 (checked by cited tests)"]
  issue_66["Tracking issue #35;66"]
  issue_67["Tracking issue #35;67"]
  feature_1["criterion-scenarios"]
  check_1["tests/test_criterion_scenarios.py#35;def test_a_passing_scenario_closes_the_criterion_issue("]
  feature_2["field-links"]
  check_2["tests/test_fences.py#35;def test_configured_fences_check_field_names_and_count_term_uses("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_66
  criterion -->|tracked by| issue_67
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_2
  click issue_66 "https://github.com/Ltilak13/ubiq/issues/66"
  click issue_67 "https://github.com/Ltilak13/ubiq/issues/67"
  click feature_1 "../../src/ubiq/features/criterion-scenarios.md"
  click check_1 "../../tests/test_criterion_scenarios.py#L237"
  click feature_2 "../../src/ubiq/features/field-links.md"
  click check_2 "../../tests/test_fences.py#L25"
```

**Open the records**

- [Tracking issue #66](https://github.com/Ltilak13/ubiq/issues/66)
- [Tracking issue #67](https://github.com/Ltilak13/ubiq/issues/67)
- [criterion-scenarios](../../src/ubiq/features/criterion-scenarios.md)
- [tests/test_criterion_scenarios.py#def test_a_passing_scenario_closes_the_criterion_issue(](../../tests/test_criterion_scenarios.py#L237)
- [field-links](../../src/ubiq/features/field-links.md)
- [tests/test_fences.py#def test_configured_fences_check_field_names_and_count_term_uses(](../../tests/test_fences.py#L25)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC6 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC6 base=0ed98f982465 -->
```mermaid
flowchart TD
  accTitle: Does no-code-spec-goal meet AC6, and what supports it?
  accDescr {
    AC6 is checked by cited tests.
    Tracked by issue #70.
    Supported by feature-planning, which cites tests/test_plan.py test_shipped_features_form_a_valid_order.
    Supported by feature-planning, which cites tests/test_plan.py test_plan_next_for_a_repo_using_some_features.
  }
  goal["no-code-spec-goal"]
  criterion["AC6 (checked by cited tests)"]
  issue_70["Tracking issue #35;70"]
  feature_1["feature-planning"]
  check_1["tests/test_plan.py#35;def test_shipped_features_form_a_valid_order("]
  check_2["tests/test_plan.py#35;def test_plan_next_for_a_repo_using_some_features("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_70
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click issue_70 "https://github.com/Ltilak13/ubiq/issues/70"
  click feature_1 "../../src/ubiq/features/feature-planning.md"
  click check_1 "../../tests/test_plan.py#L163"
  click check_2 "../../tests/test_plan.py#L116"
```

**Open the records**

- [Tracking issue #70](https://github.com/Ltilak13/ubiq/issues/70)
- [feature-planning](../../src/ubiq/features/feature-planning.md)
- [tests/test_plan.py#def test_shipped_features_form_a_valid_order(](../../tests/test_plan.py#L163)
- [tests/test_plan.py#def test_plan_next_for_a_repo_using_some_features(](../../tests/test_plan.py#L116)
<!-- /ubiq:map -->

</details>
