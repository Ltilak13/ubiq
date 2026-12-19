---
name: no-code-spec-views
status: active
issue: 64
steps:
  check-authored-diagrams:
    issue: 128
    requires: []
    checks:
      - tests/test_authored_mermaid.py::test_supported_diagrams_resolve_labels_and_arrows
      - tests/test_authored_mermaid.py::test_wrong_direction_and_unknown_record_have_source_lines
      - tests/test_authored_mermaid.py::test_complete_reports_missing_typed_edge_between_visible_records
    pr: 384
  generate-record-diagrams:
    issue: 129
    requires: []
    branch: step-generate-record-diagrams
    base: mermaid-finish
    checks:
      - tests/test_state_diagram.py::test_sample_record_renders_deterministic_state_diagram
      - tests/test_state_diagram.py::test_undeclared_state_is_reported_at_its_transition
      - tests/test_state_diagram.py::test_marked_state_diagram_drift_names_diagram_state
      - tests/test_state_diagram.py::test_the_state_machine_schema_catches_a_malformed_transition
    pr: 445
  generate-schema-diagrams:
    issue: 130
    requires: []
    checks:
      - tests/test_schema_diagram.py::test_bound_types_fields_and_associations
      - tests/test_schema_diagram.py::test_marked_schema_drift_names_diagram_schema
    pr: 385
  diagnostic-table:
    issue: 144
    priority: P3
    requires: []
    branch: claude/pensive-davinci-6qfx60-diagnostic-table
    base: claude/pensive-davinci-6qfx60-schema-field-tables
    checks:
      - tests/test_diagnostic_table.py::test_every_emitted_code_is_registered_and_every_registered_code_is_emitted
      - tests/test_diagnostic_table.py::test_every_code_a_feature_lists_is_registered_and_every_code_has_an_owner
      - tests/test_diagnostic_table.py::test_the_spec_table_is_the_registry
      - tests/test_diagnostic_table.py::test_check_help_lists_every_code
    pr: 710
  check-authored-tables:
    requires: []
    branch: claude/pensive-davinci-6qfx60-check-authored-tables
    base: claude/pensive-davinci-6qfx60-fact-homes-table
    checks:
      - tests/test_checked_tables.py::test_rows_resolve_records_field_values_and_edges
      - tests/test_checked_tables.py::test_a_wrong_value_a_missing_edge_and_an_unknown_record_point_at_their_rows
      - tests/test_checked_tables.py::test_complete_reports_a_recorded_edge_that_the_row_omits
      - tests/test_checked_tables.py::test_an_unreadable_table_is_reported_and_a_fenced_marker_is_an_example
    pr: 694
  agents-routes-table:
    requires: [check-authored-tables]
    branch: claude/pensive-davinci-6qfx60-agents-routes-table
    base: claude/pensive-davinci-6qfx60-diagnostic-table
    checks:
      - tests/test_checked_tables.py::test_a_fixed_source_rows_resolve_and_ignore_links_to_non_records
      - tests/test_checked_tables.py::test_a_fixed_source_row_with_an_edge_the_record_lacks_is_reported_at_the_row
      - tests/test_checked_tables.py::test_a_fixed_source_complete_reports_a_missing_target_at_the_marker
      - tests/test_checked_tables.py::test_a_source_with_a_record_or_without_one_is_an_unreadable_table
      - tests/test_agents_routes_table.py::test_the_agents_table_is_marked_and_current
      - tests/test_agents_routes_table.py::test_a_route_the_table_lacks_and_a_row_the_frontmatter_lacks_are_reported
    pr: 711
  sync-action-table:
    requires: []
    branch: claude/pensive-davinci-6qfx60-sync-action-table
    base: claude/pensive-davinci-6qfx60-structure-types-decision
    checks:
      - tests/test_sync_action_table.py::test_every_emitted_action_has_a_class
      - tests/test_sync_action_table.py::test_table_rows_are_the_actions_of_the_code
      - tests/test_sync_action_table.py::test_table_classes_are_the_classes_of_the_code
      - tests/test_sync_action_table.py::test_the_drift_check_reads_the_classes
    pr: 698
  schema-field-tables:
    requires: []
    branch: claude/pensive-davinci-6qfx60-schema-field-tables
    base: claude/pensive-davinci-6qfx60-sync-action-table
    checks:
      - tests/test_schema_table_blocks.py::test_the_block_holds_the_field_table_of_the_one_schema_it_names
      - tests/test_schema_table_blocks.py::test_a_stale_block_is_reported_at_its_marker_and_maps_write_repairs_it
      - tests/test_schema_table_blocks.py::test_a_marker_in_a_fenced_block_is_an_example
      - tests/test_schema_table_blocks.py::test_the_decisions_readme_holds_the_current_decision_field_table
      - tests/test_schema_table_blocks.py::test_every_decision_field_says_what_it_means
    pr: 700
  goals-index:
    requires: []
    branch: claude/pensive-davinci-6qfx60-goals-index
    base: claude/pensive-davinci-6qfx60-agents-routes-table
    checks:
      - tests/test_goal_index.py::test_the_list_renders_each_goal_from_its_record
      - tests/test_goal_index.py::test_a_goal_without_a_heading_is_titled_by_its_name
      - tests/test_goal_index.py::test_a_stale_list_is_reported_and_maps_write_repairs_it
      - tests/test_goal_index.py::test_a_summary_edit_makes_the_list_stale
      - tests/test_goal_index.py::test_without_goal_records_nothing_is_generated_or_reported
      - tests/test_goal_index.py::test_a_readme_without_markers_opts_out
      - tests/test_goal_index.py::test_this_repositorys_goals_readme_is_current
      - tests/test_goal_index.py::test_every_goal_has_a_summary_and_the_goal_schema_requires_it
    pr: 712
  structure-types-decision:
    requires: []
    branch: claude/pensive-davinci-6qfx60-structure-types-decision
    base: claude/pensive-davinci-6qfx60-check-authored-tables
    pr: 696
  check-ordered-lists:
    requires: [structure-types-decision]
    branch: claude/pensive-davinci-6qfx60-check-ordered-lists
    base: dq/decision-pull-lookup
    checks:
      - tests/test_checked_lists.py::test_items_resolve_by_link_code_emphasis_or_text_and_a_requirement_comes_first
      - tests/test_checked_lists.py::test_an_item_that_comes_before_what_it_requires_is_reported_at_its_line
      - tests/test_checked_lists.py::test_a_path_through_a_record_the_list_omits_still_counts
      - tests/test_checked_lists.py::test_complete_reports_a_record_that_the_list_omits_at_the_marker
      - tests/test_checked_lists.py::test_items_may_name_the_entries_of_a_mapping_in_the_host_file
      - tests/test_checked_lists.py::test_an_unreadable_list_is_reported_and_a_fenced_marker_is_an_example
      - tests/test_checked_lists.py::test_the_fewer_commands_plan_lists_its_steps_in_dependency_order
      - tests/test_checked_lists.py::test_a_step_listed_before_what_it_requires_or_the_last_step_left_out_is_reported
    edits:
      - test: tests/test_checked_lists.py::test_the_fewer_commands_plan_lists_its_steps_in_dependency_order
        why: "the plan moved to docs/plans/done (done-plans-aside), so the test reads the new path; assertions unchanged"
      - test: tests/test_checked_lists.py::test_a_step_listed_before_what_it_requires_or_the_last_step_left_out_is_reported
        why: "the plan moved to docs/plans/done (done-plans-aside), so the test reads the new path; assertions unchanged"
    pr: 719
  check-task-lists:
    requires: [structure-types-decision]
    branch: claude/pensive-davinci-6qfx60-check-task-lists
    base: claude/pensive-davinci-6qfx60-check-ordered-lists
    checks:
      - tests/test_checked_task_lists.py::test_a_box_that_agrees_with_its_record_passes_whatever_the_item_marker
      - tests/test_checked_task_lists.py::test_a_box_that_disagrees_with_its_record_is_reported_at_its_line
      - tests/test_checked_task_lists.py::test_without_done_a_box_asks_only_that_the_field_is_set
      - tests/test_checked_task_lists.py::test_items_may_name_the_entries_of_a_mapping_in_the_host_file
      - tests/test_checked_task_lists.py::test_an_unreadable_task_list_is_reported_and_a_fenced_marker_is_an_example
      - tests/test_checked_task_lists.py::test_the_structure_types_steps_are_a_marked_task_list_that_is_current
      - tests/test_checked_task_lists.py::test_a_box_that_the_step_contradicts_is_reported
    pr: 720
  check-outlines:
    requires: [structure-types-decision]
    branch: claude/pensive-davinci-6qfx60-check-outlines
    base: claude/pensive-davinci-6qfx60-check-task-lists
    checks:
      - tests/test_checked_outlines.py::test_a_document_with_the_sections_in_order_passes_and_other_sections_may_stand_between
      - tests/test_checked_outlines.py::test_a_missing_section_is_reported_at_the_document_and_a_misordered_one_at_its_heading
      - tests/test_checked_outlines.py::test_level_selects_the_headings_and_fenced_or_other_headings_are_not_sections
      - tests/test_checked_outlines.py::test_an_unreadable_outline_marker_is_reported_at_the_marker_and_a_fenced_one_is_an_example
      - tests/test_checked_outlines.py::test_the_goals_readme_requires_the_sections_of_every_goal_and_they_are_current
      - tests/test_checked_outlines.py::test_a_goal_that_lacks_or_misorders_a_section_is_reported_at_the_goal
    pr: 725
  check-footnotes:
    requires: [structure-types-decision]
    branch: claude/pensive-davinci-6qfx60-check-footnotes
    base: claude/pensive-davinci-6qfx60-check-outlines
    status: done
    review:
      by: Ltilak13
      note: The step ends with the footnote left unread, as decision 0027 allows. A footnote's link is read as any link, and a dangling footnote is Markdown linter hygiene, not a fact about a record.
      at: bc9a2ac5b42dae6698003c8f19db6431c41005c2
      date: 2026-12-14
      untestable: Whether a check of footnotes is worth a diagnostic code is a judgment about scope; no executable test can decide it.
    pr: 737
  check-callouts:
    requires: [structure-types-decision]
    branch: claude/pensive-davinci-6qfx60-check-callouts
    base: claude/pensive-davinci-6qfx60-check-footnotes
    status: done
    review:
      by: Ltilak13
      note: The step ends with the callout left unread, as decision 0027 allows. A callout's links are read as any link, and what it asserts about a record is prose that no standing rule maps to a record state.
      at: 19fb4f96b1e5b98f0142c33ae392907989707f70
      date: 2026-12-14
      untestable: Whether a check of callouts is worth a diagnostic code is a judgment about scope; no executable test can decide it.
    pr: 738
  runtime-support-matrix:
    issue: 153
    requires: []
    pr: 164
    checks:
      - tests/test_support.py::test_this_repository_has_no_support_drift
      - tests/test_support.py::test_no_matching_records_is_drift_not_a_pass
      - tests/test_support.py::test_ubiq_check_reports_drift_as_e013
    edits:
      - test: tests/test_support.py::test_this_repository_has_no_support_drift
        why: "now passes the Index alone to check_support, with no root or configuration beside it (index-carries-config-cited); assertions unchanged"
  release-quick-start:
    issue: 216
    requires: []
    pr: 232
    checks:
      - tests/test_release_version.py::test_release_docs_reject_stale_pin
      - tests/test_release_version.py::test_release_docs_reject_unreleased_claims
      - tests/test_release_version.py::test_repository_docs_match_the_package_version
      - tests/test_release_version.py::test_the_documented_relationship_query_resolves_to_the_acceptance_record
  diagram-accessibility:
    issue: 224
    requires: []
    pr: 254
    checks:
      - tests/test_mermaid_accessibility.py::test_repository_mermaid_blocks_have_accessible_title_and_description
      - tests/test_mermaid.py::test_title_names_callers_and_empty_selection_says_so
      - tests/test_dogfood_diagrams.py::test_accessibility_text_cannot_break_out_of_its_block
  required-maps:
    requires: []
    pr: 478
    checks:
      - tests/test_dogfood_diagrams.py::test_a_required_preset_reports_a_view_without_a_block_as_missing
      - tests/test_dogfood_diagrams.py::test_without_required_a_view_without_a_block_stays_prospective
      - tests/test_dogfood_diagrams.py::test_a_required_setting_that_is_not_a_boolean_is_e008
  table-keys:
    requires: []
    branch: claude/table-keys
    base: claude/table-keys-decision
    checks:
      - tests/test_table_keys.py::test_a_repeated_first_column_is_reported_at_the_later_row
      - tests/test_table_keys.py::test_a_declared_key_of_several_columns_allows_a_repeated_first_column
      - tests/test_table_keys.py::test_generated_blocks_pairs_and_the_support_table_use_their_own_key
      - tests/test_table_keys.py::test_lists_unmarked_tables_fenced_markers_and_unclosed_blocks_are_not_checked
      - tests/test_table_keys.py::test_check_reports_w028_in_a_repository
      - tests/test_table_keys.py::test_no_marked_table_in_this_repository_repeats_a_key
    pr: 768
  proved-task-lists:
    requires: [table-keys]
    branch: claude/proved-task-lists
    base: claude/stack-ci-fix
    checks:
      - tests/test_checked_task_lists.py::test_done_proved_checks_a_box_against_the_cited_tests_in_the_results
      - tests/test_checked_task_lists.py::test_without_results_a_proved_box_is_not_decided_but_its_item_must_resolve
      - tests/test_checked_task_lists.py::test_done_proved_takes_no_field_and_no_other_value
    pr: 770
