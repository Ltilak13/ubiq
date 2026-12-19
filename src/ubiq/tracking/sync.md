---
symbols:
  SyncError:
    id: symbol:ubiq.tracking.sync.SyncError
    feature: github-sync
    term: SyncError
    scenarios: [tests/test_sync.py::test_unreadable_goal_is_a_sync_error]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  Desired:
    id: symbol:ubiq.tracking.sync.Desired
    feature: github-sync
    term: Desired
    scenarios: [tests/test_plan_records.py::test_each_step_is_an_item_with_its_links]
    params:
      type: object
      additionalProperties: false
      properties:
        kind: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        ident: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, str]"}
        marker: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        title: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        body: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        state: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        listed: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "tuple[int, ...]", "x-python-default": "()"}
        close_comment: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        priority: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        requires: {"x-python-kind": "positional-or-keyword", "x-python-type": "tuple[int, ...] | None", "x-python-default": "None"}
        requires_prs: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "tuple[int, ...]", "x-python-default": "()"}
        requires_markers: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "tuple[str, ...]", "x-python-default": "()"}
        parent_issue: {"x-python-kind": "positional-or-keyword", "type": "integer", "x-python-type": "int", "x-python-default": "0"}
        parent: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        parent_marker: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        creates: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "True"}
        deferred: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "False"}
        regression: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "False"}
        confirm_closed: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "False"}
        adopts: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        prs: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "tuple[int, ...]", "x-python-default": "()"}
        required_prs: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "tuple[tuple[str, tuple[int, ...]], ...]", "x-python-default": "()"}
        comment: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        comment_marker: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        branch: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        trunk: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        complete: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "False"}
      required: ["kind", "ident", "marker", "title", "body", "state"]
    result: {}
    errors: false
  Tracked:
    id: symbol:ubiq.tracking.sync.Tracked
    feature: tracking-fields
    term: Tracked
    scenarios: [tests/test_pr_stacks.py::test_an_explicit_implementing_pr_counts_without_a_closing_reference]
    params:
      type: object
      additionalProperties: false
      properties:
        issue: {"x-python-kind": "positional-or-keyword", "x-python-type": "int | None"}
        prs: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "tuple[int, ...]"}
        requires: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "tuple[str, ...]"}
      required: ["issue", "prs", "requires"]
    result: {}
    errors: false
  goal_issue_desired:
    id: symbol:ubiq.tracking.sync.goal_issue_desired
    feature: criterion-scenarios
    term: goal issue desired
    scenarios: [tests/test_criterion_scenarios.py::test_the_goal_issue_closes_when_every_criterion_holds]
    params:
      type: object
      additionalProperties: false
      properties:
        goals: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Mapping[str, Any]]"}
        sha: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        results: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[tuple[str, str], str] | None", "x-python-default": "None"}
      required: ["goals"]
    result: {"type": "array", "x-python-type": "list[Desired]"}
    errors: false
  resolve_priority:
    id: symbol:ubiq.tracking.sync.resolve_priority
    feature: tracking-fields
    term: resolve priority
    scenarios: [tests/test_priority_inheritance.py::test_resolve_priority_prefers_the_item]
    params:
      type: object
      additionalProperties: false
      properties:
        item: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, Any]"}
        container: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, Any]"}
      required: ["item", "container"]
    result: {"type": "string", "x-python-type": "str"}
    errors: false
  load_goal:
    id: symbol:ubiq.tracking.sync.load_goal
    feature: github-sync
    term: load goal
    scenarios: [tests/test_sync.py::test_wrapped_criterion_is_read_whole]
    params:
      type: object
      additionalProperties: false
      properties:
        file: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "RecordFile"}
      required: ["file"]
    result: {"type": "object", "x-python-type": "dict[str, Any]"}
    errors: {"type": "string", "enum": ["RecordError"]}
  goal_desired:
    id: symbol:ubiq.tracking.sync.goal_desired
    feature: github-sync
    term: goal desired
    scenarios: [tests/test_sync.py::test_unmet_criterion_without_issue_is_created_with_verifiable_body]
    params:
      type: object
      additionalProperties: false
      properties:
        goal: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, Any]"}
        sha: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        numbers: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[str, int] | None", "x-python-default": "None"}
        pulls: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[str, tuple[int, ...]] | None", "x-python-default": "None"}
        goal_issues: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[str, int] | None", "x-python-default": "None"}
        prioritized_only: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "False"}
        results: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[tuple[str, str], str] | None", "x-python-default": "None"}
      required: ["goal"]
    result: {"type": "array", "x-python-type": "list[Desired]"}
    errors: false
  tracked_records:
    id: symbol:ubiq.tracking.sync.tracked_records
    feature: tracking-fields
    term: tracked records
    scenarios: [tests/test_pr_stacks.py::test_tracked_records_read_pr_and_requires]
    params:
      type: object
      additionalProperties: false
      properties:
        cfg: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Config"}
        index: {"x-python-kind": "keyword-only", "x-python-type": "Index | None", "x-python-default": "None"}
      required: ["cfg"]
    result: {"type": "object", "x-python-type": "dict[str, Tracked]"}
    errors: false
  tracked_kinds_and_records:
    id: symbol:ubiq.tracking.sync.tracked_kinds_and_records
    feature: cited-tests
    term: tracked kinds and records
    scenarios: [tests/test_proof.py::test_this_repository_cites_only_tests_that_exist_and_judges_only_what_no_test_can]
    params:
      type: object
      additionalProperties: false
      properties:
        cfg: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Config"}
        index: {"x-python-kind": "keyword-only", "x-python-type": "Index | None", "x-python-default": "None"}
      required: ["cfg"]
    result: {"type": "array", "x-python-type": "list[tuple[str, dict[str, Any]]]"}
    errors: {"type": "string", "enum": ["SyncError"]}
  load_plans:
    id: symbol:ubiq.tracking.sync.load_plans
    feature: github-sync
    term: load plans
    scenarios: [tests/test_ready_work.py::test_ready_steps_are_open_steps_whose_requires_are_all_proved]
    params:
      type: object
      additionalProperties: false
      properties:
        index: {"x-python-kind": "positional-or-keyword", "x-python-type": "Index"}
      required: ["index"]
    result: {"type": "array", "x-python-type": "list[dict[str, Any]]"}
    errors: {"type": "string", "enum": ["SyncError"]}
  load_plan:
    id: symbol:ubiq.tracking.sync.load_plan
    feature: plan-records
    term: load plan
    scenarios: [tests/test_plan_records.py::test_load_plan_reads_frontmatter_and_rejects_unreadable]
    params:
      type: object
      additionalProperties: false
      properties:
        file: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "RecordFile"}
      required: ["file"]
    result: {"type": "object", "x-python-type": "dict[str, Any]"}
    errors: {"type": "string", "enum": ["RecordError"]}
  plan_desired:
    id: symbol:ubiq.tracking.sync.plan_desired
    feature: plan-records
    term: plan desired
    scenarios: [tests/test_plan_records.py::test_each_step_is_an_item_with_its_links, tests/test_plan_records.py::test_step_requires_become_blocked_by_links_through_fact_requires]
    params:
      type: object
      additionalProperties: false
      properties:
        plan_record: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, Any]"}
        step_issues: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[str, int] | None", "x-python-default": "None"}
        sha: {"x-python-kind": "keyword-only", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        results: {"x-python-kind": "keyword-only", "x-python-type": "Mapping[tuple[str, str], str] | None", "x-python-default": "None"}
      required: ["plan_record"]
    result: {"type": "array", "x-python-type": "list[Desired]"}
    errors: false
  plan_issue_desired:
    id: symbol:ubiq.tracking.sync.plan_issue_desired
    feature: plan-records
    term: plan issue desired
    scenarios: [tests/test_status_labels.py::test_a_plans_own_issue_follows_the_plans_priority_even_when_proposed, tests/test_plan_closes_issue.py::test_a_done_plan_closes_its_issue_with_each_step_and_its_proof, tests/test_plan_issue.py::test_an_active_plan_without_an_issue_opens_one_with_its_marker]
    params:
      type: object
      additionalProperties: false
      properties:
        plan_record: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, Any]"}
        sha: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        results: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[tuple[str, str], str] | None", "x-python-default": "None"}
      required: ["plan_record"]
    result: {"type": "array", "x-python-type": "list[Desired]"}
    errors: false
  decision_desired:
    id: symbol:ubiq.tracking.sync.decision_desired
    feature: decision-records
    term: decision desired
    scenarios: [tests/test_decision_records.py::test_accepted_decision_gets_one_comment_and_closes_the_question]
    params:
      type: object
      additionalProperties: false
      properties:
        decisions: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Mapping[str, Any]]"}
      required: ["decisions"]
    result: {"type": "array", "x-python-type": "list[Desired]"}
    errors: false
  backed_issue_numbers:
    id: symbol:ubiq.tracking.sync.backed_issue_numbers
    feature: github-sync
    term: backed issue numbers
    scenarios: [tests/test_sync.py::test_every_issue_number_a_record_names_is_backed]
    params:
      type: object
      additionalProperties: false
      properties:
        index: {"x-python-kind": "positional-or-keyword", "x-python-type": "Index"}
      required: ["index"]
    result: {"type": "array", "x-python-type": "set[int]"}
    errors: false
  feature_desired:
    id: symbol:ubiq.tracking.sync.feature_desired
    feature: github-sync
    term: feature desired
    scenarios: [tests/test_feature_lifecycle.py::test_feature_desired_rejects_an_unknown_status]
    params:
      type: object
      additionalProperties: false
      properties:
        feature: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, Any]"}
        sha: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        results: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[tuple[str, str], str] | None", "x-python-default": "None"}
      required: ["feature"]
    result: {"type": "array", "x-python-type": "list[Desired]"}
    errors: false
  desired_from_config:
    id: symbol:ubiq.tracking.sync.desired_from_config
    feature: github-sync
    term: desired from config
    scenarios: [tests/test_sync.py::test_this_repository_creates_only_for_untracked_criteria]
    params:
      type: object
      additionalProperties: false
      properties:
        cfg: {"x-python-kind": "positional-or-keyword", "x-python-type": "Config"}
        results: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[tuple[str, str], str] | None", "x-python-default": "None"}
        index: {"x-python-kind": "keyword-only", "x-python-type": "Index | None", "x-python-default": "None"}
      required: ["cfg"]
    result: {"type": "array", "x-python-type": "list[Desired]"}
    errors: {"type": "string", "enum": ["SyncError"]}
  confirmable:
    id: symbol:ubiq.tracking.sync.confirmable
    feature: github-sync
    term: confirmable
    scenarios: [tests/test_sync.py::test_an_issue_closed_before_the_sync_gets_its_met_at_comment_once]
    params:
      type: object
      additionalProperties: false
      properties:
        desired: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[Desired]"}
        snapshot: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Issue]"}
      required: ["desired", "snapshot"]
    result: {"type": "array", "x-python-type": "list[int]"}
    errors: false
  reachable_used:
    id: symbol:ubiq.tracking.sync.reachable_used
    feature: github-sync
    term: reachable used
    scenarios: [tests/test_pr_evidence.py::test_no_plan_changes_with_the_reachability_that_reachable_used_leaves_out]
    params:
      type: object
      additionalProperties: false
      properties:
        desired: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[Desired]"}
        issues: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Issue]"}
        pulls: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[Pull]"}
        closed: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Pull]"}
      required: ["desired", "issues", "pulls", "closed"]
    result: {"type": "array", "x-python-type": "set[int]"}
    errors: false
  BLOCKED_BEGIN:
    id: symbol:ubiq.tracking.sync.BLOCKED_BEGIN
    feature: tracking-fields
    term: BLOCKED BEGIN
    scenarios: [tests/test_requires_links.py::test_removing_the_requires_field_clears_its_generated_section]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  BLOCKED_END:
    id: symbol:ubiq.tracking.sync.BLOCKED_END
    feature: tracking-fields
    term: BLOCKED END
    scenarios: [tests/test_requires_links.py::test_removing_the_requires_field_clears_its_generated_section]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  ACTIONS:
    id: symbol:ubiq.tracking.sync.ACTIONS
    feature: github-sync
    term: ACTIONS
    scenarios: [tests/test_sync_action_table.py::test_table_classes_are_the_classes_of_the_code]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  DRIFT:
    id: symbol:ubiq.tracking.sync.DRIFT
    feature: github-sync
    term: DRIFT
    scenarios: [tests/test_sync_action_table.py::test_table_classes_are_the_classes_of_the_code]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  REPORT:
    id: symbol:ubiq.tracking.sync.REPORT
    feature: github-sync
    term: REPORT
    scenarios: [tests/test_sync_action_table.py::test_table_classes_are_the_classes_of_the_code]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  set_blocked_by:
    id: symbol:ubiq.tracking.sync.set_blocked_by
    feature: tracking-fields
    term: set blocked by
    scenarios: [tests/test_requires_links.py::test_changing_and_dropping_a_pr_rewrites_only_between_the_markers]
    params:
      type: object
      additionalProperties: false
      properties:
        body: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        prs: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[int]"}
      required: ["body", "prs"]
    result: {"type": "string", "x-python-type": "str"}
    errors: false
  Snapshot:
    id: symbol:ubiq.tracking.sync.Snapshot
    feature: github-sync
    term: Snapshot
    scenarios: [tests/test_sync_plan_shape.py::test_plan_reads_github_from_one_snapshot_and_settings_from_one_options]
    params:
      type: object
      additionalProperties: false
      properties:
        issues: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Issue]"}
        pulls: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Pull]", "x-python-default": "()"}
        records: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, Tracked]", "x-python-default": "dict"}
        backed: {"x-python-kind": "positional-or-keyword", "x-python-type": "Iterable[int] | None", "x-python-default": "None"}
        branches: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[str]", "x-python-default": "()"}
        known_markers: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[str]", "x-python-default": "()"}
        merged_pulls: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[int, str]", "x-python-default": "dict"}
        closed_pulls: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Pull]", "x-python-default": "()"}
      required: ["issues"]
    result: {}
    errors: false
  PlanOptions:
    id: symbol:ubiq.tracking.sync.PlanOptions
    feature: github-sync
    term: PlanOptions
    scenarios: [tests/test_sync_plan_shape.py::test_plan_reads_github_from_one_snapshot_and_settings_from_one_options]
    params:
      type: object
      additionalProperties: false
      properties:
        label_prefix: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "DEFAULT_LABEL_PREFIX"}
        unbacked_drift: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "False"}
        unbacked_ignore_labels: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[str]", "x-python-default": "()"}
        stale_after_days: {"x-python-kind": "positional-or-keyword", "x-python-type": "int | None", "x-python-default": "None"}
        now: {"x-python-kind": "positional-or-keyword", "x-python-type": "datetime | None", "x-python-default": "None"}
      required: []
    result: {}
    errors: false
  plan:
    id: symbol:ubiq.tracking.sync.plan
    feature: github-sync
    term: plan
    scenarios: [tests/test_sync.py::test_planning_is_idempotent_after_its_own_actions, tests/test_sync_plan_shape.py::test_every_finding_about_an_item_comes_from_a_fact]
    params:
      type: object
      additionalProperties: false
      properties:
        desired: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[Desired]"}
        snapshot: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Snapshot"}
        options: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "PlanOptions", "x-python-default": "PlanOptions()"}
      required: ["desired", "snapshot"]
    result: {"type": "array", "x-python-type": "list[Action]"}
    errors: false
  drift:
    id: symbol:ubiq.tracking.sync.drift
    feature: github-sync
    term: drift
    scenarios: [tests/test_sync.py::test_drift_is_every_action_but_noop]
    params:
      type: object
      additionalProperties: false
      properties:
        actions: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[Action]"}
        ignore_derived: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "False"}
      required: ["actions"]
    result: {"type": "array", "x-python-type": "list[Action]"}
    errors: false
  revision_root:
    id: symbol:ubiq.tracking.sync.revision_root
    feature: github-sync
    term: revision root
    scenarios: [tests/test_sync.py::test_ref_reads_only_the_records_and_ignores_symlinks]
    params:
      type: object
      additionalProperties: false
      properties:
        root: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "Path"}
        rev: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
      required: ["root", "rev"]
    result: {"x-python-type": "Iterator[Path]"}
    errors: {"type": "string", "enum": ["SyncError"]}
  SyncOptions:
    id: symbol:ubiq.tracking.sync.SyncOptions
    feature: github-sync
    term: SyncOptions
    scenarios: [tests/test_sync_plan_shape.py::test_sync_options_read_the_flags_and_the_environment_in_one_place]
    params:
      type: object
      additionalProperties: false
      properties:
        root: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "'.'"}
        repo: {"x-python-kind": "positional-or-keyword", "x-python-type": "str | None", "x-python-default": "None"}
        apply: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "False"}
        check: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "False"}
        record_prs: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "False"}
        ref: {"x-python-kind": "positional-or-keyword", "x-python-type": "str | None", "x-python-default": "None"}
        baseline: {"x-python-kind": "positional-or-keyword", "x-python-type": "str | None", "x-python-default": "None"}
        results: {"x-python-kind": "positional-or-keyword", "x-python-type": "str | None", "x-python-default": "None"}
        ignore_derived: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "False"}
        token: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        default_repo: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        head_sha: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        base_ref: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        shared_reads: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        etags: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        workers: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        pull_number: {"x-python-kind": "positional-or-keyword", "type": "integer", "x-python-type": "int", "x-python-default": "0"}
      required: []
    result: {}
    errors: false
  SyncOptions.from_args:
    id: symbol:ubiq.tracking.sync.SyncOptions.from_args
    feature: github-sync
    term: SyncOptions from_args
    scenarios: [tests/test_sync_plan_shape.py::test_sync_options_read_the_flags_and_the_environment_in_one_place]
    params:
      type: object
      additionalProperties: false
      properties:
        args: {"x-python-kind": "positional-or-keyword", "x-python-type": "Any"}
        environ: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[str, str] | None", "x-python-default": "None"}
      required: ["args"]
    result: {"type": "object", "x-python-type": "SyncOptions"}
    errors: false
  cmd_sync:
    id: symbol:ubiq.tracking.sync.cmd_sync
    feature: github-sync
    term: cmd sync
    scenarios: [tests/test_sync.py::test_dry_run_prints_the_plan_and_never_writes]
    params:
      type: object
      additionalProperties: false
      properties:
        args: {"x-python-kind": "positional-or-keyword"}
        transport: {"x-python-kind": "positional-or-keyword", "x-python-type": "Transport", "x-python-default": "urllib_transport"}
        pause: {"x-python-kind": "positional-or-keyword", "type": "number", "x-python-type": "float", "x-python-default": "1.0"}
      required: ["args"]
    result: {"type": "integer", "x-python-type": "int"}
    errors: false
  unrecorded_pr_diagnostics:
    id: symbol:ubiq.tracking.sync.unrecorded_pr_diagnostics
    feature: github-sync
    term: unrecorded pr diagnostics
    scenarios: [tests/test_landed_steps.py::test_w019_reports_a_proved_step_and_one_whose_issue_closed_that_name_no_pr]
    params:
      type: object
      additionalProperties: false
      properties:
        root: {"x-python-kind": "positional-or-keyword", "x-python-type": "Path"}
        results_path: {"x-python-kind": "positional-or-keyword", "x-python-type": "str | None"}
        read_github: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool"}
        transport: {"x-python-kind": "positional-or-keyword", "x-python-type": "Transport", "x-python-default": "urllib_transport"}
      required: ["root", "results_path", "read_github"]
    result: {"type": "array", "x-python-type": "list[Any]"}
    errors: false
  proposed_plans_proved:
    id: symbol:ubiq.tracking.sync.proposed_plans_proved
    feature: github-sync
    term: proposed plans proved
    scenarios: [tests/test_status_proof_warnings.py::test_the_sync_and_next_note_a_proposed_plan_with_most_steps_proved]
    params:
      type: object
      additionalProperties: false
      properties:
        plans: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Mapping[str, Any]]"}
        sha: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        results: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[tuple[str, str], str] | None"}
      required: ["plans", "sha", "results"]
    result: {"type": "array", "x-python-type": "list[Action]"}
    errors: false
  report_attention:
    id: symbol:ubiq.tracking.sync.report_attention
    feature: github-sync
    term: report attention
    scenarios: [tests/test_status_proof_warnings.py::test_the_sync_and_next_note_a_proposed_plan_with_most_steps_proved]
    params:
      type: object
      additionalProperties: false
      properties:
        actions: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Action]"}
      required: ["actions"]
    result: {"type": "null", "x-python-type": "None"}
    errors: false
  FACTS:
    id: symbol:ubiq.tracking.sync.FACTS
    feature: github-sync
    term: FACTS
    scenarios: [tests/test_github_adoption.py::test_only_a_fact_that_a_facts_entry_mirrors_is_adopted]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {"type": "array", "x-python-type": "tuple[Callable[[Desired, Sequence[int], _View], list[Action]], ...]"}
    errors: false
  ADOPTED:
    id: symbol:ubiq.tracking.sync.ADOPTED
    feature: github-sync
    term: ADOPTED
    scenarios: [tests/test_github_adoption.py::test_only_a_fact_that_a_facts_entry_mirrors_is_adopted]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {"type": "object", "x-python-type": "dict[Any, tuple[str, Callable[[int, _View], Any], Callable[[Desired], Any]]]"}
    errors: false
  GitHubEdit:
    id: symbol:ubiq.tracking.sync.GitHubEdit
    feature: github-sync
    term: GitHub edit
    scenarios: [tests/test_github_adoption.py::test_a_record_that_changed_since_main_conflicts_and_nothing_is_written]
    params:
      type: object
      additionalProperties: false
      properties:
        item: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Desired"}
        issue: {"x-python-kind": "positional-or-keyword", "type": "integer", "x-python-type": "int"}
        field: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        github: {"x-python-kind": "positional-or-keyword", "x-python-type": "Any"}
        record: {"x-python-kind": "positional-or-keyword", "x-python-type": "Any"}
      required: ["item", "issue", "field", "github", "record"]
    result: {}
    errors: false
  github_edits:
    id: symbol:ubiq.tracking.sync.github_edits
    feature: github-sync
    term: GitHub edits
    scenarios: [tests/test_github_adoption.py::test_a_priority_label_edited_on_github_is_a_patch_that_write_applies, tests/test_github_adoption.py::test_blocked_by_links_edited_on_github_become_requires_values, tests/test_github_adoption.py::test_a_sub_issue_moved_on_github_becomes_the_part_of_of_its_record]
    params:
      type: object
      additionalProperties: false
      properties:
        desired: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[Desired]"}
        issues: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Issue]"}
        options: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "PlanOptions", "x-python-default": "PlanOptions()"}
      required: ["desired", "issues"]
    result: {"type": "array", "x-python-type": "tuple[list[GitHubEdit], dict[int, Mapping[str, str]]]"}
    errors: false
  read_issues:
    id: symbol:ubiq.tracking.sync.read_issues
    feature: github-sync
    term: read issues
    scenarios: [tests/test_github_adoption.py::test_a_priority_label_edited_on_github_is_a_patch_that_write_applies]
    params:
      type: object
      additionalProperties: false
      properties:
        github: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "GitHub"}
        desired: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Desired]"}
      required: ["github", "desired"]
    result: {"type": "array", "x-python-type": "list[Issue]"}
    errors: false
