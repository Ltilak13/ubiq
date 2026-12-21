---
name: restate-and-split
status: active
issue: 945
steps:
  restate-criteria:
    issue: 186
    priority: P2
    requires: []
    moved_from:
      plan: no-code-dogfood
      step: restate-criteria
      reason: rescoped
      description: The restating of every goal's criteria is this plan's scope, and its per-goal steps are here. Step criterion-scenarios, which it waited on, is done.
  criteria-without-route:
    issue: 578
    priority: P1
    requires: []
    moved_from:
      plan: simplification-2
      step: criteria-without-route
      reason: rescoped
      description: Deciding how each open criterion gets a route to proof is this plan's scope, and its per-goal steps are here.
  route-checked-examples:
    requires: []
    advances:
      - {goal: checked-examples-goal, criterion: AC1}
      - {goal: checked-examples-goal, criterion: AC2}
      - {goal: checked-examples-goal, criterion: AC3}
      - {goal: checked-examples-goal, criterion: AC4}
      - {goal: checked-examples-goal, criterion: AC5}
  route-code-records:
    requires: []
    branch: claude/cool-galileo-23jary-route-code-records
    base: claude/cool-galileo-23jary-activate-restate
    pr: 940
    status: done
    review:
      by: "Ltilak13"
      note: "Routes code records AC4 (deferred) and AC9 (partial, citing the interaction, impact, breakage, collision, and conflict tests)."
      at: 16656ba8a283b71f960b741a867d8419b784c6de
      date: 2026-12-19
      untestable: "The step's outcome is the route each criterion takes, a judgment of the evidence against its acceptance text; the criteria's own citations are the proof."
    advances:
      - {goal: code-records-goal, criterion: AC4}
      - {goal: code-records-goal, criterion: AC9}
  route-composable-knowledge:
    requires: []
    branch: claude/cool-galileo-23jary-route-composable-knowledge
    base: claude/cool-galileo-23jary-route-no-code-spec
    pr: 936
    status: done
    review:
      by: "Ltilak13"
      note: "Routes composable knowledge AC11 (checks) and AC3, AC5, AC7, AC8, AC9, and AC12 (partial)."
      at: 16656ba8a283b71f960b741a867d8419b784c6de
      date: 2026-12-19
      untestable: "The step's outcome is the route each criterion takes, a judgment of the evidence against its acceptance text; the criteria's own citations are the proof."
    advances:
      - {goal: composable-knowledge-goal, criterion: AC3}
      - {goal: composable-knowledge-goal, criterion: AC5}
      - {goal: composable-knowledge-goal, criterion: AC7}
      - {goal: composable-knowledge-goal, criterion: AC8}
      - {goal: composable-knowledge-goal, criterion: AC9}
      - {goal: composable-knowledge-goal, criterion: AC11}
      - {goal: composable-knowledge-goal, criterion: AC12}
  route-domain-schema:
    requires: []
    advances:
      - {goal: domain-schema-goal, criterion: AC1}
      - {goal: domain-schema-goal, criterion: AC3}
      - {goal: domain-schema-goal, criterion: AC5}
      - {goal: domain-schema-goal, criterion: AC7}
      - {goal: domain-schema-goal, criterion: AC8}
      - {goal: domain-schema-goal, criterion: AC9}
      - {goal: domain-schema-goal, criterion: AC10}
  route-human-agent-readability:
    requires: []
    branch: claude/cool-galileo-23jary-route-readability
    base: claude/cool-galileo-23jary-route-code-records
    pr: 939
    status: done
    review:
      by: "Ltilak13"
      note: "Routes human and agent readability AC8 (checks), AC9 and AC10 (partial), and AC11 (deferred)."
      at: 16656ba8a283b71f960b741a867d8419b784c6de
      date: 2026-12-19
      untestable: "The step's outcome is the route each criterion takes, a judgment of the evidence against its acceptance text; the criteria's own citations are the proof."
    advances:
      - {goal: human-agent-readability-goal, criterion: AC10}
      - {goal: human-agent-readability-goal, criterion: AC11}
  route-no-code-spec:
    requires: []
    branch: claude/cool-galileo-23jary-route-no-code-spec
    base: claude/cool-galileo-23jary-route-ubiquitous-meaning
    pr: 937
    status: done
    review:
      by: "Ltilak13"
      note: "Routes no-code spec AC1, AC3, AC5, AC7, AC8, AC10, and AC11 (partial) and AC9 (deferred)."
      at: 16656ba8a283b71f960b741a867d8419b784c6de
      date: 2026-12-19
      untestable: "The step's outcome is the route each criterion takes, a judgment of the evidence against its acceptance text; the criteria's own citations are the proof."
    advances:
      - {goal: no-code-spec-goal, criterion: AC1}
      - {goal: no-code-spec-goal, criterion: AC3}
      - {goal: no-code-spec-goal, criterion: AC5}
      - {goal: no-code-spec-goal, criterion: AC7}
      - {goal: no-code-spec-goal, criterion: AC8}
      - {goal: no-code-spec-goal, criterion: AC9}
      - {goal: no-code-spec-goal, criterion: AC10}
      - {goal: no-code-spec-goal, criterion: AC11}
  route-quick-adoption:
    requires: []
    advances:
      - {goal: quick-adoption-goal, criterion: AC1}
      - {goal: quick-adoption-goal, criterion: AC2}
      - {goal: quick-adoption-goal, criterion: AC3}
      - {goal: quick-adoption-goal, criterion: AC5}
  route-safe-adoption-evolution:
    requires: []
    advances:
      - {goal: safe-adoption-evolution-goal, criterion: AC1}
      - {goal: safe-adoption-evolution-goal, criterion: AC6}
  route-ubiquitous-meaning:
    requires: []
    branch: claude/cool-galileo-23jary-route-ubiquitous-meaning
    base: claude/cool-galileo-23jary-route-readability
    pr: 938
    status: done
    review:
      by: "Ltilak13"
      note: "Routes ubiquitous meaning AC1 and AC2 (partial) and AC3 (deferred)."
      at: 16656ba8a283b71f960b741a867d8419b784c6de
      date: 2026-12-19
      untestable: "The step's outcome is the route each criterion takes, a judgment of the evidence against its acceptance text; the criteria's own citations are the proof."
    advances:
      - {goal: ubiquitous-meaning-goal, criterion: AC1}
      - {goal: ubiquitous-meaning-goal, criterion: AC2}
      - {goal: ubiquitous-meaning-goal, criterion: AC3}
  route-work-tracking:
    requires: []
    advances:
      - {goal: work-tracking-goal, criterion: AC1}
      - {goal: work-tracking-goal, criterion: AC2}
      - {goal: work-tracking-goal, criterion: AC4}
      - {goal: work-tracking-goal, criterion: AC5}
      - {goal: work-tracking-goal, criterion: AC9}
  frontmatter-comment-check:
    requires: []
  shared-test-helpers:
    issue: 555
    priority: P3
    requires: []
    moved_from:
      plan: simplification-2
      step: shared-test-helpers
      reason: rescoped
      description: A large cleanup of the tests that waits for the criteria work here, so it moves out of plan simplification-2.
  scripts-into-cli:
    issue: 558
    priority: P3
    requires: []
    moved_from:
      plan: simplification-2
      step: scripts-into-cli
      reason: rescoped
      description: A large change to the command surface, so it moves out of plan simplification-2.
  split-spec-and-sync-docs:
    issue: 572
    priority: P3
    requires: []
    moved_from:
      plan: simplification-2
      step: split-spec-and-sync-docs
      reason: rescoped
      description: A large rewrite of two reference documents, so it moves out of plan simplification-2.
