---
symbols:
  BOT:
    id: symbol:ubiq.tracking.github.BOT
    feature: github-sync
    term: BOT
    scenarios: [tests/test_sync.py::test_marker_from_untrusted_author_is_ignored_but_listed_issue_is_trusted]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  MARKER_RE:
    id: symbol:ubiq.tracking.github.MARKER_RE
    feature: github-sync
    term: MARKER RE
    scenarios: [tests/test_sync.py::test_markdown_examples_in_a_generated_issue_are_not_markers]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  Action:
    id: symbol:ubiq.tracking.github.Action
    feature: github-sync
    term: Action
    scenarios: [tests/test_sync.py::test_apply_creates_an_issue_and_skips_noop_and_warn]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  Issue:
    id: symbol:ubiq.tracking.github.Issue
    feature: github-sync
    term: Issue
    scenarios: [tests/test_sync.py::test_snapshot_pages_and_drops_pull_requests]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  Pull:
    id: symbol:ubiq.tracking.github.Pull
    feature: github-sync
    term: Pull
    scenarios: [tests/test_part_of.py::test_create_then_attach_in_one_apply]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  Transport:
    id: symbol:ubiq.tracking.github.Transport
    feature: github-sync
    term: Transport
    scenarios: [tests/test_rate_limit.py::test_a_rate_limit_403_names_the_quota_and_the_reset_time]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  has_proof_comment:
    id: symbol:ubiq.tracking.github.has_proof_comment
    feature: met-at-backfill
    term: has proof comment
    scenarios: [tests/test_sync.py::test_proof_comments_are_paginated_and_only_bot_comments_count]
    params:
      type: object
      additionalProperties: false
      properties:
        comment: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        comments: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Issue]"}
      required: ["comment", "comments"]
    result: {"type": "boolean", "x-python-type": "bool"}
    errors: false
  urllib_transport:
    id: symbol:ubiq.tracking.github.urllib_transport
    feature: github-sync
    term: urllib transport
    scenarios: [tests/test_rate_limit.py::test_a_rate_limit_403_names_the_quota_and_the_reset_time]
    params:
      type: object
      additionalProperties: false
      properties:
        method: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        url: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        token: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        payload: {"x-python-kind": "positional-or-keyword", "x-python-type": "dict | None", "x-python-default": "None"}
      required: ["method", "url", "token"]
    result: {"x-python-type": "Any"}
    errors: {"type": "string", "enum": ["OSError"]}
  SharedReads:
    id: symbol:ubiq.tracking.github.SharedReads
    feature: github-sync
    term: SharedReads
    scenarios: [tests/test_sync.py::test_the_base_and_head_checks_of_one_job_read_github_once, tests/test_concurrent_reads.py::test_two_threads_that_share_reads_ask_github_once_for_one_url]
    params:
      type: object
      additionalProperties: false
      properties:
        path: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "Path"}
        transport: {"x-python-kind": "positional-or-keyword", "x-python-type": "Transport", "x-python-default": "urllib_transport"}
      required: ["path"]
    result: {}
    errors: false
  SharedReads.save:
    id: symbol:ubiq.tracking.github.SharedReads.save
    feature: github-sync
    term: SharedReads save
    scenarios: [tests/test_sync.py::test_the_base_and_head_checks_of_one_job_read_github_once]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {"type": "null", "x-python-type": "None"}
    errors: {"type": "string", "enum": ["OSError"]}
  Fetch:
    id: symbol:ubiq.tracking.github.Fetch
    feature: github-sync
    term: Fetch
    scenarios: [tests/test_sync.py::test_a_read_sends_the_stored_etag_and_a_304_answers_from_the_stored_body]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  urllib_fetch:
    id: symbol:ubiq.tracking.github.urllib_fetch
    feature: github-sync
    term: urllib fetch
    scenarios: [tests/test_sync.py::test_urllib_fetch_sends_if_none_match_and_reads_a_304_as_unmodified]
    params:
      type: object
      additionalProperties: false
      properties:
        url: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        token: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        etag: {"x-python-kind": "positional-or-keyword", "x-python-type": "str | None", "x-python-default": "None"}
      required: ["url", "token"]
    result: {"x-python-type": "tuple[bool, Any, str | None]"}
    errors: {"type": "string", "enum": ["OSError"]}
  ETagReads:
    id: symbol:ubiq.tracking.github.ETagReads
    feature: github-sync
    term: ETagReads
    scenarios: [tests/test_sync.py::test_a_stored_body_is_never_served_without_a_304_for_it, tests/test_sync.py::test_each_page_of_a_paginated_read_has_its_own_etag, tests/test_concurrent_reads.py::test_conditional_reads_keep_their_replies_and_counts_right_under_threads]
    params:
      type: object
      additionalProperties: false
      properties:
        path: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "Path"}
        transport: {"x-python-kind": "positional-or-keyword", "x-python-type": "Transport", "x-python-default": "urllib_transport"}
        fetch: {"x-python-kind": "positional-or-keyword", "x-python-type": "Fetch", "x-python-default": "urllib_fetch"}
      required: ["path"]
    result: {}
    errors: false
  ETagReads.save:
    id: symbol:ubiq.tracking.github.ETagReads.save
    feature: github-sync
    term: ETagReads save
    scenarios: [tests/test_sync.py::test_the_store_survives_a_run_holds_no_token_and_keeps_only_what_a_complete_run_read]
    params:
      type: object
      additionalProperties: false
      properties:
        complete: {"x-python-kind": "positional-or-keyword", "type": "boolean", "x-python-type": "bool", "x-python-default": "True"}
    result: {"type": "null", "x-python-type": "None"}
    errors: false
  READ_WORKERS:
    id: symbol:ubiq.tracking.github.READ_WORKERS
    feature: github-sync
    term: READ WORKERS
    scenarios: [tests/test_concurrent_reads.py::test_the_number_of_workers_is_one_validated_setting]
    value: 4
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  MAX_READ_WORKERS:
    id: symbol:ubiq.tracking.github.MAX_READ_WORKERS
    feature: github-sync
    term: MAX READ WORKERS
    scenarios: [tests/test_concurrent_reads.py::test_the_number_of_workers_is_one_validated_setting]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {}
    errors: false
  read_workers:
    id: symbol:ubiq.tracking.github.read_workers
    feature: github-sync
    term: read workers
    scenarios: [tests/test_concurrent_reads.py::test_the_number_of_workers_is_one_validated_setting]
    params:
      type: object
      additionalProperties: false
      properties:
        value: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
      required: ["value"]
    result: {"type": "integer", "x-python-type": "int"}
    errors: {"type": "string", "enum": ["ValueError"]}
  GitHub:
    id: symbol:ubiq.tracking.github.GitHub
    feature: github-sync
    term: GitHub
    scenarios: [tests/test_sync.py::test_snapshot_pages_and_drops_pull_requests, tests/test_concurrent_reads.py::test_reads_through_the_pool_give_the_same_result_and_requests_for_every_allowed_size]
    params:
      type: object
      additionalProperties: false
      properties:
        repo: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
        token: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str", "x-python-default": "''"}
        transport: {"x-python-kind": "positional-or-keyword", "x-python-type": "Transport", "x-python-default": "urllib_transport"}
        pause: {"x-python-kind": "positional-or-keyword", "type": "number", "x-python-type": "float", "x-python-default": "1.0"}
        workers: {"x-python-kind": "positional-or-keyword", "type": "integer", "x-python-type": "int", "x-python-default": "1"}
      required: ["repo"]
    result: {}
    errors: false
  GitHub.snapshot:
    id: symbol:ubiq.tracking.github.GitHub.snapshot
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
  GitHub.with_sub_issues:
    id: symbol:ubiq.tracking.github.GitHub.with_sub_issues
    feature: github-sync
    term: GitHub with sub issues
    scenarios: [tests/test_plan_issue.py::test_the_sync_reads_the_sub_issues_of_the_plan_issue_it_found_by_its_marker]
    params:
      type: object
      additionalProperties: false
      properties:
        snapshot: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Sequence[Issue]"}
        parents: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[int]"}
      required: ["snapshot", "parents"]
    result: {"type": "array", "x-python-type": "list[Issue]"}
    errors: {"type": "string", "enum": ["OSError"]}
  GitHub.branches:
    id: symbol:ubiq.tracking.github.GitHub.branches
    feature: github-sync
    term: GitHub branches
    scenarios: [tests/test_status_labels.py::test_branches_pages]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {"type": "array", "x-python-type": "list[str]"}
    errors: {"type": "string", "enum": ["OSError"]}
  GitHub.open_heads:
    id: symbol:ubiq.tracking.github.GitHub.open_heads
    feature: github-sync
    term: GitHub open heads
    scenarios: [tests/test_collisions.py::test_two_pull_requests_adding_the_same_code_are_reported_with_both_numbers]
    params:
      type: object
      additionalProperties: false
      properties: {}
    result: {"type": "array", "x-python-type": "list[Pull]"}
    errors: {"type": "string", "enum": ["OSError"]}
  GitHub.pulls:
    id: symbol:ubiq.tracking.github.GitHub.pulls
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
    id: symbol:ubiq.tracking.github.GitHub.closed_pulls
    feature: github-sync
    term: GitHub closed pulls
    scenarios: [tests/test_pr_evidence.py::test_closed_pulls_reads_reachability_from_the_compare_status, tests/test_landed_steps.py::test_a_sync_reads_whether_a_stacked_pull_request_reached_the_trunk_only_when_that_decides_something]
    params:
      type: object
      additionalProperties: false
      properties:
        pages: {"x-python-kind": "positional-or-keyword", "type": "integer", "x-python-type": "int", "x-python-default": "CLOSED_PULL_PAGES"}
        used: {"x-python-kind": "positional-or-keyword", "x-python-type": "Callable[[Sequence[Pull]], Collection[int]] | None", "x-python-default": "None"}
      required: []
    result: {"type": "array", "x-python-type": "list[Pull]"}
    errors: {"type": "string", "enum": ["OSError"]}
  GitHub.merged_pulls:
    id: symbol:ubiq.tracking.github.GitHub.merged_pulls
    feature: plan-records
    term: GitHub merged pulls
    scenarios: [tests/test_plan_records.py::test_merge_into_trunk_is_drift_without_step_proof, tests/test_sync.py::test_a_listed_pull_request_in_the_closed_list_costs_no_read_of_its_own]
    params:
      type: object
      additionalProperties: false
      properties:
        numbers: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[int]"}
        closed: {"x-python-kind": "positional-or-keyword", "type": "array", "x-python-type": "Iterable[Pull]", "x-python-default": "()"}
      required: ["numbers"]
    result: {"type": "object", "x-python-type": "dict[int, str]"}
    errors: {"type": "string", "enum": ["OSError"]}
  GitHub.issue:
    id: symbol:ubiq.tracking.github.GitHub.issue
    feature: plan-records
    term: GitHub issue
    scenarios: [tests/test_landed_steps.py::test_w019_reports_a_proved_step_and_one_whose_issue_closed_that_name_no_pr]
    params:
      type: object
      additionalProperties: false
      properties:
        number: {"x-python-kind": "positional-or-keyword", "type": "integer", "x-python-type": "int"}
      required: ["number"]
    result: {"x-python-type": "dict | None"}
    errors: {"type": "string", "enum": ["OSError"]}
  GitHub.pull_files:
    id: symbol:ubiq.tracking.github.GitHub.pull_files
    feature: plan-records
    term: GitHub pull files
    scenarios: [tests/test_landed_steps.py::test_record_prs_names_the_stack_layer_that_wrote_the_steps_lines]
    params:
      type: object
      additionalProperties: false
      properties:
        number: {"x-python-kind": "positional-or-keyword", "type": "integer", "x-python-type": "int"}
      required: ["number"]
    result: {"x-python-type": "Iterator[Any]"}
    errors: {"type": "string", "enum": ["OSError"]}
  GitHub.commit_pulls:
    id: symbol:ubiq.tracking.github.GitHub.commit_pulls
    feature: plan-records
    term: GitHub commit pulls
    scenarios: [tests/test_landed_steps.py::test_record_prs_falls_back_to_the_pull_request_that_cited_the_steps_tests]
    params:
      type: object
      additionalProperties: false
      properties:
        sha: {"x-python-kind": "positional-or-keyword", "type": "string", "x-python-type": "str"}
      required: ["sha"]
    result: {"type": "array", "x-python-type": "list[Pull]"}
    errors: {"type": "string", "enum": ["OSError"]}
  GitHub.comments:
    id: symbol:ubiq.tracking.github.GitHub.comments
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
    id: symbol:ubiq.tracking.github.GitHub.with_comments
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
    id: symbol:ubiq.tracking.github.GitHub.apply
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
  referenced_numbers:
    id: symbol:ubiq.tracking.github.referenced_numbers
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
    id: symbol:ubiq.tracking.github.branch_numbers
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
    id: symbol:ubiq.tracking.github.closing_numbers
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
  relanded_numbers:
    id: symbol:ubiq.tracking.github.relanded_numbers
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
  edited_steps:
    id: symbol:ubiq.tracking.github.edited_steps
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
---