---

# sync.py

## `SyncError`

Failure to read a sync input or revision.

## `Desired`

One item that should be mirrored to GitHub.

## `resolve_priority`

Use the item's priority if present and otherwise inherit its container's priority.

## `load_goal`

Read a goal record and its acceptance-criterion text.

## `goal_desired`

Derive the desired GitHub issue state for each goal criterion.

## `load_plans`

Every plan record the sync reads, for `ubiq next`.

## `load_plan`

Read the metadata and steps of a plan record.

## `plan_desired`

Derive the desired GitHub issue state for tracked plan steps.

## `plan_issue_desired`

Derive the desired priority label of a plan's own issue, which holds for a proposed plan.
A done plan closes that issue with a comment that lists each step and its proof.

## `desired_from_config`

Build the desired issue state from the configured record files.

## `plan`

Compare desired and observed issue states to plan actions.

## `drift`

Select actions that would change or warn about the mirror.

## `revision_root`

Read configured records into a temporary tree for a Git revision.

## `cmd_sync`

Preview, check, or apply the proposed issue mirror.

## `Tracked`

What a schema-bound frontmatter record says about its tracking.

## `goal_issue_desired`

The desired state of each goal's own issue, closed when every criterion holds.

## `tracked_records`

Each schema-bound frontmatter record with its issue, pull requests, and requires.

