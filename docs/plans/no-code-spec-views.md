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
  runtime-support-matrix:
    issue: 153
    requires: []
    pr: 164
    checks:
      - tests/test_support.py::test_this_repository_has_no_support_drift
      - tests/test_support.py::test_no_matching_records_is_drift_not_a_pass
      - tests/test_support.py::test_ubiq_check_reports_drift_as_e013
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