# github.py

## `BOT`

The login of the workflow bot, the only author whose markers and proof comments count.

## `MARKER_RE`

The record marker that a generated issue or a pull request body carries.

## `Action`

One planned change or finding, as `sync.plan` returns it and `GitHub.apply` performs it.

## `Issue`

One issue or comment as the REST API returns it.

## `Pull`

One pull request as `GitHub.pulls` or `GitHub.closed_pulls` reads it.

## `Transport`

The call that sends one REST request: method, URL, token, and JSON payload.

## `urllib_transport`

The default transport, which names the quota left and its reset time when GitHub refuses for its rate limit.

## `has_proof_comment`

Whether an issue already has a closing comment that states the same proof, so it is posted once.

## `SharedReads`

A transport that keeps GET replies in a file, so the base and head checks of `sync-check` read GitHub once.

## `SharedReads.save`

Writes the replies to the file when the run read anything new.

## `Fetch`

A conditional read of one URL: it takes the URL, the token and the stored ETag, and returns whether the reply changed, its body and its ETag.

## `urllib_fetch`

The default `Fetch`: a GET that sends `If-None-Match`, reads a 304 as unchanged, and names the quota left and its reset time when GitHub refuses for its rate limit.

## `ETagReads`

A transport that keeps each GET reply with its ETag in a gzipped file, sends the ETag back on the next read of the URL, and answers a 304 from the kept body, which costs no rate limit.

