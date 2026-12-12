---
symbols:
  SyncError:
    id: symbol:ubiq.sync.SyncError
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
    id: symbol:ubiq.sync.Desired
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
        label_prefix: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "DEFAULT_LABEL_PREFIX"}
        requires: {"x-python-kind": "positional-or-keyword", "x-python-type": "tuple[int, ...] | None", "x-python-default": "None"}
        requires_prs: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "tuple[int, ...]", "x-python-default": "()"}
        requires_markers: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "tuple[str, ...]", "x-python-default": "()"}
        parent_issue: {"x-python-kind": "positional-or-keyword", "type": "integer", "x-python-type": "int", "x-python-default": "0"}
        parent: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        creates: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "True"}
        close_reason: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "'completed'"}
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
  Stack:
    id: symbol:ubiq.sync.Stack
    feature: tracking-fields
    term: Stack
    scenarios: [tests/test_pr_stacks.py::test_record_stacks_cover_records_that_mirror_no_issue]
    params:
      type: object
      additionalProperties: false
      properties:
        ident: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, str]"}
        prs: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "tuple[int, ...]"}
        required: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "tuple[tuple[str, tuple[int, ...]], ...]"}
      required: ["ident", "prs", "required"]
    result: {}
    errors: false
  Tracked:
    id: symbol:ubiq.sync.Tracked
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
    id: symbol:ubiq.sync.goal_issue_desired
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
    id: symbol:ubiq.sync.resolve_priority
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
    id: symbol:ubiq.sync.load_goal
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
    id: symbol:ubiq.sync.goal_desired
    feature: github-sync
    term: goal desired
    scenarios: [tests/test_sync.py::test_unmet_criterion_without_issue_is_created_with_verifiable_body]
    params:
      type: object
      additionalProperties: false
      properties:
        goal: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, Any]"}
        sha: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        label_prefix: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "DEFAULT_LABEL_PREFIX"}
        numbers: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[str, int] | None", "x-python-default": "None"}
        pulls: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[str, tuple[int, ...]] | None", "x-python-default": "None"}
        goal_issues: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[str, int] | None", "x-python-default": "None"}
        prioritized_only: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "False"}
        results: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[tuple[str, str], str] | None", "x-python-default": "None"}
      required: ["goal"]
    result: {"type": "array", "x-python-type": "list[Desired]"}
    errors: false
  tracked_records:
    id: symbol:ubiq.sync.tracked_records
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
    id: symbol:ubiq.sync.tracked_kinds_and_records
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
  load_plan:
    id: symbol:ubiq.sync.load_plan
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
    id: symbol:ubiq.sync.plan_desired
    feature: plan-records
    term: plan desired
    scenarios: [tests/test_plan_records.py::test_each_step_is_an_item_with_its_links, tests/test_plan_records.py::test_step_requires_become_blocked_by_links_through_fact_requires]
    params:
      type: object
      additionalProperties: false
      properties:
        plan_record: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, Any]"}
        label_prefix: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "DEFAULT_LABEL_PREFIX"}
        step_issues: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[str, int] | None", "x-python-default": "None"}
        sha: {"x-python-kind": "keyword-only", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        results: {"x-python-kind": "keyword-only", "x-python-type": "Mapping[tuple[str, str], str] | None", "x-python-default": "None"}
      required: ["plan_record"]
    result: {"type": "array", "x-python-type": "list[Desired]"}
    errors: false
  plan_issue_desired:
    id: symbol:ubiq.sync.plan_issue_desired
    feature: plan-records
    term: plan issue desired
    scenarios: [tests/test_status_labels.py::test_a_plans_own_issue_follows_the_plans_priority_even_when_proposed, tests/test_plan_closes_issue.py::test_a_done_plan_closes_its_issue_with_each_step_and_its_proof]
    params:
      type: object
      additionalProperties: false
      properties:
        plan_record: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, Any]"}
        label_prefix: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "DEFAULT_LABEL_PREFIX"}
        sha: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        results: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[tuple[str, str], str] | None", "x-python-default": "None"}
      required: ["plan_record"]
    result: {"type": "array", "x-python-type": "list[Desired]"}
    errors: false
  decision_desired:
    id: symbol:ubiq.sync.decision_desired
    feature: decision-records
    term: decision desired
    scenarios: [tests/test_decision_records.py::test_accepted_decision_gets_one_comment_and_closes_the_question]
    params:
      type: object
      additionalProperties: false
      properties:
        decisions: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Mapping[str, Any]]"}
        label_prefix: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "DEFAULT_LABEL_PREFIX"}
      required: ["decisions"]
    result: {"type": "array", "x-python-type": "list[Desired]"}
    errors: false
  backed_issue_numbers:
    id: symbol:ubiq.sync.backed_issue_numbers
    feature: github-sync
    term: backed issue numbers
    scenarios: [tests/test_sync.py::test_every_issue_number_a_record_names_is_backed]
    params:
      type: object
      additionalProperties: false
      properties:
        cfg: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Config"}
        index: {"x-python-kind": "keyword-only", "x-python-type": "Index | None", "x-python-default": "None"}
      required: ["cfg"]
    result: {"type": "array", "x-python-type": "set[int]"}
    errors: false
  record_stacks:
    id: symbol:ubiq.sync.record_stacks
    feature: tracking-fields
    term: record stacks
    scenarios: [tests/test_pr_stacks.py::test_tracked_records_read_pr_and_requires]
    params:
      type: object
      additionalProperties: false
      properties:
        records: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, Tracked]"}
      required: ["records"]
    result: {"type": "array", "x-python-type": "list[Stack]"}
    errors: false
  feature_desired:
    id: symbol:ubiq.sync.feature_desired
    feature: github-sync
    term: feature desired
    scenarios: [tests/test_feature_lifecycle.py::test_feature_desired_rejects_an_unknown_status]
    params:
      type: object
      additionalProperties: false
      properties:
        feature: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[str, Any]"}
        sha: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        label_prefix: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "DEFAULT_LABEL_PREFIX"}
        results: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[tuple[str, str], str] | None", "x-python-default": "None"}
      required: ["feature"]
    result: {"type": "array", "x-python-type": "list[Desired]"}
    errors: false
  desired_from_config:
    id: symbol:ubiq.sync.desired_from_config
    feature: github-sync
    term: desired from config
    scenarios: [tests/test_sync.py::test_this_repository_creates_only_for_untracked_criteria]
    params:
      type: object
      additionalProperties: false
      properties:
        cfg: {"x-python-kind": "positional-or-keyword", "x-python-type": "Config"}
        sha: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        records: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[str, Tracked] | None", "x-python-default": "None"}
        results: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[tuple[str, str], str] | None", "x-python-default": "None"}
        index: {"x-python-kind": "keyword-only", "x-python-type": "Index | None", "x-python-default": "None"}
      required: ["cfg"]
    result: {"type": "array", "x-python-type": "list[Desired]"}
    errors: {"type": "string", "enum": ["SyncError"]}
  confirmable:
    id: symbol:ubiq.sync.confirmable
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
  BLOCKED_BEGIN:
    id: symbol:ubiq.sync.BLOCKED_BEGIN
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
    id: symbol:ubiq.sync.BLOCKED_END
    feature: tracking-fields
    term: BLOCKED END
    scenarios: [tests/test_requires_links.py::test_removing_the_requires_field_clears_its_generated_section]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  set_blocked_by:
    id: symbol:ubiq.sync.set_blocked_by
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
  referenced_numbers:
    id: symbol:ubiq.sync.referenced_numbers
    feature: github-sync
    term: referenced numbers
    scenarios: [tests/test_sync.py::test_commit_messages_and_branch_names_name_issues]
    params:
      type: object
      additionalProperties: false
      properties:
        text: {"x-python-kind": "positional-or-keyword", "x-python-type": "str | None"}
        repo: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
      required: ["text"]
    result: {"type": "array", "x-python-type": "tuple[int, ...]"}
    errors: false
  branch_numbers:
    id: symbol:ubiq.sync.branch_numbers
    feature: github-sync
    term: branch numbers
    scenarios: [tests/test_sync.py::test_commit_messages_and_branch_names_name_issues]
    params:
      type: object
      additionalProperties: false
      properties:
        branch: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
      required: ["branch"]
    result: {"type": "array", "x-python-type": "tuple[int, ...]"}
    errors: false
  closing_numbers:
    id: symbol:ubiq.sync.closing_numbers
    feature: github-sync
    term: closing numbers
    scenarios: [tests/test_pr_stacks.py::test_closing_keywords_in_the_body]
    params:
      type: object
      additionalProperties: false
      properties:
        body: {"x-python-kind": "positional-or-keyword", "x-python-type": "str | None"}
        repo: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
      required: ["body"]
    result: {"type": "array", "x-python-type": "tuple[int, ...]"}
    errors: false
  edited_steps:
    id: symbol:ubiq.sync.edited_steps
    feature: github-sync
    term: edited steps
    scenarios: [tests/test_contested_step.py::test_edited_steps_maps_changed_frontmatter_lines_to_their_step]
    params:
      type: object
      additionalProperties: false
      properties:
        text: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        patch: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
      required: ["text", "patch"]
    result: {"type": "array", "x-python-type": "set[str]"}
    errors: false
  relanded_numbers:
    id: symbol:ubiq.sync.relanded_numbers
    feature: step-pr-drift
    term: relanded numbers
    scenarios: [tests/test_pr_evidence.py::test_relanded_numbers_reads_the_body_outside_code_and_quotes]
    params:
      type: object
      additionalProperties: false
      properties:
        body: {"x-python-kind": "positional-or-keyword", "x-python-type": "str | None"}
        repo: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
      required: ["body"]
    result: {"type": "array", "x-python-type": "tuple[int, ...]"}
    errors: false
  Snapshot:
    id: symbol:ubiq.sync.Snapshot
    feature: github-sync
    term: Snapshot
    scenarios: [tests/test_sync_plan_shape.py::test_plan_reads_github_from_one_snapshot_and_settings_from_one_options]
    params:
      type: object
      additionalProperties: false
      properties:
        issues: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Issue]"}
        pulls: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Pull]", "x-python-default": "()"}
        stacks: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[Stack]", "x-python-default": "()"}
        records: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[Tracked]", "x-python-default": "()"}
        backed: {"x-python-kind": "positional-or-keyword", "x-python-type": "Iterable[int] | None", "x-python-default": "None"}
        branches: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[str]", "x-python-default": "()"}
        known_markers: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[str]", "x-python-default": "()"}
        merged_pulls: {"x-python-kind": "positional-or-keyword", "type": "object", "x-python-type": "Mapping[int, str]", "x-python-default": "dict"}
        closed_pulls: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Pull]", "x-python-default": "()"}
      required: ["issues"]
    result: {}
    errors: false
  PlanOptions:
    id: symbol:ubiq.sync.PlanOptions
    feature: github-sync
    term: PlanOptions
    scenarios: [tests/test_sync_plan_shape.py::test_plan_reads_github_from_one_snapshot_and_settings_from_one_options]
    params:
      type: object
      additionalProperties: false
      properties:
        unbacked_drift: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "False"}
        unbacked_ignore_labels: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[str]", "x-python-default": "()"}
        stale_after_days: {"x-python-kind": "positional-or-keyword", "x-python-type": "int | None", "x-python-default": "None"}
        now: {"x-python-kind": "positional-or-keyword", "x-python-type": "datetime | None", "x-python-default": "None"}
      required: []
    result: {}
    errors: false
  plan:
    id: symbol:ubiq.sync.plan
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
    id: symbol:ubiq.sync.drift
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
  GitHub:
    id: symbol:ubiq.sync.GitHub
    feature: github-sync
    term: GitHub
    scenarios: [tests/test_sync.py::test_snapshot_pages_and_drops_pull_requests]
    params:
      type: object
      additionalProperties: false
      properties:
        repo: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        token: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        transport: {"x-python-kind": "positional-or-keyword", "x-python-type": "Transport", "x-python-default": "_urllib_transport"}
        pause: {"x-python-kind": "positional-or-keyword", "type": "number", "x-python-type": "float", "x-python-default": "1.0"}
      required: ["repo"]
    result: {}
    errors: false
  GitHub.snapshot:
    id: symbol:ubiq.sync.GitHub.snapshot
    feature: github-sync
    term: GitHub snapshot
    scenarios: [tests/test_sync.py::test_snapshot_pages_and_drops_pull_requests]
    params:
      type: object
      additionalProperties: false
      properties:
        parents: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[int]", "x-python-default": "()"}
      required: []
    result: {"type": "array", "x-python-type": "list[Issue]"}
    errors: {"type": "string", "enum": ["OSError"]}
  GitHub.pulls:
    id: symbol:ubiq.sync.GitHub.pulls
    feature: github-sync
    term: GitHub pulls
    scenarios: [tests/test_part_of.py::test_create_then_attach_in_one_apply]
    params:
      type: object
      additionalProperties: false
      properties:
        plan_paths: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[str, str] | None", "x-python-default": "None"}
      required: []
    result: {"type": "array", "x-python-type": "list[Pull]"}
    errors: false
  GitHub.closed_pulls:
    id: symbol:ubiq.sync.GitHub.closed_pulls
    feature: github-sync
    term: GitHub closed pulls
    scenarios: [tests/test_pr_evidence.py::test_closed_pulls_reads_reachability_from_the_compare_status]
    params:
      type: object
      additionalProperties: false
      properties:
        pages: {"x-python-kind": "positional-or-keyword", "type": "integer", "x-python-type": "int", "x-python-default": "CLOSED_PULL_PAGES"}
      required: []
    result: {"type": "array", "x-python-type": "list[Pull]"}
    errors: {"type": "string", "enum": ["OSError"]}
  GitHub.merged_pulls:
    id: symbol:ubiq.sync.GitHub.merged_pulls
    feature: plan-records
    term: GitHub merged pulls
    unreferenced: The sync in this module calls it on its GitHub client, and no other module talks to GitHub for merged pull requests.
    scenarios: [tests/test_plan_records.py::test_merge_into_trunk_is_drift_without_step_proof]
    params:
      type: object
      additionalProperties: false
      properties:
        numbers: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[int]"}
      required: ["numbers"]
    result: {"type": "object", "x-python-type": "dict[int, str]"}
    errors: {"type": "string", "enum": ["OSError"]}
  GitHub.branches:
    id: symbol:ubiq.sync.GitHub.branches
    feature: github-sync
    term: GitHub branches
    scenarios: [tests/test_status_labels.py::test_branches_pages]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {"type": "array", "x-python-type": "list[str]"}
    errors: {"type": "string", "enum": ["OSError"]}
  GitHub.comments:
    id: symbol:ubiq.sync.GitHub.comments
    feature: decision-records
    term: GitHub comments
    scenarios: [tests/test_decision_records.py::test_with_comments_reads_only_the_named_issues]
    params:
      type: object
      additionalProperties: false
      properties:
        number: {"x-python-kind": "positional-or-keyword", "type": "integer", "x-python-type": "int"}
      required: ["number"]
    result: {"type": "array", "x-python-type": "list[Issue]"}
    errors: false
  GitHub.with_comments:
    id: symbol:ubiq.sync.GitHub.with_comments
    feature: decision-records
    term: GitHub with comments
    scenarios: [tests/test_decision_records.py::test_with_comments_reads_only_the_named_issues]
    params:
      type: object
      additionalProperties: false
      properties:
        snapshot: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Issue]"}
        numbers: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[int]"}
      required: ["snapshot", "numbers"]
    result: {"type": "array", "x-python-type": "list[Issue]"}
    errors: false
  GitHub.apply:
    id: symbol:ubiq.sync.GitHub.apply
    feature: github-sync
    term: GitHub apply
    scenarios: [tests/test_sync.py::test_apply_creates_an_issue_and_skips_noop_and_warn]
    params:
      type: object
      additionalProperties: false
      properties:
        actions: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[Action]"}
        done: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "list[Action]"}
      required: ["actions", "done"]
    result: {"type": "null", "x-python-type": "None"}
    errors: {"type": "string", "enum": ["OSError"]}
  revision_root:
    id: symbol:ubiq.sync.revision_root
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
    id: symbol:ubiq.sync.SyncOptions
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
      required: []
    result: {}
    errors: false
  SyncOptions.from_args:
    id: symbol:ubiq.sync.SyncOptions.from_args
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
    id: symbol:ubiq.sync.cmd_sync
    feature: github-sync
    term: cmd sync
    scenarios: [tests/test_sync.py::test_dry_run_prints_the_plan_and_never_writes]
    params:
      type: object
      additionalProperties: false
      properties:
        args: {"x-python-kind": "positional-or-keyword"}
        transport: {"x-python-kind": "positional-or-keyword", "x-python-type": "Transport", "x-python-default": "_urllib_transport"}
        pause: {"x-python-kind": "positional-or-keyword", "type": "number", "x-python-type": "float", "x-python-default": "1.0"}
      required: ["args"]
    result: {"type": "integer", "x-python-type": "int"}
    errors: false
  ready_work:
    id: symbol:ubiq.sync.ready_work
    feature: github-sync
    term: ready work
    unreferenced: cmd_next prints it, and its tests run it through `ubiq next`.
    scenarios: [tests/test_ready_work.py::test_ready_steps_are_open_steps_whose_requires_are_all_proved]
    params:
      type: object
      additionalProperties: false
      properties:
        plans: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Mapping[str, Any]]"}
        open_pulls: {"x-python-kind": "positional-or-keyword", "x-python-type": "Sequence[Pull] | None", "x-python-default": "None"}
        results: {"x-python-kind": "positional-or-keyword", "x-python-type": "Mapping[tuple[str, str], str] | None", "x-python-default": "None"}
        closed_pulls: {"x-python-kind": "positional-or-keyword", "x-python-type": "Sequence[Pull] | None", "x-python-default": "None"}
      required: ["plans"]
    result: {"type": "array", "x-python-type": "list[dict[str, Any]]"}
    errors: false
  cmd_next:
    id: symbol:ubiq.sync.cmd_next
    feature: github-sync
    term: cmd next
    scenarios: [tests/test_ready_work.py::test_an_open_pull_request_covers_a_step_through_its_pr_or_its_branch]
    params:
      type: object
      additionalProperties: false
      properties:
        args: {"x-python-kind": "positional-or-keyword"}
        transport: {"x-python-kind": "positional-or-keyword", "x-python-type": "Transport", "x-python-default": "_urllib_transport"}
      required: ["args"]
    result: {"type": "integer", "x-python-type": "int"}
    errors: false
  unrecorded_pr_diagnostics:
    id: symbol:ubiq.sync.unrecorded_pr_diagnostics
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
        transport: {"x-python-kind": "positional-or-keyword", "x-python-type": "Transport", "x-python-default": "_urllib_transport"}
      required: ["root", "results_path", "read_github"]
    result: {"type": "array", "x-python-type": "list[Any]"}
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