---

# Plan: restate the criteria, and the large steps

Every goal criterion needs a route to proof: a test or a tagged scenario that a run can pass or
fail, or, where no test can decide it, a recorded review that says why. Today most criteria have
none. Of 119 criteria on this branch, 44 are `unassessed` with no `scenario`, `checks`, or
`assessed_in`, and 11 are `partial`. No criterion is `met`, so most open criterion issues cannot close by
a run ([`criteria-without-route`](#criteria-steps)).

The owner settled the plan's scope on 2026-12-14 and asked for a prototype of it, so it is `active`
([prototype a proposed plan](README.md#prototype-a-proposed-plan)). Its steps carry no `pr` and no
`checks` until a step starts.

## Criteria steps

`restate-criteria` and `criteria-without-route` are the two umbrella steps. They keep the issues they
had, #186 and #578, and say what is decided: for each goal, which criteria become tests or scenarios, which are deferred,
and which keep a review. The goal steps below carry the work. As with the
[record index steps](simplification-2.md#record-index-steps) of plan [simplification-2](simplification-2.md), their
`requires` stay empty and the umbrella steps are done when every goal step is.

- `restate-criteria`: Restate the other goals' criteria as scenarios, keeping judged criteria only where no scenario can accept them (#186). Its prerequisite, step `criterion-scenarios` of plan [no-code-dogfood](no-code-dogfood.md), is done, so it no longer lists a `requires`.
- `criteria-without-route`: Most open criterion issues cannot be closed by a run. Of the 61 open issues on 2026-12-12, 36 track goal criteria that are `unassessed` (30) or `partial` (6) with no `checks:` and no `scenario: true`. The route that remains is a `met` review, and no criterion has one: 0 of 119 criteria are `met`, and `review_freshness.py` prints "no met criteria". W012 names 18 of the 36. Each sync run on `main` also prints five `needs attention` notes for proved steps whose criterion nobody reassessed (work-tracking AC6 twice, human-agent-readability AC8, domain-schema AC2 and AC4). Nine gaps read "Criterion needs a recorded review against its acceptance text". Decide for each goal whether to defer its criteria, restate them as tests (step `restate-criteria` of plan [no-code-dogfood](no-code-dogfood.md), #186), or review them, and reassess the five criteria that the notes name.

The prototype's decisions for five goals, which the umbrella steps record until the owner signs them: checked examples defers all five criteria, because no plan step builds a layer of it; domain schema leaves AC1, AC3, AC5, AC7, and AC9 partial and defers AC8 and AC10; quick adoption needs no change, since its criteria are routed; safe adoption and evolution leaves AC1 and AC6 partial; work tracking keeps AC1, AC2, and AC4 on `checks:`, AC5 partial, and AC9 waiting on the planned feature `pr-body-check`.

A goal step restates the criteria it names in `advances`, and no others. Each criterion becomes a test or tagged
scenario that its goal cites, or, where no test can decide it, a `met` review that says why
([goal evidence policy](../policies/goal-evidence.md)). An agent never signs a review, so each step ends at the review the
owner signs. A step gets `checks:` in the pull request that starts its work.

- `route-checked-examples`: Route AC1 to AC5 of the [checked examples goal](../goals/checked-examples-goal.md). AC1 and AC2 are tests of a fence that declares reference patterns and of a fence bound to a source region; AC3 is a test of the evidence record for a fence; AC4 is a test of the query; AC5 is the recorded run on an agent-configuration repository, which decides whether AC2 and AC3 are scheduled. No plan step builds any of the layers, and AC5 measures what AC1 reports, so the prototype proposes all five `deferred`, each with the test that would schedule it.
- `route-code-records`: Route AC4 and AC9 of the [code records goal](../goals/code-records-goal.md). AC4 is a failing and then passing run for one diagnostic that a record defines; no plan step builds the rule engine yet, so the prototype proposes it `deferred`. AC9 is a test of the interactions derived from shared symbols, keys, codes, and record kinds, and of the collisions between open pull requests; the prototype cites the tests of all but record kinds, which no code derives yet, so AC9 is `partial`.
- `route-composable-knowledge`: Route AC3, AC5, AC7, AC8, AC9, AC11, and AC12 of the [composable knowledge goal](../goals/composable-knowledge-goal.md). AC3 is a test that overlap reports the same clusters on both surveyed repositories. AC5, AC7, AC8, and AC9 name implementation evidence and a review: the tests cover typed relationships, relationship semantics, and cycle and completion rules, and the review stays only where the criterion judges the maintainer's extractions. AC11 and AC12 are tests of the installed-directory collision and of a field link into an installed skill. The prototype cites tests for AC11, whose collision is fixed, and leaves the rest partial: the personal survey test skips in CI (AC3), an extraction keeps the maintainer's review (AC5), edges from a list of mappings report the first item's line (AC7), three of the six relationships have no records (AC8), no relationship declares a completion condition (AC9), and an installed field link's value is not compared (AC12).
- `route-domain-schema`: Route AC1, AC3, AC5, AC7, AC8, AC9, and AC10 of the [domain schema goal](../goals/domain-schema-goal.md). Each becomes a test on a fixture repository: the proposal of evidenced domains (AC1), the review before migration (AC3), the record and relationship checks with their quality measures (AC5), maintenance that does not reclassify silently (AC7), migration that keeps content, identities, aliases, and references (AC8), the multi-domain cases (AC9), and staged candidates (AC10). The numerical coverage targets and the representative repositories are set when each test is designed. The prototype finds discovery, the non-destructive init, coverage, drift, and integrity checks built in part, so it leaves AC1, AC3, AC5, AC7, and AC9 partial, each with the test that would move it to `checks:`, and proposes AC8 and AC10 `deferred`, because no step builds a migration or tells a staged change from a promoted one.
- `route-human-agent-readability`: Route AC10 and AC11 of the [human and agent readability goal](../goals/human-agent-readability-goal.md). AC10 is a test that a generated view in a hand-edited file changes only when the records it renders change; AC11 is a test of the language server's hover and go-to-definition, and needs the server to exist first. The prototype leaves AC10 partial, because a record map links cited tests by line number and so changes when a test file does, and proposes AC11 `deferred`, because nothing schedules the server.
- `route-no-code-spec`: Route AC1, AC3, AC5, AC7, AC8, AC9, AC10, and AC11 of the [no-code spec goal](../goals/no-code-spec-goal.md). Each becomes a test of the check the criterion names: a named check per fact kind (AC1), the field link that declares its field (AC3), the controlled vocabulary and its Vale export (AC5), the worked example in CI (AC7), the stale generated file or section (AC8), the section that should be its own record (AC9), the agentless change from a Markdown edit through its checks (AC10), and the reader of each schema field (AC11). The prototype finds each criterion built in part, so it leaves AC1, AC3, AC5, AC7, AC8, AC10, and AC11 partial, each with the test that would move it to `checks:`, and proposes AC9 `deferred`, because no step builds its check.
- `route-quick-adoption`: Route AC1, AC2, AC3, AC5 of the [quick adoption goal](../goals/quick-adoption-goal.md). AC1 is a test that adding a skill touches at most two files; AC2 is a test of the short upgrade path of maintain-ubiq; AC3 is a test of the install with only the parsing dependencies; AC5 is the end-to-end measure of time, commands, and files, with a budget that fails CI. The goal already routes all four, so this step changes no goal: AC1 and AC5 cite the tests that decide them in `checks:`, and AC2 and AC3 stay `partial`, AC2 until the owner records a review of the procedures that an agent follows, AC3 until the first release is on PyPI.
- `route-safe-adoption-evolution`: Route AC1 and AC6 of the [safe adoption and evolution goal](../goals/safe-adoption-evolution-goal.md). AC1 is a test on an adopting fixture that keeps observed facts apart from uncertain classifications, with the owner's review of the real repository; AC6 is a test that two repositories with different domains adopt the method without a shared taxonomy. The prototype finds each built in part, so it leaves AC1 and AC6 partial: discovery keeps uncertain assets as proposals, and one `init` adopts five layouts, but no test keeps an unreviewed classification out of the records or compares two repositories of different domains.
- `route-ubiquitous-meaning`: Route AC1, AC2, and AC3 of the [ubiquitous meaning goal](../goals/ubiquitous-meaning-goal.md). Each would be a test: the term to symbol link found through an index and the report of a dead link (AC1), the rename that fails the check and names both places (AC2), and the homonym and synonym report between two repositories (AC3). The code vocabulary question, [#141](https://github.com/Ltilak13/ubiq/issues/141), is answered by [decision 0014](../decisions/0014-identifier-vocabulary.md), which the [identifier-vocabulary plan](identifier-vocabulary.md) builds. The prototype leaves AC1 and AC2 partial, citing the symbol-record check that reports a record whose symbol is gone, and proposes AC3 `deferred` until the term-to-symbol link exists.
- `route-work-tracking`: Route AC1, AC2, AC4, AC5, and AC9 of the [work tracking goal](../goals/work-tracking-goal.md). AC1, AC2, AC4, and AC5 are partial with evidence that no reviewer has checked, so each cites the tests that decide it and goes to the owner's review; AC9 is a test of the pull request description report, which never fails a check. The goal already cites the tests that decide AC1, AC2, and AC4 in `checks:`, and AC9 waits on the planned feature [pr-body-check](../../src/ubiq/features/pr-body-check.md), which no code builds, so it keeps its `requires` and gets its tests with that feature. The prototype adds the nightly drift test to AC5's support and leaves it partial.

### Criteria that no goal step routes

Another plan already advances these criteria, so no step here lists them:

- Work tracking AC6 (partial) and AC11 to AC13 (unrouted) are advanced by steps of plans [decision-queue](decision-queue.md), [frontmatter-tracking](done/frontmatter-tracking.md), and [init-apply](done/init-apply.md); AC11 to AC13 wait on `decision-queue`.
- Domain schema AC2 and AC4 (proved steps of plan [schema-authoring](schema-authoring.md)) and AC6 (plan [trials](trials.md)).
- Human and agent readability AC8 and AC9, and quick adoption AC4, are advanced by proved steps of plans [frontmatter-tracking](done/frontmatter-tracking.md) and [simplification-2](simplification-2.md). Each is a reassessment of a criterion whose proof exists, which the sync reports as `needs-attention`, not new work. Step `route-human-agent-readability` routes AC8, whose proof exists, and AC9, whose proof covers only decisions and plans, so it stays partial.

## Check frontmatter values that a comment cuts

- `frontmatter-comment-check`: A YAML plain scalar that holds a space, `#`, and a character other than a space ends at the `#`, so the rest of the line becomes a comment and ubiq parses a cut-off value without a diagnostic. Open pull request [#751](https://github.com/Ltilak13/ubiq/pull/751) fixed two goal gaps of `docs/goals/no-code-spec-goal.md` that this cut short and added a test of this repository's own records, `tests/test_frontmatter_comments.py`. This step makes it a diagnostic of `ubiq check`, so any user's records get it: it reports a record whose frontmatter plain scalar is followed by whitespace, `#`, and a non-space character. It follows the [schema change workflow](../schema-workflow.md) where it adds a field, and it needs a place in [spec.md](../spec.md#diagnostics). It advances no criterion: none of the goal's criteria names it.

## Large steps

These three steps leave plan [simplification-2](simplification-2.md). Each is large, and each keeps its issue: the sync tracks it by the marker on the issue, so the plan names the issue as `issue` and the step says where it was in `moved_from`, and the sync then rewrites the old marker
([plan records](../spec.md#plan-records)).

- `shared-test-helpers`: Test helpers are copied between modules. `run(*argv)` has five identical copies and `check_json` has five; `check(root, capsys)` has ten definitions; the literal `main(["check", "--root", str(x), "--json"])` appears 71 times in 41 modules. 47 modules import helpers from sibling test modules, such as `from test_ubiq import make_repo` (17 times), which depends on pytest's prepend import mode, and scripts are loaded in three ways. Move `cli`, `check_json`, `git`, `make_repo` and the fake transport to `conftest.py` fixtures or one helper module.
- `scripts-into-cli`: The runner and the proof gates that the docs describe are scripts, so a wheel install does not have them. `cited_checks` in `run_sync_scenarios.py` is the only way to list the tests that records cite, and [github-sync.md](../github-sync.md) and [add-work.md](../agents/add-work.md) make it part of the flow. [cited_test_edits.py](../../scripts/cited_test_edits.py) and [cited_checks_fail_on_base.py](../../scripts/cited_checks_fail_on_base.py) back guarantees that `github-sync.md` states. [review_freshness.py](../../scripts/review_freshness.py) hard-codes `docs/goals/*-goal.md` and has its own git helper, [check_self_adoption.py](../../scripts/check_self_adoption.py) overlaps `ubiq adoption --results --json`, [module_map.py](../../scripts/module_map.py) writes and checks a marked block as `ubiq maps` does, and the `PINNED_DOCS` list in [check_release_docs.py](../../scripts/check_release_docs.py) is copied by hand into `release-version.yml`. This is related to step `reusable-issue-sync` of plan [no-code-dogfood](no-code-dogfood.md). Add a `ubiq` subcommand or flag for the cited list and the two gates, and read the goal glob from the configuration.
- `split-spec-and-sync-docs`: `spec.md` (1,461 lines) and `github-sync.md` (647 lines) mix audiences. In the spec, diagrams, maps and related views sit under "Composition edges", "Invariants" is one paragraph of 52 lines, and "Plan records" and "Decision records" describe this repository's own paths. `github-sync.md` interleaves the reference for an adopter with internals (`_fact_priority`, `FACTS`, `STATUS_PREFIX`), this repository's CI, and history; its stack example names records `sync-github.md` and `requires-links.md` that are not files. [frontmatter-tracking.md](done/frontmatter-tracking.md) carries about 70 lines of per-step narrative with dates and pull request numbers. Split the spec into the core (model, kinds, invariants, diagnostics, output), views, and change review; move the work-tracking record kinds to `github-sync.md`; and keep internals and history out of the adopter reference.

## Not scheduled

This plan does not schedule a formatter, the removal of `state-machine.yaml`, quota work, issues for plans, or the
decision-first rule. Each has its own plan or decision.

## The plan's own issue

The plan names no `issue`. Once it is `active`, the sync opens the plan's issue
([decision 0026](../decisions/0026-sync-opens-plan-issues.md)) and the issues of its steps become sub-issues of it.
