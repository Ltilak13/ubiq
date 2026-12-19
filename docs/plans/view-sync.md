---
name: view-sync
status: active
issue: 134
priority: P3
steps:
  write-command-rule:
    requires: []
    branch: claude/peaceful-bohr-pidpf8
    base: main
    pr: 514
    checks:
      - tests/test_write_commands.py::test_a_dry_run_prints_the_diff_that_write_applies_and_exits_1
      - tests/test_write_commands.py::test_a_dry_run_exits_0_and_prints_no_diff_when_nothing_would_change
      - tests/test_write_commands.py::test_a_second_write_changes_nothing
      - tests/test_write_commands.py::test_no_command_writes_a_block_through_a_symlink_out_of_the_repository
      - tests/test_write_commands.py::test_the_spec_names_every_command_that_writes_and_its_exceptions
  view-baseline:
    requires: []
    branch: claude/peaceful-bohr-pidpf8
    base: main
    pr: 514
    checks:
      - tests/test_view_baseline.py::test_a_digest_covers_the_facts_not_their_order_or_repeats
      - tests/test_view_baseline.py::test_three_digests_decide_which_side_changed
      - tests/test_view_baseline.py::test_maps_write_records_the_digest_of_the_arrows_in_the_marker
      - tests/test_view_baseline.py::test_a_layout_change_that_keeps_the_arrows_keeps_the_baseline
      - tests/test_view_baseline.py::test_a_block_without_a_baseline_is_regenerated_from_frontmatter_and_gains_one
      - tests/test_view_baseline.py::test_a_current_block_without_a_baseline_is_left_as_it_is
      - tests/test_view_baseline.py::test_a_baseline_that_differs_from_the_records_is_w016
      - tests/test_view_baseline.py::test_the_decision_names_the_rule_this_module_runs
  diagram-edits:
    requires: [view-baseline, write-command-rule]
    branch: claude/peaceful-bohr-pidpf8
    base: main
    pr: 514
    checks:
      - tests/test_view_edits.py::test_an_added_arrow_becomes_a_requires_value_and_the_views_are_regenerated
      - tests/test_view_edits.py::test_a_removed_arrow_removes_the_requires_value
      - tests/test_view_edits.py::test_a_conflict_names_both_locations_and_writes_nothing
      - tests/test_view_edits.py::test_an_arrow_from_a_node_that_names_no_step_is_reported_not_invented
      - tests/test_view_edits.py::test_an_arrow_to_a_record_that_does_not_exist_is_reported_not_invented
      - tests/test_view_edits.py::test_an_arrow_that_no_field_holds_is_reported
      - tests/test_view_edits.py::test_a_layout_edit_is_not_adopted
      - tests/test_view_edits.py::test_requires_is_rewritten_in_place_or_not_at_all
      - tests/test_view_edits.py::test_every_map_in_this_repository_reads_back_as_its_records
  field-link-edits:
    requires: [view-baseline, write-command-rule]
    branch: claude/peaceful-bohr-pidpf8
    base: main
    pr: 514
    checks:
      - tests/test_field_edits.py::test_a_changed_label_updates_its_field_typed_through_the_schema
      - tests/test_field_edits.py::test_a_label_of_a_string_field_stays_a_string
      - tests/test_field_edits.py::test_a_label_of_a_list_field_becomes_its_items
      - tests/test_field_edits.py::test_a_changed_value_rewrites_every_label_and_keeps_its_emphasis
      - tests/test_field_edits.py::test_a_label_and_a_value_that_both_changed_conflict_and_nothing_is_written
      - tests/test_field_edits.py::test_two_labels_changed_to_different_text_are_reported
      - tests/test_field_edits.py::test_without_a_commit_the_field_wins
      - tests/test_field_edits.py::test_a_field_is_assigned_in_place_or_not_at_all
  readme-line-edits:
    requires: [view-baseline, write-command-rule]
    branch: claude/peaceful-bohr-pidpf8
    base: main
    pr: 514
    checks:
      - tests/test_readme_line_edits.py::test_a_changed_readme_line_updates_the_field_and_every_other_readme
      - tests/test_readme_line_edits.py::test_a_changed_field_rewrites_each_readme_line
      - tests/test_readme_line_edits.py::test_a_readme_line_and_its_field_that_both_changed_conflict
  github-adoption:
    issue: 531
    requires: [view-baseline, write-command-rule]
    branch: claude/epic-franklin-146d26-github-adoption
    base: main
    pr: 921
    checks:
      - tests/test_github_adoption.py::test_a_priority_label_edited_on_github_is_a_patch_that_write_applies
      - tests/test_github_adoption.py::test_blocked_by_links_edited_on_github_become_requires_values
      - tests/test_github_adoption.py::test_a_sub_issue_moved_on_github_becomes_the_part_of_of_its_record
      - tests/test_github_adoption.py::test_a_record_that_changed_since_main_conflicts_and_nothing_is_written
      - tests/test_github_adoption.py::test_a_working_tree_that_already_holds_githubs_value_needs_no_patch
      - tests/test_github_adoption.py::test_only_a_fact_that_a_facts_entry_mirrors_is_adopted
      - tests/test_github_adoption.py::test_the_drift_job_prints_the_patch_that_adopts_the_drift_in_its_summary
  decision-list-conflicts:
    requires: []
    branch: fix/decisions-index-conflicts
    base: main
    pr: 880
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision decision-list-without-proposals by merging pull request 880."
      at: 83c6230d6f47ba813261be7b05480b9b51e70032
      date: 2026-12-19
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  decision-list-decided-only:
    requires: [decision-list-conflicts]
    branch: claude/epic-franklin-146d26-decided-only-list
    base: fix/decisions-index-conflicts
    pr: 916
    checks:
      - tests/test_decision_records.py::test_proposing_a_decision_leaves_the_decision_list_unchanged
    advances:
      - goal: human-agent-readability-goal
        criterion: AC10
