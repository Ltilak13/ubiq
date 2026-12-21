---
name: value-views
status: active
steps:
  value-views-decision:
    requires: []
    branch: claude/focused-hypatia-5zk6w1
    base: main
    pr: 1018
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision value-views by merging pull request 1018."
      at: ac6391e790dd40837aa8075f53f7a34459891e04
      date: 2026-12-21
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  nested-field-links:
    requires: [value-views-decision]
    branch: claude/focused-hypatia-5zk6w1-nested-field-links
    base: claude/focused-hypatia-5zk6w1
    pr: 1017
    checks:
      - tests/test_field_values.py:
          - test_a_nested_field_label_is_checked
          - test_a_dotted_top_level_key_and_an_anchor_win_over_a_path
          - test_the_longest_key_wins_at_each_level
          - test_a_path_to_a_list_item_a_missing_key_or_a_map_fails
      - tests/test_field_edits.py:
          - test_a_changed_nested_field_rewrites_its_labels
          - test_an_edited_nested_label_is_reported_and_writes_nothing
    advances:
      - goal: no-code-spec-goal
        criterion: AC1
  constant-values:
    requires: [value-views-decision, nested-field-links]
    branch: claude/focused-hypatia-5zk6w1-constant-values
    base: claude/focused-hypatia-5zk6w1-nested-field-links
    pr: 1016
    checks:
      - tests/test_symbols.py:
          - test_a_declared_value_that_matches_the_literal_passes
          - test_a_declared_value_that_differs_is_e010_naming_both_places
          - test_a_value_on_a_definition_that_is_not_one_literal_is_e010
          - test_a_function_record_with_a_value_is_e010
          - test_a_constant_without_a_value_is_not_compared
          - test_a_field_link_shows_a_declared_value_and_fails_when_stale
    advances:
      - goal: no-code-spec-goal
        criterion: AC1
  restatement-links:
    requires: [value-views-decision]
    branch: claude/focused-hypatia-5zk6w1-restatement-links
    base: claude/focused-hypatia-5zk6w1-constant-values
    pr: 1015
    checks:
      - tests/test_restated.py:
          - test_sync_links_every_restatement_and_check_is_clean
          - test_sync_leaves_code_links_and_comments_alone
          - test_sync_does_nothing_unless_restated_values_is_configured
          - test_sync_reports_a_value_that_two_fields_share_and_writes_nothing
          - test_sync_applies_a_restatement_beside_a_stale_field_link_label
    advances:
      - goal: no-code-spec-goal
        criterion: AC3
  declared-fields:
    requires: [value-views-decision]
    branch: claude/focused-hypatia-5zk6w1-declared-fields
    base: claude/focused-hypatia-5zk6w1-restatement-links
    pr: 1014
    issue: 63
    checks:
      - tests/test_field_edits.py:
          - test_a_field_link_declares_its_missing_field_as_an_integer_through_the_schema
          - test_two_links_to_a_missing_field_with_different_labels_are_reported_and_nothing_is_written
          - test_a_field_no_schema_defines_is_not_declared_and_stays_an_error
          - test_a_label_the_schema_rejects_for_the_missing_field_is_reported
          - test_a_link_from_another_document_alone_declares_the_field
    advances:
      - goal: no-code-spec-goal
        criterion: AC3
---

# One home for a value, and checked views of it

The owner wants to read values in prose, constants especially. A constant in code cannot be
shown in prose today, a restated value only warns, and a field link cannot declare its
field. This plan decides that frontmatter declares each value and every other copy is a
checked view, and builds the checks that make it so.

## Steps

- `value-views-decision`: Accept or reject [decision 0050](../decisions/0050-value-views.md),
  which keeps each value in one frontmatter field and checks the field links and Python
  constants that show it. A decision is a judgment, so the step is done with a `review` when
  the owner accepts it.
- `nested-field-links`: Let a field link's fragment be a dotted path into nested maps, and
  check it as E013 does a missing field.
- `constant-values`: Let a symbol entry declare `value` for a module-level constant, and
  report a mismatch with the assigned literal as E010.
- `restatement-links`: Make `ubiq sync` rewrite a restatement that W008 reports into a
  field link.
- `declared-fields`: Make `ubiq sync` write a field that a field link names and a bound
  schema defines. This step finishes issue #63.

A step gets `checks:` in the pull request that starts its work.

<!-- ubiq:map preset=plan-prerequisites base=38e306c8d4f2 -->
```mermaid
flowchart LR
  accTitle: Which value-views steps wait on which?
  accDescr {
    value-views has 5 steps.
    No prerequisites: value-views-decision.
    constant-values waits on nested-field-links and value-views-decision.
    declared-fields waits on value-views-decision.
    nested-field-links waits on value-views-decision.
    restatement-links waits on value-views-decision.
    Nothing waits on constant-values, declared-fields and restatement-links.
    Implemented by pull requests: constant-values (#1016), declared-fields (#1014), nested-field-links (#1017), restatement-links (#1015) and value-views-decision (#1018).
  }
  step_1["constant-values"]
  step_2["declared-fields (#35;63)"]
  step_3["nested-field-links"]
  step_4["restatement-links"]
  step_5["value-views-decision"]
  pr_1016["Pull request #35;1016"]
  pr_1014["Pull request #35;1014"]
  pr_1017["Pull request #35;1017"]
  pr_1015["Pull request #35;1015"]
  pr_1018["Pull request #35;1018"]
  step_3 --> step_1
  step_5 --> step_1
  step_5 --> step_2
  step_5 --> step_3
  step_5 --> step_4
  step_1 -->|implemented by| pr_1016
  step_2 -->|implemented by| pr_1014
  step_3 -->|implemented by| pr_1017
  step_4 -->|implemented by| pr_1015
  step_5 -->|implemented by| pr_1018
  click step_2 "https://github.com/Ltilak13/ubiq/issues/63"
  click pr_1016 "https://github.com/Ltilak13/ubiq/pull/1016"
  click pr_1014 "https://github.com/Ltilak13/ubiq/pull/1014"
  click pr_1017 "https://github.com/Ltilak13/ubiq/pull/1017"
  click pr_1015 "https://github.com/Ltilak13/ubiq/pull/1015"
  click pr_1018 "https://github.com/Ltilak13/ubiq/pull/1018"
```

**Open the records**

- [declared-fields (#63)](https://github.com/Ltilak13/ubiq/issues/63)
- [Pull request #1016](https://github.com/Ltilak13/ubiq/pull/1016)
- [Pull request #1014](https://github.com/Ltilak13/ubiq/pull/1014)
- [Pull request #1017](https://github.com/Ltilak13/ubiq/pull/1017)
- [Pull request #1015](https://github.com/Ltilak13/ubiq/pull/1015)
- [Pull request #1018](https://github.com/Ltilak13/ubiq/pull/1018)
<!-- /ubiq:map -->