## `backed_issue_numbers`

Collect every issue number that a synced record names.

## `feature_desired`

One desired issue for a feature record: open while planned, closed once shipped.

## `confirmable`

Closed issues whose bot comments must be read to confirm a "met at" comment.

## `reachable_used`

The closed pull requests whose reachability from the trunk can change the plan, so that only those cost a compare read.

## `BLOCKED_BEGIN`

Opening marker of the generated "Blocked by" section.

## `BLOCKED_END`

Closing marker of the generated "Blocked by" section.

## `set_blocked_by`

Rewrite the generated "Blocked by" section of an issue body.

## `decision_desired`

One desired item per decision, tracking the issue its question names.

## `unrecorded_pr_diagnostics`

W019 for each plan step that landed, by its results or its closed issue, and names no `pr`.

## `proposed_plans_proved`

A note for each proposed plan with more than half of its steps proved, for the sync and `ubiq next`.

## `report_attention`

Print the needs-attention and proposed-plan notes on stderr.

## `FACTS`

Each mirrored fact, as the function that plans the actions that make GitHub match a desired item.

## `ADOPTED`

The facts a hand edit on GitHub can be adopted from, each keyed by its `FACTS` entry, with the field it maps back to.

## `GitHubEdit`

A mirrored fact that GitHub holds and the record does not: an edit made on GitHub.

## `github_edits`

Each adoptable fact where GitHub differs from the desired items, and the item that tracks each issue.

## `read_issues`

Every issue, with the sub-issues of each issue that a desired item is a child of.