---

# Plan: view sync

This plan sequences the work in [Edit any view and sync it back to frontmatter](https://github.com/Ltilak13/ubiq/issues/134).
Frontmatter stays the only store. A person or a model can change a fact in a generated
view (a diagram arrow, a field-link label, a README line, a GitHub issue), and one run of
`ubiq sync` turns that change into a frontmatter edit and regenerates every other view.

The work used to be the `view-sync` step of [frontmatter tracking](frontmatter-tracking.md).
It became its own plan on 2026-12-11 because it is several features, and because one part
reverses a decision of that plan's spec (#118).

## How to read the steps

- `write-command-rule` documents in [the spec](../spec.md) the rule every writing command
  follows: a dry run by default that prints a unified diff and exits 0 when there is nothing
  to change and 1 when there is; `--write` edits files and `--apply` changes an external
  service, and neither is the default; one direction per fact per run, no symlinks out of
  the repository, idempotent. `ubiq sync github` (#119) already follows it, and `ubiq init`
  and `ubiq new` are the noted exception (they create files and refuse to overwrite). `ubiq maps`,
  `ubiq adoption`, `ubiq support`, and `ubiq decisions` already take `--write` but do not
  all follow the rule (for example, `maps` reports a stale map instead of printing a diff),
  so this step brings them under it.
- `view-baseline` decides how a run tells which side changed. Comparing a view with what
  frontmatter would generate today shows that they differ, not whether the view or the
  frontmatter was edited. A run needs the last state it generated or adopted. The step
  records where that state lives in a decision record, so the conflict rule in #134 ("both
  changed and disagree") can be tested. [Decision 0021](../decisions/0021-view-baseline.md)
  proposes a digest of the view's facts in its own marker.
- `diagram-edits`: an added or removed arrow in a marked Mermaid block becomes an added or
  removed `requires` or `part_of` value, using the edge names that `schema-edge-diagrams`
  gave each field. An arrow that names no record is reported, not invented (#128).
  `ubiq sync` does this for the `requires` arrows of `plan-steps` record maps
  ([editing a record map](../spec.md#editing-a-record-map)). No map that ubiq rewrites
  draws a `part_of` field yet, so a changed `part_of` arrow is reported.
- `field-link-edits`: a changed label in a checked field link (#61) becomes the field's
  value, typed through the record's schema. Related: prose-first values (#63). A field
  link has no marker, so its baseline is the committed file at `HEAD`
  ([editing a field link](../spec.md#editing-a-field-link)).
- `readme-line-edits`: a changed copy of a field in a composed README line updates that
  field (#65). README generation itself is #173. A composed README line is a field link
  in a managed section, so it follows `field-link-edits`.
- `github-adoption`: `ubiq sync --from github` prints the frontmatter patch that would
  adopt a hand edit on GitHub (a priority label, a blocked-by link, a sub-issue). CI never
  writes to git. This step reverses #118's rule that the GitHub mirror is one-directional
  and that `--apply` restores drifted facts, so it starts only after a decision record
  changes that rule. [Decision 0022](../decisions/0022-github-adoption.md) made that
  change.
- `decision-list-conflicts` tracks [decision 0038](../decisions/0038-decision-list-without-proposals.md),
  which proposes that the generated decision list leave out proposed decisions, so that open
  decision pull requests stop conflicting in `docs/decisions/README.md` each time one merges.
- `decision-list-decided-only` builds decision 0038, stacked on its pull request: the
  generator, the spec, the `built` description, the decisions README, and the cited test.
- Conflicts: in every step, when a view and its frontmatter both changed and disagree, the
  run stops, names both locations, and writes nothing. Only facts carry back; layout,
  styling, and the prose around a value stay as written.

Each step cites the tests that prove it in `checks:` before its work starts, following
[adding work](../agents/add-work.md). #134's acceptance criteria and its example scenarios
are the starting point for those tests.

<details>
<summary>Dependency diagram</summary>

Arrows point from prerequisites to the steps they unlock. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=ca941e62a8e2 -->
```mermaid
flowchart LR
  accTitle: Which view-sync steps wait on which?
  accDescr {
    view-sync has 8 steps.
    No prerequisites: decision-list-conflicts, view-baseline and write-command-rule.
    decision-list-decided-only waits on decision-list-conflicts.
    diagram-edits waits on view-baseline and write-command-rule.
    field-link-edits waits on view-baseline and write-command-rule.
    github-adoption waits on view-baseline and write-command-rule.
    readme-line-edits waits on view-baseline and write-command-rule.
    Nothing waits on decision-list-decided-only, diagram-edits, field-link-edits, github-adoption and readme-line-edits.
    Implemented by pull requests: decision-list-conflicts (#880), decision-list-decided-only (#916), diagram-edits (#514), field-link-edits (#514), github-adoption (#921), readme-line-edits (#514), view-baseline (#514) and write-command-rule (#514).
  }
  step_1["decision-list-conflicts"]
  step_2["decision-list-decided-only"]
  step_3["diagram-edits"]
  step_4["field-link-edits"]
  step_5["github-adoption (#35;531)"]
  step_6["readme-line-edits"]
  step_7["view-baseline"]
  step_8["write-command-rule"]
  pr_880["Pull request #35;880"]
  pr_916["Pull request #35;916"]
  pr_514["Pull request #35;514"]
  pr_921["Pull request #35;921"]
  step_1 --> step_2
  step_7 --> step_3
  step_8 --> step_3
  step_7 --> step_4
  step_8 --> step_4
  step_7 --> step_5
  step_8 --> step_5
  step_7 --> step_6
  step_8 --> step_6
  step_1 -->|implemented by| pr_880
  step_2 -->|implemented by| pr_916
  step_3 -->|implemented by| pr_514
  step_4 -->|implemented by| pr_514
  step_5 -->|implemented by| pr_921
  step_6 -->|implemented by| pr_514
  step_7 -->|implemented by| pr_514
  step_8 -->|implemented by| pr_514
  click step_5 "https://github.com/Ltilak13/ubiq/issues/531"
  click pr_880 "https://github.com/Ltilak13/ubiq/pull/880"
  click pr_916 "https://github.com/Ltilak13/ubiq/pull/916"
  click pr_514 "https://github.com/Ltilak13/ubiq/pull/514"
  click pr_921 "https://github.com/Ltilak13/ubiq/pull/921"
```

**Open the records**

- [github-adoption (#531)](https://github.com/Ltilak13/ubiq/issues/531)
- [Pull request #880](https://github.com/Ltilak13/ubiq/pull/880)
- [Pull request #916](https://github.com/Ltilak13/ubiq/pull/916)
- [Pull request #514](https://github.com/Ltilak13/ubiq/pull/514)
- [Pull request #921](https://github.com/Ltilak13/ubiq/pull/921)
<!-- /ubiq:map -->

</details>
