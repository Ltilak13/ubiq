---
name: init-apply
status: done
issue: 306
priority: P2
steps:
  delimiter-qualified-refs:
    requires: []
    branch: fix-delimiter-qualified-refs
    base: main
    pr: 304
    checks:
      - tests/test_regressions.py::test_qualified_delimiter_resolves_within_its_namespace
      - tests/test_regressions.py::test_qualified_delimiter_does_not_fall_back_to_a_same_named_term
      - tests/test_regressions.py::test_unqualified_delimiter_is_unchanged
      - tests/test_regressions.py::test_a_delimiter_skips_link_destinations_and_html_attributes
      - tests/test_regressions.py::test_a_delimiter_skips_bare_url_paths_and_queries
      - tests/test_regressions.py::test_comments_hide_mentions_but_not_delimiters
      - tests/test_regressions.py::test_colon_after_an_unknown_namespace_keeps_the_old_reading
      - tests/test_regressions.py::test_only_known_checks_the_qualified_name
      - tests/test_regressions.py::test_except_applies_to_the_name_of_a_qualified_delimiter
  double-colon-split:
    requires: []
    branch: fix-split-double-colon
    base: main
    pr: 305
    checks:
      - tests/test_external_resolution.py::test_double_colon_is_one_name_even_when_its_prefix_is_a_namespace
      - tests/test_external_resolution.py::test_single_colon_still_qualifies_and_ratio_terms_still_resolve
      - tests/test_kinds.py::test_double_colon_names_resolve_while_single_colon_qualifies
  init-family-globs:
    requires: []
    branch: init-family-globs
    base: main
    pr: 309
    checks:
      - tests/test_discovery.py::test_init_registers_one_glob_for_a_flat_skill_root
      - tests/test_discovery.py::test_init_uses_a_recursive_glob_when_skill_depths_vary
      - tests/test_discovery.py::test_init_gives_each_skill_root_its_own_rule_without_double_registration
      - tests/test_discovery.py::test_init_gives_a_root_level_skill_its_own_rule
      - tests/test_discovery.py::test_init_limits_root_skill_docs_to_the_skills_own_files
      - tests/test_discovery.py::test_init_docs_list_only_guides_and_folders_that_exist
      - tests/test_discovery.py::test_init_writes_historical_only_for_changelogs_that_exist
      - tests/test_discovery.py::test_init_sets_slash_delimiter_when_skills_exist
      - tests/test_discovery.py::test_init_and_check_scan_every_skill_file
  init-no-invented-inventory:
    requires: []
    branch: step-init-no-invented-inventory
    base: init-apply
    checks:
      - tests/test_discovery.py::test_init_writes_no_asset_catalog_or_sidecars
      - tests/test_discovery.py::test_init_keeps_unnamed_assets_as_proposals_in_discovery_json
    issue: 325
    pr: 430
  term-from-stem:
    requires: []
    branch: term-from-stem
    base: main
    pr: 308
    checks:
      - tests/test_term_from_stem.py::test_stem_names_a_record_without_a_name_field
      - tests/test_term_from_stem.py::test_stem_record_takes_the_rule_namespace
      - tests/test_term_from_stem.py::test_term_from_with_term_field_is_e008_naming_the_rule
      - tests/test_term_from_stem.py::test_unknown_term_from_value_is_e008
      - tests/test_term_from_stem.py::test_frontmatter_aliases_and_overlay_aliases_apply_to_stem_records
      - tests/test_term_from_stem.py::test_ref_fields_in_stem_record_frontmatter_are_checked
      - tests/test_term_from_stem.py::test_colliding_stems_in_one_namespace_are_e001
      - tests/test_term_from_stem.py::test_same_stem_in_different_namespaces_does_not_collide
      - tests/test_term_from_stem.py::test_stem_rule_and_plain_rule_on_one_file_conflict_as_e008
  commands-family:
    requires: [term-from-stem]
    branch: step-commands-family
    base: init-apply
    checks:
      - tests/test_discovery.py::test_discover_groups_command_files_in_the_command_namespace
      - tests/test_discovery.py::test_init_names_commands_by_their_file_stem_with_one_rule_per_folder
      - tests/test_discovery.py::test_discover_does_not_file_test_files_as_hooks_or_scripts
      - tests/test_discovery.py::test_discover_counts_extensionless_executables_under_scripts
      - tests/test_discovery.py::test_init_adds_concepts_md_as_a_docs_root
      - tests/test_discovery.py::test_a_command_folders_own_ns_overrides_the_command_namespace
    issue: 326
    pr: 430
  catalog-jsonpath:
    requires: []
    issue: 312
    pr: 346
    branch: catalog-jsonpath
    base: main
    checks:
      - tests/test_catalog.py::test_jsonpath_items_select_values_from_object_arrays
      - tests/test_catalog.py::test_jsonpath_items_accept_root_prefix
      - tests/test_catalog.py::test_unsupported_items_syntax_is_config_error
      - tests/test_catalog.py::test_jsonpath_items_selecting_nothing_is_e005
  delimiter-default-ns:
    requires: [delimiter-qualified-refs]
    branch: step-delimiter-default-ns
    base: init-apply
    checks:
      - tests/test_regressions.py::test_delimiter_ns_names_the_namespace_of_an_unqualified_ref
      - tests/test_regressions.py::test_qualified_ref_overrides_the_delimiter_ns
      - tests/test_regressions.py::test_unqualified_ref_outside_the_delimiter_ns_is_unresolved
      - tests/test_regressions.py::test_delimiter_ns_must_be_a_string
      - tests/test_regressions.py::test_delimiter_ns_naming_no_namespace_is_reported
    issue: 328
    pr: 430
  overlay-heading-source:
    requires: []
    branch: step-overlay-heading-source
    base: init-apply
    checks:
      - tests/test_overlay_heading_source.py::test_heading_source_defines_a_record_named_after_the_heading
      - tests/test_overlay_heading_source.py::test_link_to_the_heading_resolves_to_its_section_record
      - tests/test_overlay_heading_source.py::test_heading_source_naming_no_heading_is_e005
      - tests/test_overlay_heading_source.py::test_two_overlays_on_one_heading_are_e005
      - tests/test_overlay_heading_source.py::test_a_section_record_and_its_file_record_resolve_apart
      - tests/test_overlay_heading_source.py::test_a_section_record_does_not_take_its_files_ownership
    issue: 329
    pr: 430
    edits:
      - test: tests/test_overlay_heading_source.py::test_a_section_record_does_not_take_its_files_ownership
        why: "now passes the Index alone to assemble_glossary, with no root or configuration beside it (index-carries-config-cited); assertions unchanged"
  apply-thin:
    requires: [init-family-globs, init-no-invented-inventory, commands-family, catalog-jsonpath]
    branch: step-apply-thin
    base: init-apply
    checks:
      - tests/test_apply_ubiq_skill.py::test_apply_ubiq_runs_init_and_restates_no_starter_config
      - tests/test_apply_ubiq_skill.py::test_apply_ubiq_catalog_example_reads_a_real_plugin_manifest
      - tests/test_apply_ubiq_skill.py::test_apply_ubiq_offers_unlinked_mentions_only_to_owners_who_want_prose_links
    issue: 330
    pr: 430
  fold-upgrade:
    requires: []
    issue: 316
    branch: fold-upgrade
    base: main
    pr: 342
    checks: [tests/test_skill_install.py::test_upgrade_ubiq_is_folded_into_maintain_ubiq]
  skill-references:
    requires: [apply-thin, fold-upgrade]
    branch: step-skill-references
    base: init-apply
    checks:
      - tests/test_skill_references.py::test_unlinked_mention_triage_lives_once_in_references
      - tests/test_skill_references.py::test_diagnostic_fixes_live_once_in_references
      - tests/test_skill_references.py::test_domain_context_rule_lives_once_in_references
    issue: 332
    pr: 430
  trial-rerun:
    requires: [skill-references, delimiter-default-ns, double-colon-split]
    branch: step-trial-rerun
    base: init-apply
    checks:
      - tests/test_trial_layouts.py::test_first_init_and_check_scan_every_skill_and_command
      - tests/test_regressions.py::test_a_qualified_ref_under_two_delimiters_counts_once
      - tests/test_trial_layouts.py::test_a_name_shared_by_a_skill_and_a_command_resolves_once_to_the_skill
      - tests/test_regressions.py::test_an_ordered_delimiter_ns_resolves_in_the_first_namespace_that_has_the_name
    issue: 333
    pr: 430
  unlinked-mention-false-positives:
    requires: []
    branch: step-unlinked-mention-false-positives
    base: init-apply
    checks:
      - tests/test_unlinked.py::test_path_tokens_are_not_mentions
      - tests/test_unlinked.py::test_html_code_is_not_a_mention
      - tests/test_unlinked.py::test_image_destinations_are_not_mentions
    issue: 334
    pr: 430
  path-term-names:
    requires: []
    branch: step-path-term-names
    base: init-apply
    checks:
      - tests/test_path_term_names.py::test_path_term_keeps_its_underscores_in_its_name
      - tests/test_path_term_names.py::test_path_term_matches_only_its_own_separators
    issue: 335
    pr: 430
  rejected-candidates:
    requires: []
    branch: step-rejected-candidates
    base: init-apply
    checks:
      - tests/test_candidates.py::test_rejected_names_are_not_proposed_again
    issue: 336
    pr: 430
  adoption-since-noise:
    requires: []
    branch: step-adoption-since-noise
    base: init-apply
    checks:
      - tests/test_adoption.py::test_since_ignores_features_whose_counts_alone_changed
      - tests/test_adoption.py::test_since_lists_a_feature_whose_configuration_changed
      - tests/test_adoption.py::test_since_lists_a_feature_whose_status_changed
      - tests/test_adoption.py::test_since_ignores_a_feature_whose_exemption_reason_alone_changed
    issue: 337
    pr: 430
  overlap-own-records:
    requires: []
    branch: step-overlap-own-records
    base: init-apply
    checks:
      - tests/test_graph.py::test_overlap_skips_tracked_records
      - tests/test_graph.py::test_overlap_skips_overlay_prose
    issue: 338
    pr: 430
  sync-check-pr-drift:
    issue: 344
    requires: []
    advances:
      - goal: work-tracking-goal
        criterion: AC6
    branch: sync-check-pr-drift
    base: main
    pr: 348
    checks:
      - tests/test_sync.py::test_check_baseline_fails_only_on_new_differences_that_a_sync_cannot_fix
      - tests/test_sync.py::test_pull_request_workflow_checks_base_code_and_previews_head_code
    edits:
      - test: tests/test_sync.py::test_pull_request_workflow_checks_base_code_and_previews_head_code
        why: "Decision 0040 moves the module this test reads into `ubiq.tracking`; only the import or path changed."
    review:
      by: Ltilak13
      note: 'The cited test now expects the check to label a difference the base has not applied as pending on the base, where it said already on the base (Refs #489). It still proves this step.'
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
  plan-missing-field-diagnostic:
    issue: 324
    branch: plan-missing-field-diagnostic
    pr: 341
    base: main
    requires: []
    checks:
      - tests/test_plan_records.py::test_plan_without_status_is_a_schema_diagnostic_not_a_crash
      - tests/test_plan_records.py::test_sync_names_the_file_and_missing_field_of_a_plan_without_status