## `GitHub`

GitHub issue adapter with an injectable transport.

## `GitHub.snapshot`

Read all issue pages, excluding pull requests.

## `GitHub.apply`

Perform planned writes and record completed actions.

## `revision_root`

Read configured records into a temporary tree for a Git revision.

## `cmd_sync`

Preview, check, or apply the proposed issue mirror.

## `Stack`

A record's pull requests and the pull requests of the records it requires.

## `Tracked`

What a schema-bound frontmatter record says about its tracking.

## `goal_issue_desired`

The desired state of each goal's own issue, closed when every criterion holds.

## `tracked_records`

Each schema-bound frontmatter record with its issue, pull requests, and requires.

## `backed_issue_numbers`

Collect every issue number that a synced record names.

## `record_stacks`

A stack for each record that lists a pull request.

## `feature_desired`

One desired issue for a feature record: open while planned, closed once shipped.

## `confirmable`

Closed issues whose bot comments must be read to confirm a "met at" comment.

## `BLOCKED_BEGIN`

Opening marker of the generated "Blocked by" section.

## `BLOCKED_END`

Closing marker of the generated "Blocked by" section.

## `set_blocked_by`

Rewrite the generated "Blocked by" section of an issue body.

## `referenced_numbers`

Issue numbers a commit message names by reference or closing keyword.

## `branch_numbers`

Issue numbers a branch name carries as `issue-<n>`.

## `closing_numbers`

Issue numbers a pull request body closes in the repository.

## `edited_steps`

The plan steps whose frontmatter lines a pull request's diff changes, so `contested-step` sees two pull requests that edit one step.

## `relanded_numbers`

Pull request numbers a pull request body says it re-lands (`Re-lands #n`), so a stranded pull request whose work reached the trunk again is not reported.

## `GitHub.pulls`

The open pull requests, with their bases, heads, closing intent, body references and markers, and, given the plan paths, the plan steps each one edits.

## `GitHub.closed_pulls`

The recently closed pull requests, each merged stacked one marked reachable from the trunk or not.

## `GitHub.merged_pulls`

The base branch of each listed pull request that merged.

## `GitHub.branches`

The names of the repository's branches, which mark an issue `status: in progress`.

## `decision_desired`

One desired item per decision, tracking the issue its question names.

## `GitHub.comments`

Every comment on one issue.

## `GitHub.with_comments`

The snapshot with comments read for the named issues.

## `unrecorded_pr_diagnostics`

W019 for each plan step that landed, by its results or its closed issue, and names no `pr`.
