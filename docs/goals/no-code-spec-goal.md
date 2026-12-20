---
name: no-code-spec-goal
status: active
summary: Records that are the spec, docs, and tests, checked with no agent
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
    - feature: field-links
      implementation:
        path: src/ubiq/kinds.py
        anchor: 'Policy("value", "value", ("file",), "E013", Context.COMMENT)'
      check:
        path: tests/test_field_values.py
        anchor: def test_stale_null_and_non_text_fields_fail(
    - feature: vale-export
      implementation:
        path: .github/workflows/ci.yml
        anchor: 'run: scripts/check_vale.sh'
      check:
        path: tests/test_vale_ci.py
        anchor: def test_the_ini_runs_the_generated_style_on_live_docs_and_the_hedging_style_on_the_spec(
    gap: "Values and contracts (schema bindings and field links), rationale (Vale, which the `vale` job of CI now runs on Ubiq's live docs, decision 0032), relationships, and diagrams (#59) each have a home and a named check. Behavior has no home inside a record: goal scenarios sit in a `<goal>.feature` file beside the goal, and the inventory example's runnable table (decision 0033) is in a Markdown file that `ubiq check` does not read as a record. The fact homes policy names `.feature.md` as the home, and nothing reads one."
    missing_checks: "A check that reads behavior from a home inside a record, such as Gherkin in a `.feature.md` record, and runs it."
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
      - tests/test_no_code_checks.py:
          - test_the_no_code_recipe_passes_with_no_agent
          - test_the_sample_runs_every_check_in_pre_commit
          - test_ci_runs_the_recipe_on_every_push_and_pull_request
          - test_sample_passes_ubiq_check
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
    - feature: restated-values
      implementation:
        path: src/ubiq/field_edits.py
        anchor: def plan_restatements(
      check:
        path: tests/test_restated.py
        anchor: def test_sync_links_every_restatement_and_check_is_clean(
    - feature: field-links
      implementation:
        path: src/ubiq/kinds.py
        anchor: 'Policy("value", "value", ("file",), "E013", Context.COMMENT)'
      check:
        path: tests/test_field_values.py
        anchor: def test_stale_null_and_non_text_fields_fail(
    gap: "Restated-value warnings (PR #60) and checked field links that fail when stale (PR #61) are merged, and `ubiq sync` carries a changed label back to the field it links to (PR #514) and rewrites a restated value into a field link. A field link cannot yet declare a field that the frontmatter lacks (#63 is open): `ubiq sync` reports such a link and writes nothing."
    missing_checks: "A test that a field link to a field the frontmatter lacks declares that field (#63)."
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
      - tests/test_criterion_scenarios.py:
          - test_a_bound_criterion_without_a_scenario_is_e016
          - test_results_must_cover_all_declared_cases
          - test_a_passing_scenario_closes_the_criterion_issue
          - test_without_a_passing_result_the_criterion_stays_open
      - tests/test_fences.py:
          - test_configured_fences_check_field_names_and_count_term_uses
          - test_commented_fences_do_not_report_fields_or_count_terms
  AC5:
    assessment: partial
    priority: P1
    support:
    - feature: vale-export
      implementation:
        path: src/ubiq/vale.py
        anchor: def swap_style(
      check:
        path: tests/test_vale_export.py
        anchor: def test_the_swap_style_maps_each_use_instead_word_to_its_term_as_written(
    - feature: vale-export
      implementation:
        path: .github/workflows/ci.yml
        anchor: 'run: scripts/check_vale.sh'
      check:
        path: tests/test_vale_ci.py
        anchor: def test_the_vale_job_runs_the_script_on_the_top_of_a_stack_after_ubiq_check(
    gap: "Glossary records hold the vocabulary, `use_instead` lists the words prose replaces, `ubiq terms --format vale-vocab` and `--format vale-swap` export it, W030 reports a conflicting word, and the `vale` job runs the export on Ubiq's live docs (decision 0032, PRs #805 and #816). No check reads step definitions: `.vale.ini` lints Markdown only, and the no-code-checks sample does not use the exported vocabulary."
    missing_checks: "A test that a step definition that uses a `use_instead` word fails the vocabulary check, in this repository or in the no-code-checks sample."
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
      - tests/test_plan.py:
          - test_shipped_features_form_a_valid_order
          - test_plan_next_for_a_repo_using_some_features
          - test_shipped_feature_codes_match_the_spec
  AC7:
    assessment: partial
    support:
    - feature: no-code-checks
      implementation:
        path: examples/no-code-checks/.pre-commit-config.yaml
        anchor: 'id: cue-vet'
      check:
        path: tests/test_no_code_checks.py
        anchor: def test_the_no_code_recipe_passes_with_no_agent(
    - feature: no-code-checks
      implementation:
        path: .github/workflows/no-code-checks.yml
        anchor: 'run: scripts/check_no_code_recipe.sh'
      check:
        path: tests/test_no_code_checks.py
        anchor: def test_ci_runs_the_recipe_on_every_push_and_pull_request(
    gap: "The no-code-checks sample runs `ubiq check`, `cue vet`, `vale`, and `cucumber` in pre-commit and CI, and the inventory example runs the rows of a Markdown table against its service in CI (decision 0033). Neither applies the whole pattern: the sample keeps its scenarios in separate `.feature` files, and the inventory table is not a record and runs no CUE or Vale. #69 asks for one copyable example whose Markdown record holds the executable scenario, which waits on the behavior home of AC1."
    missing_checks: "A test that runs every check of one worked example whose Markdown records hold its executable scenarios, and that a broken copy fails for a stale label, a restated value, and a missing field (#69)."
    issues: [69]
  AC8:
    assessment: partial
    support:
    - feature: graph-blocks
      implementation:
        path: .pre-commit-config.yaml
        anchor: 'id: ubiq-maps'
      check:
        path: tests/test_pre_commit_config.py
        anchor: def test_the_hook_rewrites_a_stale_map_that_the_ci_command_reports(
    - feature: graph-blocks
      implementation:
        path: .github/workflows/ci.yml
        anchor: 'run: ubiq maps'
      check:
        path: tests/test_pre_commit_config.py
        anchor: def test_ci_fails_on_a_stale_record_map(
    gap: "A commit rewrites a stale record map and CI fails on one (step maps-pre-commit, PR #525). The goal, plan, and decision indexes open with a comment that names `ubiq maps --write`, and the inventory example's generated feature names `npm run examples -- --write`. Most generated sections do not: a `<!-- ubiq:map -->`, `ubiq:graph`, `ubiq:reference`, or `ubiq:schema-table` marker names its view and not the command, and no check requires a generated file or section to name one."
    missing_checks: "A test that every generated file and section in this repository names the command that writes it, and that a generated section without one is reported."
  AC9:
    assessment: deferred
    support: []
    gap: "Not built and not scheduled: no check reads which sections other files link to by name or which sections hold checked fields, and no plan step builds one. The fact homes policy states the rule for people. A step that builds the check would cite its tests here."
  AC10:
    assessment: partial
    support:
    - feature: no-code-checks
      implementation:
        path: examples/inventory/scripts/examples.ts
        anchor: export function runExample(
      check:
        path: tests/test_inventory_examples.py
        anchor: def test_the_table_runs_against_the_service_and_agrees_with_its_requirement(
    - feature: no-code-checks
      implementation:
        path: examples/inventory/scripts/mutations.ts
        anchor: double release against the examples
      check:
        path: tests/test_inventory_examples.py
        anchor: def test_a_changed_requirement_sentence_and_a_faulty_rewrite_fail_the_examples(
    gap: "The inventory example interprets the rows of a Markdown table against the service and renders them as a generated feature that cucumber runs, with no agent (decision 0033, PR #817). A rewrite that keeps the `ok` result of a repeated release and restores the stock again fails the units column. No demonstration starts from a Markdown-only edit for a bug fix, a policy change, or a new feature: no rule regenerates a region of the service, and the new-feature case with typed dependencies is not built."
    missing_checks: "A test for each of the bug fix, the policy change to `already_released`, and a new feature record, each made only in Markdown, in which the old service fails the new row, the regenerated or interpreted change passes it with every existing check, and a second generation run makes no edit (#213)."
    issues: [213]
  AC11:
    assessment: partial
    support:
    - feature: frontmatter-schemas
      implementation:
        path: src/ubiq/schemas.py
        anchor: def field_reader_diagnostics(
      check:
        path: tests/test_field_readers.py
        anchor: def test_a_field_with_no_reader_fails_at_its_line_in_the_schema(
    - feature: frontmatter-schemas
      implementation:
        path: src/ubiq/schemas.py
        anchor: def constant_field_diagnostics(
      check:
        path: tests/test_constant_fields.py
        anchor: def test_a_field_with_one_value_in_every_record_that_sets_it_warns_at_the_first(
    gap: "E021 fails on a field with no reader and on a reader that names neither `people` nor a symbol record, and W018 warns on a field with one value in every record that sets it (steps field-readers and constant-field-warning, PRs #522 and #523). E021 is opt-in per schema, and only the feature schema names its readers. The other schemas wait on symbol records for the modules that read them and on step `yaml-schemas` of plan schema-authoring."
    missing_checks: "A test that every schema this repository binds names a reader for each field."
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

The [fact homes policy](../policies/fact-homes.md) lists each kind of fact,
its home, and the check that reads it there. It also states when a fact gets its
own file and how derived files and diagrams stay current.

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

<!-- ubiq:map preset=criterion-evidence key=AC1 base=8d39a7ffe009 -->
```mermaid
flowchart TD
  accTitle: Does no-code-spec-goal meet AC1, and what supports it?
  accDescr {
    AC1 is partial.
    Tracked by issue #59.
    Supported by graph-blocks, which cites tests/test_mermaid.py test_matching_block_is_clean_and_stale_block_warns_with_line.
    Supported by field-links, which cites tests/test_field_values.py test_stale_null_and_non_text_fields_fail.
    Supported by vale-export, which cites tests/test_vale_ci.py test_the_ini_runs_the_generated_style_on_live_docs_and_the_hedging_style_on_the_spec.
  }
  goal["no-code-spec-goal"]
  criterion["AC1 (partial)"]
  issue_59["Tracking issue #35;59"]
  feature_1["graph-blocks"]
  check_1["tests/test_mermaid.py#35;def test_matching_block_is_clean_and_stale_block_warns_with_line("]
  feature_2["field-links"]
  check_2["tests/test_field_values.py#35;def test_stale_null_and_non_text_fields_fail("]
  feature_3["vale-export"]
  check_3["tests/test_vale_ci.py#35;def test_the_ini_runs_the_generated_style_on_live_docs_and_the_hedging_style_on_the_spec("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_59
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_2
  criterion -->|supported by| feature_3
  feature_3 -->|cites| check_3
  click issue_59 "https://github.com/Ltilak13/ubiq/issues/59"
  click feature_1 "../../src/ubiq/features/graph-blocks.md"
  click check_1 "../../tests/test_mermaid.py#L70"
  click feature_2 "../../src/ubiq/features/field-links.md"
  click check_2 "../../tests/test_field_values.py#L50"
  click feature_3 "../../src/ubiq/features/vale-export.md"
  click check_3 "../../tests/test_vale_ci.py#L53"
```

**Open the records**

- [Tracking issue #59](https://github.com/Ltilak13/ubiq/issues/59)
- [graph-blocks](../../src/ubiq/features/graph-blocks.md)
- [tests/test_mermaid.py#def test_matching_block_is_clean_and_stale_block_warns_with_line(](../../tests/test_mermaid.py#L70)
- [field-links](../../src/ubiq/features/field-links.md)
- [tests/test_field_values.py#def test_stale_null_and_non_text_fields_fail(](../../tests/test_field_values.py#L50)
- [vale-export](../../src/ubiq/features/vale-export.md)
- [tests/test_vale_ci.py#def test_the_ini_runs_the_generated_style_on_live_docs_and_the_hedging_style_on_the_spec(](../../tests/test_vale_ci.py#L53)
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
  click check_2 "../../scripts/check_no_code_recipe.sh#L35"
```

**Open the records**

- [Tracking issue #72](https://github.com/Ltilak13/ubiq/issues/72)
- [no-code-checks](../../src/ubiq/features/no-code-checks.md)
- [tests/test_no_code_checks.py#def test_sample_passes_ubiq_check(](../../tests/test_no_code_checks.py#L19)
- [scripts/check_no_code_recipe.sh#npm run cucumber](../../scripts/check_no_code_recipe.sh#L35)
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
    Supported by restated-values, which cites tests/test_restated.py test_sync_links_every_restatement_and_check_is_clean.
    Supported by field-links, which cites tests/test_field_values.py test_stale_null_and_non_text_fields_fail.
  }
  goal["no-code-spec-goal"]
  criterion["AC3 (partial)"]
  issue_63["Tracking issue #35;63"]
  issue_65["Tracking issue #35;65"]
  feature_1["restated-values"]
  check_1["tests/test_restated.py#35;def test_reports_each_restated_field_once_outside_code_and_links("]
  check_2["tests/test_restated.py#35;def test_sync_links_every_restatement_and_check_is_clean("]
  feature_2["field-links"]
  check_3["tests/test_field_values.py#35;def test_stale_null_and_non_text_fields_fail("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_63
  criterion -->|tracked by| issue_65
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_3
  click issue_63 "https://github.com/Ltilak13/ubiq/issues/63"
  click issue_65 "https://github.com/Ltilak13/ubiq/issues/65"
  click feature_1 "../../src/ubiq/features/restated-values.md"
  click check_1 "../../tests/test_restated.py#L20"
  click check_2 "../../tests/test_restated.py#L62"
  click feature_2 "../../src/ubiq/features/field-links.md"
  click check_3 "../../tests/test_field_values.py#L50"
```

**Open the records**

- [Tracking issue #63](https://github.com/Ltilak13/ubiq/issues/63)
- [Tracking issue #65](https://github.com/Ltilak13/ubiq/issues/65)
- [restated-values](../../src/ubiq/features/restated-values.md)
- [tests/test_restated.py#def test_reports_each_restated_field_once_outside_code_and_links(](../../tests/test_restated.py#L20)
- [tests/test_restated.py#def test_sync_links_every_restatement_and_check_is_clean(](../../tests/test_restated.py#L62)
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
  click check_1 "../../tests/test_criterion_scenarios.py#L238"
  click feature_2 "../../src/ubiq/features/field-links.md"
  click check_2 "../../tests/test_fences.py#L25"
```

**Open the records**

- [Tracking issue #66](https://github.com/Ltilak13/ubiq/issues/66)
- [Tracking issue #67](https://github.com/Ltilak13/ubiq/issues/67)
- [criterion-scenarios](../../src/ubiq/features/criterion-scenarios.md)
- [tests/test_criterion_scenarios.py#def test_a_passing_scenario_closes_the_criterion_issue(](../../tests/test_criterion_scenarios.py#L238)
- [field-links](../../src/ubiq/features/field-links.md)
- [tests/test_fences.py#def test_configured_fences_check_field_names_and_count_term_uses(](../../tests/test_fences.py#L25)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC5 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC5 base=ed8d994af7db -->
```mermaid
flowchart TD
  accTitle: Does no-code-spec-goal meet AC5, and what supports it?
  accDescr {
    AC5 is partial.
    Tracked by issue #68.
    Supported by vale-export, which cites tests/test_vale_export.py test_the_swap_style_maps_each_use_instead_word_to_its_term_as_written.
    Supported by vale-export, which cites tests/test_vale_ci.py test_the_vale_job_runs_the_script_on_the_top_of_a_stack_after_ubiq_check.
  }
  goal["no-code-spec-goal"]
  criterion["AC5 (partial)"]
  issue_68["Tracking issue #35;68"]
  feature_1["vale-export"]
  check_1["tests/test_vale_export.py#35;def test_the_swap_style_maps_each_use_instead_word_to_its_term_as_written("]
  check_2["tests/test_vale_ci.py#35;def test_the_vale_job_runs_the_script_on_the_top_of_a_stack_after_ubiq_check("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_68
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click issue_68 "https://github.com/Ltilak13/ubiq/issues/68"
  click feature_1 "../../src/ubiq/features/vale-export.md"
  click check_1 "../../tests/test_vale_export.py#L40"
  click check_2 "../../tests/test_vale_ci.py#L45"
```

**Open the records**

- [Tracking issue #68](https://github.com/Ltilak13/ubiq/issues/68)
- [vale-export](../../src/ubiq/features/vale-export.md)
- [tests/test_vale_export.py#def test_the_swap_style_maps_each_use_instead_word_to_its_term_as_written(](../../tests/test_vale_export.py#L40)
- [tests/test_vale_ci.py#def test_the_vale_job_runs_the_script_on_the_top_of_a_stack_after_ubiq_check(](../../tests/test_vale_ci.py#L45)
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

<details>
<summary>AC7 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC7 base=e89940585784 -->
```mermaid
flowchart TD
  accTitle: Does no-code-spec-goal meet AC7, and what supports it?
  accDescr {
    AC7 is partial.
    Tracked by issue #69.
    Supported by no-code-checks, which cites tests/test_no_code_checks.py test_the_no_code_recipe_passes_with_no_agent.
    Supported by no-code-checks, which cites tests/test_no_code_checks.py test_ci_runs_the_recipe_on_every_push_and_pull_request.
  }
  goal["no-code-spec-goal"]
  criterion["AC7 (partial)"]
  issue_69["Tracking issue #35;69"]
  feature_1["no-code-checks"]
  check_1["tests/test_no_code_checks.py#35;def test_the_no_code_recipe_passes_with_no_agent("]
  check_2["tests/test_no_code_checks.py#35;def test_ci_runs_the_recipe_on_every_push_and_pull_request("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_69
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click issue_69 "https://github.com/Ltilak13/ubiq/issues/69"
  click feature_1 "../../src/ubiq/features/no-code-checks.md"
  click check_1 "../../tests/test_no_code_checks.py#L60"
  click check_2 "../../tests/test_no_code_checks.py#L51"
```

**Open the records**

- [Tracking issue #69](https://github.com/Ltilak13/ubiq/issues/69)
- [no-code-checks](../../src/ubiq/features/no-code-checks.md)
- [tests/test_no_code_checks.py#def test_the_no_code_recipe_passes_with_no_agent(](../../tests/test_no_code_checks.py#L60)
- [tests/test_no_code_checks.py#def test_ci_runs_the_recipe_on_every_push_and_pull_request(](../../tests/test_no_code_checks.py#L51)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC8 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC8 base=44568a86d087 -->
```mermaid
flowchart TD
  accTitle: Does no-code-spec-goal meet AC8, and what supports it?
  accDescr {
    AC8 is partial.
    Supported by graph-blocks, which cites tests/test_pre_commit_config.py test_the_hook_rewrites_a_stale_map_that_the_ci_command_reports.
    Supported by graph-blocks, which cites tests/test_pre_commit_config.py test_ci_fails_on_a_stale_record_map.
  }
  goal["no-code-spec-goal"]
  criterion["AC8 (partial)"]
  feature_1["graph-blocks"]
  check_1["tests/test_pre_commit_config.py#35;def test_the_hook_rewrites_a_stale_map_that_the_ci_command_reports("]
  check_2["tests/test_pre_commit_config.py#35;def test_ci_fails_on_a_stale_record_map("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click feature_1 "../../src/ubiq/features/graph-blocks.md"
  click check_1 "../../tests/test_pre_commit_config.py#L66"
  click check_2 "../../tests/test_pre_commit_config.py#L58"
```

**Open the records**

- [graph-blocks](../../src/ubiq/features/graph-blocks.md)
- [tests/test_pre_commit_config.py#def test_the_hook_rewrites_a_stale_map_that_the_ci_command_reports(](../../tests/test_pre_commit_config.py#L66)
- [tests/test_pre_commit_config.py#def test_ci_fails_on_a_stale_record_map(](../../tests/test_pre_commit_config.py#L58)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC10 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC10 base=905de7c0176c -->
```mermaid
flowchart TD
  accTitle: Does no-code-spec-goal meet AC10, and what supports it?
  accDescr {
    AC10 is partial.
    Tracked by issue #213.
    Supported by no-code-checks, which cites tests/test_inventory_examples.py test_the_table_runs_against_the_service_and_agrees_with_its_requirement.
    Supported by no-code-checks, which cites tests/test_inventory_examples.py test_a_changed_requirement_sentence_and_a_faulty_rewrite_fail_the_examples.
  }
  goal["no-code-spec-goal"]
  criterion["AC10 (partial)"]
  issue_213["Tracking issue #35;213"]
  feature_1["no-code-checks"]
  check_1["tests/test_inventory_examples.py#35;def test_the_table_runs_against_the_service_and_agrees_with_its_requirement("]
  check_2["tests/test_inventory_examples.py#35;def test_a_changed_requirement_sentence_and_a_faulty_rewrite_fail_the_examples("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_213
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click issue_213 "https://github.com/Ltilak13/ubiq/issues/213"
  click feature_1 "../../src/ubiq/features/no-code-checks.md"
  click check_1 "../../tests/test_inventory_examples.py#L44"
  click check_2 "../../tests/test_inventory_examples.py#L61"
```

**Open the records**

- [Tracking issue #213](https://github.com/Ltilak13/ubiq/issues/213)
- [no-code-checks](../../src/ubiq/features/no-code-checks.md)
- [tests/test_inventory_examples.py#def test_the_table_runs_against_the_service_and_agrees_with_its_requirement(](../../tests/test_inventory_examples.py#L44)
- [tests/test_inventory_examples.py#def test_a_changed_requirement_sentence_and_a_faulty_rewrite_fail_the_examples(](../../tests/test_inventory_examples.py#L61)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC11 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC11 base=bec59882e238 -->
```mermaid
flowchart TD
  accTitle: Does no-code-spec-goal meet AC11, and what supports it?
  accDescr {
    AC11 is partial.
    Supported by frontmatter-schemas, which cites tests/test_field_readers.py test_a_field_with_no_reader_fails_at_its_line_in_the_schema.
    Supported by frontmatter-schemas, which cites tests/test_constant_fields.py test_a_field_with_one_value_in_every_record_that_sets_it_warns_at_the_first.
  }
  goal["no-code-spec-goal"]
  criterion["AC11 (partial)"]
  feature_1["frontmatter-schemas"]
  check_1["tests/test_field_readers.py#35;def test_a_field_with_no_reader_fails_at_its_line_in_the_schema("]
  check_2["tests/test_constant_fields.py#35;def test_a_field_with_one_value_in_every_record_that_sets_it_warns_at_the_first("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click feature_1 "../../src/ubiq/features/frontmatter-schemas.md"
  click check_1 "../../tests/test_field_readers.py#L57"
  click check_2 "../../tests/test_constant_fields.py#L40"
```

**Open the records**

- [frontmatter-schemas](../../src/ubiq/features/frontmatter-schemas.md)
- [tests/test_field_readers.py#def test_a_field_with_no_reader_fails_at_its_line_in_the_schema(](../../tests/test_field_readers.py#L57)
- [tests/test_constant_fields.py#def test_a_field_with_one_value_in_every_record_that_sets_it_warns_at_the_first(](../../tests/test_constant_fields.py#L40)
<!-- /ubiq:map -->

</details>