---

# Plan: init and apply

This plan sequences the fixes found by running apply-ubiq and maintain-ubiq on the
five trending skills repositories of 2026-12-02: Claude-BugHunter, superpowers,
diagram-design, last30days-skill, and stitch-skills. The
[adoption in minutes goal](../../goals/quick-adoption-goal.md) owns the outcome (AC1,
AC2, and AC5). The trials are the repeated setup steps that the `starter` step of the
[no-code dogfood plan](../no-code-dogfood.md) (#111) asks for to scope an initializer.

Each step's pull request adds the tests that prove it to the step's `checks:` before
the work, as [track-work](../../../skills/track-work/SKILL.md) describes.

## What the trials found

`ubiq init` and apply-ubiq do the same work. The skill repeats the discovery and the
starter configuration, and every trial rewrote what `init` wrote:

- All five: `init` wrote one glossary rule and one `cover:` path per file (15 to 173
  lines), and its `docs:` named files that do not exist and left out the skill
  folders. The first check passed after scanning a fraction of each repository (264 of
  3,342 references in Claude-BugHunter).
- Four of five: catalogs read only string arrays, so no real plugin manifest could be
  one, and the `assets.json` that `init` writes counted as a use of every asset, so
  W001 never fired.
- Two of five: `init` wrote 135 and 173 script sidecars, most for library modules,
  and none of them did any work.

## What the rerun found

On 2026-12-06 the `trial-rerun` step ran `ubiq init` and then `ubiq check` on a
shallow clone of each repository, with no hand edits. The first numbers come from
the 2026-12-02 trials on ubiq 0.16.1, which did not count scanned files. Every
rerun scanned every skill and command file and reported no errors.

| Repository (rerun commit) | First check, 2026-12-02 | First check, rerun | Not scanned |
| --- | --- | --- | --- |
| Claude-BugHunter (`3174adf`) | 264 refs, 0 errors, 1 warning; E003 on `/web3-audit` after apply | 202 of 209 files, 3,187 refs, 0 errors, 27 warnings (26 W001, 1 W007) | 7 guides outside the guide list, such as `RELEASING.md` and `eval/` |
| superpowers (`22f0b46`) | 153 refs, 0 errors, 0 warnings | 101 of 113 files, 312 refs, 0 errors, 0 warnings | `.github/` templates, `CODE_OF_CONDUCT.md`, `.opencode/`, and `tests/` scenarios |
| diagram-design (`d493a68`) | 0 errors, 0 warnings, no refs into the skill's references | 116 of 125 files, 172 refs, 0 errors, 1 warning (W001) | 6 `prompts/*.md` command copies for Pi, and 3 other files |
| last30days-skill (`f9dadca`) | 0 errors, 0 warnings | 81 of 108 files, 597 refs, 0 errors, 0 warnings | 19 `changelog.d/` fragments, `mcp/`, `rust/`, and 5 other files |
| stitch-skills (`7a82e1b`) | 47 refs, 0 errors, 1 warning (W001) | 52 of 53 files, 84 refs, 0 errors, 0 warnings | `SECURITY.md` |

A skill and a command that share a name, such as BugHunter's `web3-audit`, no longer
give E003: `init` writes one `/` delimiter with `ns: [skill, command]`, so `/web3-audit`
refers to the skill once, as in
[Claude Code](https://code.claude.com/docs/en/skills#resolve-skills-that-share-a-name).
`/command:web3-audit` still names the command. Prose that is not a skill, a command, or a known guide is still
outside `docs:` until the owner adds it.

The `skill-references` step ran `ubiq overlap` on this repository before the move
(`6836c5a`) and after it (`6a52402`). Both runs gave the same clusters:

| Unit | Before | After |
| --- | --- | --- |
| paragraph | 1 cluster: the `python3 -m ubiq.cli` fallback in compose-ubiq, maintain-ubiq, and track-work | the same cluster |
| line | 3 clusters: that fallback, the validate-changes link in apply-ubiq, compose-ubiq, and maintain-ubiq, and the `ubiq overlap --json` step in compose-ubiq and maintain-ubiq | the same 3 clusters |

The clusters did not shrink because none of them was a rule that the step moved.
apply-ubiq and maintain-ubiq worded the unlinked-mention triage, the diagnostic
fixes, and the domain context rule differently, so `ubiq overlap` never joined them.
The step's cited tests, not the overlap report, prove that each rule now lives once.

## Decisions

Lucas decided these on 2026-12-02:

- `ubiq init` does every inference that a path can carry. apply-ubiq runs it, reviews
  its proposals, and makes the judgment calls: domain contexts, unlinked-mention
  exceptions, catalogs from real manifests, and CI. `INIT_CONFIG` is the only copy of
  the starter configuration.
- Two lifecycle skills: apply-ubiq adopts, and maintain-ubiq keeps the repository
  healthy. upgrade-ubiq folds into maintain-ubiq and is deleted, with no stub.
  compose-ubiq and track-work stay as task skills.
- A rule that both skills use lives once, in `skills/references/`.
- Coverage and schema setup are out of scope; apply-ubiq says that coverage needs
  schemas.
- A one-skill-to-many-harnesses "copy of" relation waits until catalogs read object
  arrays.
- Lucas decided on 2026-12-06: `ubiq check` reports E008 for a delimiter whose `ns`
  names no namespace in the glossary, and the message names the unknown value.
- Lucas decided on 2026-12-06: an unqualified `/x` shared by a skill and a command
  resolves once, in the harness's precedence order. Claude Code runs the skill
  ([skills docs](https://code.claude.com/docs/en/skills#resolve-skills-that-share-a-name)),
  so `init` writes `ns: [skill, command]`.
- Lucas decided on 2026-12-06: `ubiq overlap` skips the records `sync.records` selects
  and overlays, not ubiq's bundled skills installed elsewhere.

## Steps

- `delimiter-qualified-refs` (#304): `/ns:name` resolves within `ns`.
- `double-colon-split` (#305): `ns::name` stays one name.
- `init-family-globs`: one glob per family and source root, `docs:` roots that exist
  (including each family's Markdown), `historical:` only for files that exist, the `/`
  delimiter with `only_known: true` when skills or commands exist, and a "scanned N of
  M Markdown files" line from `init` and `check`.
- `init-no-invented-inventory`: `init` writes no `assets.json` and no script or hook
  sidecars. They stay as proposals in `discovery.json`.
- `term-from-stem`: a glossary rule option, `term_from: stem`, that names a record after
  its file.
- `commands-family`: `discover` and `init` add `commands/*.md` as a family with
  namespace `command`. `discover` stops filing `tests/` files as hooks, counts
  extensionless executables under `scripts/`, and adds `CONCEPTS.md` as a `docs:` root.
- `catalog-jsonpath`: a catalog's `items` takes a JSONPath such as `plugins[*].name`,
  following [decision 0005](../../decisions/0005-jsonpath-selection.md).
- `delimiter-default-ns`: a delimiter's `ns` names the namespace that an unqualified
  `/x` means, so a command and a skill with one name do not report E003.
- `overlay-heading-source`: an overlay `source:` can name a heading
  (`CONCEPTS.md#discovery`), so a section of an owned document can be a record.
- `apply-thin`: apply-ubiq becomes run `init`, review, decide, and add CI. It offers
  unlinked-mention warnings only when the owner wants links in their prose, and it
  states the counts the trials measured (38 to 1,731) instead of "hundreds".
- `fold-upgrade`: maintain-ubiq takes upgrade-ubiq's pin steps as its first step and
  ends by recommending features from `ubiq plan --next`, the `ubiq adoption`
  scorecard, and the paths `discover` found that no record covers. A retired name that
  appears only as invocation syntax becomes historical, not an alias. upgrade-ubiq is
  deleted.
- `skill-references`: compose-ubiq moves the rules that apply-ubiq and maintain-ubiq
  share into `skills/references/`, with `ubiq overlap` before and after as evidence.
- `trial-rerun`: fixtures shaped like the five trial layouts reach a first `init` and
  `check` that scan every skill and command with no hand edits, and the five trials
  run again.
- `unlinked-mention-false-positives`: W002 skips path tokens, HTML `<code>`, and image
  link destinations.
- `path-term-names`: a term named after a path keeps its underscores.
- `rejected-candidates`: `ubiq candidates` stops proposing a name that the owner
  rejected.
- `adoption-since-noise`: `ubiq adoption --since` lists only features whose status
  changed, including configuration changes such as turning on W002.
- `overlap-own-records`: `ubiq overlap` does not cluster ubiq's own templated records
  and overlays.
- `sync-check-pr-drift` (#348): the pull request `sync-check` runs the sync dry run on the
  base and on the pull request's head, and compares the two. It fails only on drift
  that the head adds and `--apply` cannot fix, because the rest is pending on merge.
  It reports drift that the head removes as fixed by the pull request, and drift in
  both as already on `main`, without failing. So drift on `main` does not turn every
  open pull request red, and a fix can pass its own check. It covers the case that opened
  work-tracking AC6: on 2026-12-01 the sync check on #267 failed on the issues for
  criteria that #270 had just added. The check compares the merge commit with its base, so
  a `create` that the apply run on `main` has not reached no longer fails a pull request,
  and the check passes once that run creates the issue. Step `sync-check-pending` of
  the [frontmatter-tracking plan](frontmatter-tracking.md) addressed the two parts that remained.
- `plan-missing-field-diagnostic`: a plan without a required field, such as `status`,
  gets a diagnostic from `ubiq check` instead of a `SyncError` traceback.

## Step map

<details>
<summary>Dependency diagram</summary>

Arrows point from prerequisites to the steps they unlock. The links below the
diagram open the tracked steps and prerequisite plans. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=c18fdfdbe8a6 -->
```mermaid
flowchart LR
  accTitle: Which init-apply steps wait on which?
  accDescr {
    init-apply has 20 steps.
    No prerequisites: adoption-since-noise, catalog-jsonpath, delimiter-qualified-refs, double-colon-split, fold-upgrade, init-family-globs, init-no-invented-inventory, overlap-own-records, overlay-heading-source, path-term-names, plan-missing-field-diagnostic, rejected-candidates, sync-check-pr-drift, term-from-stem and unlinked-mention-false-positives.
    apply-thin waits on catalog-jsonpath, commands-family, init-family-globs and init-no-invented-inventory.
    commands-family waits on term-from-stem.
    delimiter-default-ns waits on delimiter-qualified-refs.
    skill-references waits on apply-thin and fold-upgrade.
    trial-rerun waits on delimiter-default-ns, double-colon-split and skill-references.
    Nothing waits on adoption-since-noise, overlap-own-records, overlay-heading-source, path-term-names, plan-missing-field-diagnostic, rejected-candidates, sync-check-pr-drift, trial-rerun and unlinked-mention-false-positives.
    Implemented by pull requests: adoption-since-noise (#430), apply-thin (#430), catalog-jsonpath (#346), commands-family (#430), delimiter-default-ns (#430), delimiter-qualified-refs (#304), double-colon-split (#305), fold-upgrade (#342), init-family-globs (#309), init-no-invented-inventory (#430), overlap-own-records (#430), overlay-heading-source (#430), path-term-names (#430), plan-missing-field-diagnostic (#341), rejected-candidates (#430), skill-references (#430), sync-check-pr-drift (#348), term-from-stem (#308), trial-rerun (#430) and unlinked-mention-false-positives (#430).
  }
  step_1["adoption-since-noise (#35;337)"]
  step_2["apply-thin (#35;330)"]
  step_3["catalog-jsonpath (#35;312)"]
  step_4["commands-family (#35;326)"]
  step_5["delimiter-default-ns (#35;328)"]
  step_6["delimiter-qualified-refs"]
  step_7["double-colon-split"]
  step_8["fold-upgrade (#35;316)"]
  step_9["init-family-globs"]
  step_10["init-no-invented-inventory (#35;325)"]
  step_11["overlap-own-records (#35;338)"]
  step_12["overlay-heading-source (#35;329)"]
  step_13["path-term-names (#35;335)"]
  step_14["plan-missing-field-diagnostic (#35;324)"]
  step_15["rejected-candidates (#35;336)"]
  step_16["skill-references (#35;332)"]
  step_17["sync-check-pr-drift (#35;344)"]
  step_18["term-from-stem"]
  step_19["trial-rerun (#35;333)"]
  step_20["unlinked-mention-false-positives (#35;334)"]
  pr_430["Pull request #35;430"]
  pr_346["Pull request #35;346"]
  pr_304["Pull request #35;304"]
  pr_305["Pull request #35;305"]
  pr_342["Pull request #35;342"]
  pr_309["Pull request #35;309"]
  pr_341["Pull request #35;341"]
  pr_348["Pull request #35;348"]
  pr_308["Pull request #35;308"]
  step_3 --> step_2
  step_4 --> step_2
  step_9 --> step_2
  step_10 --> step_2
  step_18 --> step_4
  step_6 --> step_5
  step_2 --> step_16
  step_8 --> step_16
  step_5 --> step_19
  step_7 --> step_19
  step_16 --> step_19
  step_1 -->|implemented by| pr_430
  step_2 -->|implemented by| pr_430
  step_3 -->|implemented by| pr_346
  step_4 -->|implemented by| pr_430
  step_5 -->|implemented by| pr_430
  step_6 -->|implemented by| pr_304
  step_7 -->|implemented by| pr_305
  step_8 -->|implemented by| pr_342
  step_9 -->|implemented by| pr_309
  step_10 -->|implemented by| pr_430
  step_11 -->|implemented by| pr_430
  step_12 -->|implemented by| pr_430
  step_13 -->|implemented by| pr_430
  step_14 -->|implemented by| pr_341
  step_15 -->|implemented by| pr_430
  step_16 -->|implemented by| pr_430
  step_17 -->|implemented by| pr_348
  step_18 -->|implemented by| pr_308
  step_19 -->|implemented by| pr_430
  step_20 -->|implemented by| pr_430
  click step_1 "https://github.com/Ltilak13/ubiq/issues/337"
  click step_2 "https://github.com/Ltilak13/ubiq/issues/330"
  click step_3 "https://github.com/Ltilak13/ubiq/issues/312"
  click step_4 "https://github.com/Ltilak13/ubiq/issues/326"
  click step_5 "https://github.com/Ltilak13/ubiq/issues/328"
  click step_8 "https://github.com/Ltilak13/ubiq/issues/316"
  click step_10 "https://github.com/Ltilak13/ubiq/issues/325"
  click step_11 "https://github.com/Ltilak13/ubiq/issues/338"
  click step_12 "https://github.com/Ltilak13/ubiq/issues/329"
  click step_13 "https://github.com/Ltilak13/ubiq/issues/335"
  click step_14 "https://github.com/Ltilak13/ubiq/issues/324"
  click step_15 "https://github.com/Ltilak13/ubiq/issues/336"
  click step_16 "https://github.com/Ltilak13/ubiq/issues/332"
  click step_17 "https://github.com/Ltilak13/ubiq/issues/344"
  click step_19 "https://github.com/Ltilak13/ubiq/issues/333"
  click step_20 "https://github.com/Ltilak13/ubiq/issues/334"
  click pr_430 "https://github.com/Ltilak13/ubiq/pull/430"
  click pr_346 "https://github.com/Ltilak13/ubiq/pull/346"
  click pr_304 "https://github.com/Ltilak13/ubiq/pull/304"
  click pr_305 "https://github.com/Ltilak13/ubiq/pull/305"
  click pr_342 "https://github.com/Ltilak13/ubiq/pull/342"
  click pr_309 "https://github.com/Ltilak13/ubiq/pull/309"
  click pr_341 "https://github.com/Ltilak13/ubiq/pull/341"
  click pr_348 "https://github.com/Ltilak13/ubiq/pull/348"
  click pr_308 "https://github.com/Ltilak13/ubiq/pull/308"
```

**Open the records**

- [adoption-since-noise (#337)](https://github.com/Ltilak13/ubiq/issues/337)
- [apply-thin (#330)](https://github.com/Ltilak13/ubiq/issues/330)
- [catalog-jsonpath (#312)](https://github.com/Ltilak13/ubiq/issues/312)
- [commands-family (#326)](https://github.com/Ltilak13/ubiq/issues/326)
- [delimiter-default-ns (#328)](https://github.com/Ltilak13/ubiq/issues/328)
- [fold-upgrade (#316)](https://github.com/Ltilak13/ubiq/issues/316)
- [init-no-invented-inventory (#325)](https://github.com/Ltilak13/ubiq/issues/325)
- [overlap-own-records (#338)](https://github.com/Ltilak13/ubiq/issues/338)
- [overlay-heading-source (#329)](https://github.com/Ltilak13/ubiq/issues/329)
- [path-term-names (#335)](https://github.com/Ltilak13/ubiq/issues/335)
- [plan-missing-field-diagnostic (#324)](https://github.com/Ltilak13/ubiq/issues/324)
- [rejected-candidates (#336)](https://github.com/Ltilak13/ubiq/issues/336)
- [skill-references (#332)](https://github.com/Ltilak13/ubiq/issues/332)
- [sync-check-pr-drift (#344)](https://github.com/Ltilak13/ubiq/issues/344)
- [trial-rerun (#333)](https://github.com/Ltilak13/ubiq/issues/333)
- [unlinked-mention-false-positives (#334)](https://github.com/Ltilak13/ubiq/issues/334)
- [Pull request #430](https://github.com/Ltilak13/ubiq/pull/430)
- [Pull request #346](https://github.com/Ltilak13/ubiq/pull/346)
- [Pull request #304](https://github.com/Ltilak13/ubiq/pull/304)
- [Pull request #305](https://github.com/Ltilak13/ubiq/pull/305)
- [Pull request #342](https://github.com/Ltilak13/ubiq/pull/342)
- [Pull request #309](https://github.com/Ltilak13/ubiq/pull/309)
- [Pull request #341](https://github.com/Ltilak13/ubiq/pull/341)
- [Pull request #348](https://github.com/Ltilak13/ubiq/pull/348)
- [Pull request #308](https://github.com/Ltilak13/ubiq/pull/308)
<!-- /ubiq:map -->

</details>