## `ETagReads.save`

Writes the kept replies to the file: only those a complete run read, or all of them after a run that stopped early. It does not rewrite an unchanged file.

## `READ_WORKERS`

How many GitHub reads run at once by default: 4, small because GitHub asks for requests one after another.

## `MAX_READ_WORKERS`

The most reads `UBIQ_GITHUB_WORKERS` may ask for at once: 8.

## `read_workers`

How many GitHub reads run at once, from `UBIQ_GITHUB_WORKERS`: 4 when it is unset, 1 to read one after another, and an error outside 1 to 8.

## `GitHub`

GitHub issue adapter with an injectable transport. Given `workers` above 1, the reads that cost one request per issue or pull request run that many at a time; lists and writes never do.

## `GitHub.snapshot`

Read all issue pages, excluding pull requests.

## `GitHub.with_sub_issues`

Read the sub-issues of each named parent, and each sub-issue that the issue list omits, into a snapshot.

## `GitHub.branches`

The names of the repository's branches, which mark an issue `status: in progress`.

## `GitHub.open_heads`

The number, head commit, and base commit of each open pull request, from one list call.

## `GitHub.pulls`

The open pull requests, with their bases, heads, closing intent, body references and markers, and, given the plan paths, the plan steps each one edits.

## `GitHub.closed_pulls`

The recently closed pull requests, each merged stacked one marked reachable from the trunk or not. Given `used`, only the ones it names are marked, and only those cost a compare read.

## `GitHub.merged_pulls`

The base branch of each listed pull request that merged, read from the closed pull requests when they hold it.

## `GitHub.issue`

One issue, or none when it is not in the repository.

## `GitHub.pull_files`

The files a pull request changes, with their patches.

## `GitHub.commit_pulls`

The pull requests that GitHub associates with a commit.

## `GitHub.comments`

Every comment on one issue.

## `GitHub.with_comments`

The snapshot with comments read for the named issues.

## `GitHub.apply`

Perform planned writes and record completed actions.

## `referenced_numbers`

Issue numbers a commit message names by reference or closing keyword.

## `branch_numbers`

Issue numbers a branch name carries as `issue-<n>`.

## `closing_numbers`

Issue numbers a pull request body closes in the repository.

## `relanded_numbers`

Pull request numbers a pull request body says it re-lands (`Re-lands #n`), so a stranded pull request whose work reached the trunk again is not reported.

## `edited_steps`

The plan steps whose frontmatter lines a pull request's diff changes, so `contested-step` sees two pull requests that edit one step.