---

# Checked views of repository facts

The [no-code-spec-goal](../goals/no-code-spec-goal.md) calls for each fact to have one home.
The diagram work checks or generates Mermaid from record and schema data.
The diagnostic table and runtime support matrix apply the same rule to
Ubiq's specification, release metadata, and CI.

The release quick start should install the tagged version and describe the queries
that version supports. Exercise the documented inventory relationship query with
the tagged package to catch drift between the README, query guide, and example.

Mermaid diagrams carry `accTitle` and `accDescr`, as the
[fact homes policy](../policies/fact-homes.md) asks. The generators emit them and a check
fails a block that lacks either (#224).

A map preset can set `required: true`, so `ubiq check` reports W016 when a view it
selects has no map. This repository requires both of its presets, as the
[map coverage decision](../decisions/0020-record-map-coverage.md) asks.

## Checked tables

Generated tables, such as the decision and plan lists, fail `ubiq check` when they are
stale. Hand-written tables are not checked, and several restate facts that have a home
elsewhere. These steps give each such table a check or replace it with a generated view.
`check-authored-tables`, `sync-action-table`, `schema-field-tables`, `diagnostic-table`, `agents-routes-table` and `goals-index` are built. None of the others has started; each
cites the tests that prove it in the pull request that starts it.

- `diagnostic-table`: the diagnostic codes were a hand-aligned docstring in `check.py`, a hand-written
  list in [spec.md](../spec.md#diagnostics), and a test that parsed the docstring with a regex.
  `CODES` in [codes.py](../../src/ubiq/codes.py) now holds each code, its name, and its meaning once;
  the severity is the default that the code's letter gives. `ubiq check --help` prints the list from
  it, and a `<!-- ubiq:reference view=diagnostics -->` block in the spec is the table, rewritten by
  `ubiq maps --write` and reported stale as W021. The spec keeps its entries below the table, since
  they give detail that the table's one line does not. A test fails when the code emits a code that
  `CODES` omits, when an entry is never emitted, or when a feature record lists a code that is not
  there or no feature lists it. The small Code | Meaning tables in the skills are not pinned.
- `check-authored-tables`: a hand-written Markdown table opts in to checking between
  `<!-- ubiq:check -->` markers, the table form of the `%% ubiq:check` line that
  [authored diagrams](../spec.md#checking-authored-diagrams) use. `ubiq check` reads each row as
  a claim about one record, its field values or the records its edges lead to, and reports
  W023 at a row that the records do not support ([checked tables](../spec.md#checked-tables)).
  The [checked-tables](../../src/ubiq/features/checked-tables.md) feature record owns the marker.
  A row names its record in a column. A table whose rows are all edges of one record names it
  once instead, with `source=self` or `source=NAME` (step `agents-routes-table`).
- `agents-routes-table`: the "When you | Read first" table in [AGENTS.md](../../AGENTS.md)
  routes each kind of change to the reference that owns it, but the file's `uses:` named only
  some of those references. The table is now marked `source=self`, with `Read first` as
  `routes` edges and `complete=true`, so `ubiq check` reports W023 for a linked record that
  AGENTS.md does not route to and for a routed record that no row links. Four of the twelve
  rows link a record (adding work, the goal evidence policy, maintain-ubiq and the cloud
  stacks reference); the others link rule files, sections and documents that are not records, which
  the check ignores and the link check still covers. AGENTS.md routes to those four in a new
  `routes:` field, and keeps the fact homes policy, which prose links but no row does, in
  `uses:`. W005 only asks that a linked record have some edge, so the table adds the edge's
  kind and the completeness of the list.
- `sync-action-table`: the Action table in [github-sync.md](../github-sync.md#how-it-plans) had
  each action's class (drift, a note, or only reported) in its cell prose, and the paragraph below
  it said so again. The table now has a `Counts as` column, and `ACTIONS` in
  [sync.py](../../src/ubiq/tracking/sync.py) holds the class that the drift check reads. A test fails when
  the table and `ACTIONS` disagree, or when the code builds an action that `ACTIONS` omits.
- `schema-field-tables`: the Field | Meaning table in
  [the decisions README](../decisions/README.md) restated
  [decision.yaml](../../.ubiq/schemas/decision.yaml). A `<!-- ubiq:schema-table schema=LOCATION -->`
  block now holds one schema's table, the form that `ubiq diagram schema --format table` prints, as plan
  [simplification](done/simplification.md) suggests for its `schema-table` step. `ubiq maps --write` rewrites
  it and `ubiq check` reports W021 when it is stale ([spec](../spec.md#schema-class-diagrams)). The
  README's table is that block, and each field's meaning is its `description` in the schema. Other
  schemas' tables are not converted.
- `goals-index`: the Goal | Owns table in [the goals README](../goals/README.md) was written by
  hand, while the decision and plan lists are generated. Each goal now has a required `summary`
  in its frontmatter, the phrase the table held, and `.ubiq/schemas/goal.yaml` requires it. A
  `<!-- ubiq-goals:start -->` block in the README is the list, a Goal | Status | Owns table
  that `ubiq maps --write` rewrites and `ubiq check` reports as E009 when it is stale, as for the
  plan list ([spec](../spec.md#decision-records)). A link's text is the goal's first heading
  without its `Goal:` prefix, so two titles changed: "Proven self-adoption" and "Work tracking
  from frontmatter". The rows are in path order, where the hand-written table had no order that
  any prose relied on. Without goal records, or in a README without the markers, nothing is
  generated.
- `table-keys`: the spec's diagnostics table from `diagnostic-table` had two `W021` rows, and only
  a test on the registry kept a third one out. [Decision 0029](../decisions/0029-table-keys.md)
  gives every generated or checked table a key, the first column unless a checked table's `key=`
  or the generating code names others, and `ubiq check` reports a row that repeats one as W028
  ([spec](../spec.md#table-keys)). Tables outside any marker are not checked.
- `proved-task-lists`: a checked task list could claim only frontmatter values, so a box could say
  that a step has a pull request but not that its tests pass. `done=proved` makes a box claim that
  every test the item cites passed, and `ubiq check --results FILE` decides it
  ([spec](../spec.md#checked-task-lists)). Without results the boxes are not decided.

## Structure types

Tables and diagrams are two of the Markdown structures that can hold data. Step
`structure-types-decision` proposes [decision 0027](../decisions/0027-markdown-structure-types.md),
which lists every structure and fixes the rule that an authored one is checked by. The five
steps below each add one structure under that rule, and each waits on the decision. Every
authored structure uses the one `<!-- ubiq:check -->` marker, and its `as=` attribute names the
structure, with `as=table` the default for a marker without it. A box below is checked when its
step has a pull request, and `ubiq check` reports a box that says otherwise
([checked task lists](../spec.md#checked-task-lists)). Each step that builds a check cites the
tests that prove it in the pull request that starts it. Three steps built a check, for ordered
lists, task lists and outlines, and the steps for footnotes and callouts ended with the structure
left unread.

<!-- ubiq:check as=tasks within=steps field=pr -->
- [x] `check-ordered-lists`
- [x] `check-task-lists`
- [x] `check-outlines`
- [x] `check-footnotes`
- [x] `check-callouts`
<!-- /ubiq:check -->

- `check-ordered-lists`: a marked ordered list is a sequence of records. Each item names one
  record, and `ubiq check` reports W025 at an item that names no single record, at an item that
  comes before a record that a path of the `edge=` kind leads to from it, and at a record that a
  `complete=true` list omits from the set that `of=` states
  ([checked lists](../spec.md#checked-lists)). Plan steps are keys of one record, not records, so
  `within=steps` makes the items name the steps of the plan that holds the list and reads each
  step's `requires`. The [fewer-commands plan](done/fewer-commands.md#steps) marks its list of steps
  this way. The [checked-lists](../../src/ubiq/features/checked-lists.md) feature record owns the
  structure, and [authored.py](../../src/ubiq/checked/authored.py) holds what it shares with checked tables.
- `check-task-lists`: a marked task list states whether each record is done. Each item names one
  record, or with `within=steps` one step of the plan that holds the list, and its box claims that
  a field of it is set, or holds one of the `done=` values. `ubiq check` reports W026 at a checked
  box on a record that is not done and at an empty box on one that is, and at an item that names
  no single record or has no box ([checked task lists](../spec.md#checked-task-lists)). The
  plan first proposed comparing a box with `status`, but a plan step's state is mostly its proof, which a
  run of the tests decides and the frontmatter does not hold, so the check reads one field and
  asks nothing of results. This plan marks the list of its five structure steps with
  `field=pr`: a step is built when it has a pull request. The
  [checked-task-lists](../../src/ubiq/features/checked-task-lists.md) feature record owns the
  structure.
- `check-outlines`: a marker states which sections the documents it selects have, in order.
  `ubiq check` reports W027 at a document that lacks a section, and at the heading of a section
  that comes after one it should precede ([checked outlines](../spec.md#checked-outlines)). The
  plan first proposed headings that name records, but no document here has headings that name
  records, and 12 of the 13 goals share two sections that nothing checked. The marker sits in the
  [goals README](../goals/README.md#assessment-and-evidence), which states the rule, and selects the
  goals with `files=`. A schema declaration of the sections would give the same check without a
  marker, but decision 0027 has an authored structure opt in with one, and a schema key would be a
  second mechanism for the same rule. The self-adoption goal gained the two headings that the rule
  asks for. [Decision 0015](../decisions/0015-skill-procedures.md) lists a skill's steps by their
  headings; `sections=` reads those headings, but no overlay lists steps yet, so no skill is
  marked. The [checked-outlines](../../src/ubiq/features/checked-outlines.md) feature record owns
  the structure.
- `check-footnotes`: the structure stays unread, and this step ships no check. A footnote's claim
  is the sentence that carries it, and the evidence it cites is a link, which ubiq already reads
  like any other: a footnote definition that links a missing file is E002, and one that links a
  missing anchor is E013. The plan first proposed reporting a footnote whose link is not a test or
  record that the host record cites as proof, but a test is cited in `checks:`, which E020 already
  reads, and a record's proof does not need a second statement in prose. What no check reads is
  the footnote itself: a reference with no definition, or a definition that no reference uses,
  which GitHub shows as literal text. That is the hygiene of a Markdown linter and says nothing
  about a record, and no file here uses a footnote, so a code for it would have no use to be
  proved on. [Decision 0027](../decisions/0027-markdown-structure-types.md) allows this ending
  without a new decision, and its inventory keeps footnotes as not read. A person who wants the
  hygiene check can add the marker to this scheme later, with `as=footnotes`.
- `check-callouts`: the structure stays unread, and this step ships no check. A callout is a
  blockquote with a type (`> [!WARNING]`), and the records it names are links, which ubiq already
  reads like any other: a callout that links a missing file is E002, and one that links a missing
  anchor is E013. The plan first proposed reporting a callout whose record or field value the
  records do not support, but what a callout asserts about a record is prose, and the one
  mapping from a type to a state that the records could decide, such as a warning that must name
  a record that is superseded or rejected, would be a convention that nothing in this repository
  or in decision 0027 sets, and no file here uses a callout. The state of a record that a document
  must not cite is already a check for the one case that has a standing rule: W022 reports a
  `proposed` decision that a document cites as the rule, whatever the markup. What no check
  reads is the type itself, which GitHub renders as a plain quotation when it is misspelled; that
  is Markdown linter hygiene, as for footnotes. [Decision 0027](../decisions/0027-markdown-structure-types.md)
  allows this ending without a new decision, and its inventory keeps callouts as not read.

## Step map

<details>
<summary>Dependency diagram</summary>

Arrows point from prerequisites to the steps they unlock. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=b7bb38edd49f -->
```mermaid
flowchart LR
  accTitle: Which no-code-spec-views steps wait on which?
  accDescr {
    no-code-spec-views has 21 steps.
    No prerequisites: check-authored-diagrams, check-authored-tables, diagnostic-table, diagram-accessibility, generate-record-diagrams, generate-schema-diagrams, goals-index, release-quick-start, required-maps, runtime-support-matrix, schema-field-tables, structure-types-decision, sync-action-table and table-keys.
    agents-routes-table waits on check-authored-tables.
    check-callouts waits on structure-types-decision.
    check-footnotes waits on structure-types-decision.
    check-ordered-lists waits on structure-types-decision.
    check-outlines waits on structure-types-decision.
    check-task-lists waits on structure-types-decision.
    proved-task-lists waits on table-keys.
    Nothing waits on agents-routes-table, check-authored-diagrams, check-callouts, check-footnotes, check-ordered-lists, check-outlines, check-task-lists, diagnostic-table, diagram-accessibility, generate-record-diagrams, generate-schema-diagrams, goals-index, proved-task-lists, release-quick-start, required-maps, runtime-support-matrix, schema-field-tables and sync-action-table.
    Implemented by pull requests: agents-routes-table (#711), check-authored-diagrams (#384), check-authored-tables (#694), check-callouts (#738), check-footnotes (#737), check-ordered-lists (#719), check-outlines (#725), check-task-lists (#720), diagnostic-table (#710), diagram-accessibility (#254), generate-record-diagrams (#445), generate-schema-diagrams (#385), goals-index (#712), proved-task-lists (#770), release-quick-start (#232), required-maps (#478), runtime-support-matrix (#164), schema-field-tables (#700), structure-types-decision (#696), sync-action-table (#698) and table-keys (#768).
  }
  step_1["agents-routes-table"]
  step_2["check-authored-diagrams (#35;128)"]
  step_3["check-authored-tables"]
  step_4["check-callouts"]
  step_5["check-footnotes"]
  step_6["check-ordered-lists"]
  step_7["check-outlines"]
  step_8["check-task-lists"]
  step_9["diagnostic-table (#35;144)"]
  step_10["diagram-accessibility (#35;224)"]
  step_11["generate-record-diagrams (#35;129)"]
  step_12["generate-schema-diagrams (#35;130)"]
  step_13["goals-index"]
  step_14["proved-task-lists"]
  step_15["release-quick-start (#35;216)"]
  step_16["required-maps"]
  step_17["runtime-support-matrix (#35;153)"]
  step_18["schema-field-tables"]
  step_19["structure-types-decision"]
  step_20["sync-action-table"]
  step_21["table-keys"]
  pr_711["Pull request #35;711"]
  pr_384["Pull request #35;384"]
  pr_694["Pull request #35;694"]
  pr_738["Pull request #35;738"]
  pr_737["Pull request #35;737"]
  pr_719["Pull request #35;719"]
  pr_725["Pull request #35;725"]
  pr_720["Pull request #35;720"]
  pr_710["Pull request #35;710"]
  pr_254["Pull request #35;254"]
  pr_445["Pull request #35;445"]
  pr_385["Pull request #35;385"]
  pr_712["Pull request #35;712"]
  pr_770["Pull request #35;770"]
  pr_232["Pull request #35;232"]
  pr_478["Pull request #35;478"]
  pr_164["Pull request #35;164"]
  pr_700["Pull request #35;700"]
  pr_696["Pull request #35;696"]
  pr_698["Pull request #35;698"]
  pr_768["Pull request #35;768"]
  step_3 --> step_1
  step_19 --> step_4
  step_19 --> step_5
  step_19 --> step_6
  step_19 --> step_7
  step_19 --> step_8
  step_21 --> step_14
  step_1 -->|implemented by| pr_711
  step_2 -->|implemented by| pr_384
  step_3 -->|implemented by| pr_694
  step_4 -->|implemented by| pr_738
  step_5 -->|implemented by| pr_737
  step_6 -->|implemented by| pr_719
  step_7 -->|implemented by| pr_725
  step_8 -->|implemented by| pr_720
  step_9 -->|implemented by| pr_710
  step_10 -->|implemented by| pr_254
  step_11 -->|implemented by| pr_445
  step_12 -->|implemented by| pr_385
  step_13 -->|implemented by| pr_712
  step_14 -->|implemented by| pr_770
  step_15 -->|implemented by| pr_232
  step_16 -->|implemented by| pr_478
  step_17 -->|implemented by| pr_164
  step_18 -->|implemented by| pr_700
  step_19 -->|implemented by| pr_696
  step_20 -->|implemented by| pr_698
  step_21 -->|implemented by| pr_768
  click step_2 "https://github.com/Ltilak13/ubiq/issues/128"
  click step_9 "https://github.com/Ltilak13/ubiq/issues/144"
  click step_10 "https://github.com/Ltilak13/ubiq/issues/224"
  click step_11 "https://github.com/Ltilak13/ubiq/issues/129"
  click step_12 "https://github.com/Ltilak13/ubiq/issues/130"
  click step_15 "https://github.com/Ltilak13/ubiq/issues/216"
  click step_17 "https://github.com/Ltilak13/ubiq/issues/153"
  click pr_711 "https://github.com/Ltilak13/ubiq/pull/711"
  click pr_384 "https://github.com/Ltilak13/ubiq/pull/384"
  click pr_694 "https://github.com/Ltilak13/ubiq/pull/694"
  click pr_738 "https://github.com/Ltilak13/ubiq/pull/738"
  click pr_737 "https://github.com/Ltilak13/ubiq/pull/737"
  click pr_719 "https://github.com/Ltilak13/ubiq/pull/719"
  click pr_725 "https://github.com/Ltilak13/ubiq/pull/725"
  click pr_720 "https://github.com/Ltilak13/ubiq/pull/720"
  click pr_710 "https://github.com/Ltilak13/ubiq/pull/710"
  click pr_254 "https://github.com/Ltilak13/ubiq/pull/254"
  click pr_445 "https://github.com/Ltilak13/ubiq/pull/445"
  click pr_385 "https://github.com/Ltilak13/ubiq/pull/385"
  click pr_712 "https://github.com/Ltilak13/ubiq/pull/712"
  click pr_770 "https://github.com/Ltilak13/ubiq/pull/770"
  click pr_232 "https://github.com/Ltilak13/ubiq/pull/232"
  click pr_478 "https://github.com/Ltilak13/ubiq/pull/478"
  click pr_164 "https://github.com/Ltilak13/ubiq/pull/164"
  click pr_700 "https://github.com/Ltilak13/ubiq/pull/700"
  click pr_696 "https://github.com/Ltilak13/ubiq/pull/696"
  click pr_698 "https://github.com/Ltilak13/ubiq/pull/698"
  click pr_768 "https://github.com/Ltilak13/ubiq/pull/768"
```

**Open the records**

- [check-authored-diagrams (#128)](https://github.com/Ltilak13/ubiq/issues/128)
- [diagnostic-table (#144)](https://github.com/Ltilak13/ubiq/issues/144)
- [diagram-accessibility (#224)](https://github.com/Ltilak13/ubiq/issues/224)
- [generate-record-diagrams (#129)](https://github.com/Ltilak13/ubiq/issues/129)
- [generate-schema-diagrams (#130)](https://github.com/Ltilak13/ubiq/issues/130)
- [release-quick-start (#216)](https://github.com/Ltilak13/ubiq/issues/216)
- [runtime-support-matrix (#153)](https://github.com/Ltilak13/ubiq/issues/153)
- [Pull request #711](https://github.com/Ltilak13/ubiq/pull/711)
- [Pull request #384](https://github.com/Ltilak13/ubiq/pull/384)
- [Pull request #694](https://github.com/Ltilak13/ubiq/pull/694)
- [Pull request #738](https://github.com/Ltilak13/ubiq/pull/738)
- [Pull request #737](https://github.com/Ltilak13/ubiq/pull/737)
- [Pull request #719](https://github.com/Ltilak13/ubiq/pull/719)
- [Pull request #725](https://github.com/Ltilak13/ubiq/pull/725)
- [Pull request #720](https://github.com/Ltilak13/ubiq/pull/720)
- [Pull request #710](https://github.com/Ltilak13/ubiq/pull/710)
- [Pull request #254](https://github.com/Ltilak13/ubiq/pull/254)
- [Pull request #445](https://github.com/Ltilak13/ubiq/pull/445)
- [Pull request #385](https://github.com/Ltilak13/ubiq/pull/385)
- [Pull request #712](https://github.com/Ltilak13/ubiq/pull/712)
- [Pull request #770](https://github.com/Ltilak13/ubiq/pull/770)
- [Pull request #232](https://github.com/Ltilak13/ubiq/pull/232)
- [Pull request #478](https://github.com/Ltilak13/ubiq/pull/478)
- [Pull request #164](https://github.com/Ltilak13/ubiq/pull/164)
- [Pull request #700](https://github.com/Ltilak13/ubiq/pull/700)
- [Pull request #696](https://github.com/Ltilak13/ubiq/pull/696)
- [Pull request #698](https://github.com/Ltilak13/ubiq/pull/698)
- [Pull request #768](https://github.com/Ltilak13/ubiq/pull/768)
<!-- /ubiq:map -->

</details>
