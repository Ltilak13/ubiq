---
name: human-agent-readability-goal
status: active
summary: 'A shared interface for people and agents: finding, understanding, navigating, and correctly using information'
criteria:
  AC1:
    assessment: deferred
    support: []
    gap: "Deferred under the work-in-progress limit in `docs/goals/README.md`: this goal is `proposed`, so no work on it is scheduled. Issue #98 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence."
    issues: [98]
  AC2:
    assessment: deferred
    support: []
    gap: "Deferred under the work-in-progress limit in `docs/goals/README.md`: this goal is `proposed`, so no work on it is scheduled. Issue #99 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence."
    issues: [99]
  AC3:
    assessment: deferred
    support: []
    gap: "Deferred under the work-in-progress limit in `docs/goals/README.md`: this goal is `proposed`, so no work on it is scheduled. Issue #100 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence."
    issues: [100]
  AC4:
    assessment: deferred
    support: []
    gap: "Deferred under the work-in-progress limit in `docs/goals/README.md`: this goal is `proposed`, so no work on it is scheduled. Issue #101 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence."
    issues: [101]
  AC5:
    assessment: deferred
    support: []
    gap: "Deferred under the work-in-progress limit in `docs/goals/README.md`: this goal is `proposed`, so no work on it is scheduled. Issue #102 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence."
    issues: [102]
  AC6:
    assessment: deferred
    support: []
    gap: "Deferred under the work-in-progress limit in `docs/goals/README.md`: this goal is `proposed`, so no work on it is scheduled. Issue #103 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence."
    issues: [103]
  AC7:
    assessment: deferred
    support: []
    gap: "Deferred under the work-in-progress limit in `docs/goals/README.md`: this goal is `proposed`, so no work on it is scheduled. Issue #104 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence."
    issues: [104]
  AC8:
    priority: P2
    checks:
      - tests/test_markdownlint_config.py::test_ci_lints_all_markdown_on_main_and_at_the_top_of_each_pull_request_stack
      - tests/test_adoption_workflow.py::test_adoption_check_is_unfiltered_and_required
      - tests/test_adoption_workflow.py::test_each_required_ci_job_reports_on_every_pull_request_and_skips_below_the_stack_top
      - tests/test_markdownlint_config.py::test_the_agent_edit_hooks_run_the_markdownlint_hook
      - tests/test_markdownlint_config.py::test_the_hook_lints_changed_markdown_through_the_pinned_pre_commit_hook_and_blocks_on_a_finding
      - tests/test_markdownlint_config.py::test_every_relaxed_markdownlint_rule_states_its_reason
  AC9:
    assessment: partial
    priority: P2
    support:
      - feature: decision-records
        implementation:
          path: src/ubiq/decisions.py
          anchor: def index_rows(
        check:
          path: tests/test_reachable_indexes.py
          anchor: def test_every_decision_and_plan_is_reachable_from_the_readme_by_relative_links(
      - feature: plan-records
        implementation:
          path: src/ubiq/plan_index.py
          anchor: def index_rows(
        check:
          path: tests/test_reachable_indexes.py
          anchor: def test_a_stale_plan_list_fails_the_check_and_maps_write_fixes_it(
    gap: "Only decisions and plans are proved reachable from the README by relative links. glossary/contract.md, .ubiq/glossary/domain-modeling.md and .ubiq/glossary/validate-change.md are not reachable that way today, and no check reports a record that only `[[term]]` references or `ubiq.yaml` globs reach."
    missing_checks: "A test that walks relative Markdown links from README.md and finds every record that a `ubiq.yaml` glossary or sync glob selects, which fails today on the three glossary records above."
  AC10:
    assessment: partial
    priority: P3
    support:
      - feature: adoption-scorecard
        implementation:
          path: src/ubiq/adoption.py
          anchor: def render(
        check:
          path: tests/test_adoption.py
          anchor: def test_view_shows_counts_but_stays_stable_across_them(
      - feature: decision-records
        implementation:
          path: src/ubiq/decisions.py
          anchor: def index_rows(
        check:
          path: tests/test_decision_records.py
          anchor: def test_proposing_a_decision_leaves_the_decision_list_unchanged(
      - feature: graph-blocks
        implementation:
          path: src/ubiq/record_maps.py
          anchor: def base(self)
        check:
          path: tests/test_view_baseline.py
          anchor: def test_a_digest_covers_the_facts_not_their_order_or_repeats(
    gap: "A record map links each cited test by line number, such as `tests/test_adoption.py#L87`, so an unrelated edit above that test makes the map stale (W016) and parallel pull requests conflict in it. No check covers the other generated views in hand-edited files, such as the README skill list and the feature sections (#173)."
    missing_checks: "A test that adds an unrelated record, or shifts lines in a cited test file, and asserts that `ubiq maps --write` leaves every generated view in a hand-edited file unchanged."
  AC11:
    assessment: deferred
    support: []
    gap: "Ubiq has no language server: no module, dependency, plan step, or decision builds one, so no test of hover or go to definition can exist. To schedule it, plan the server, set a `priority`, and replace this with the missing checks."

---

# Goal: human and agent usability

This goal defines outcomes and acceptance evidence. It does
not claim that Ubiq currently checks readability or produces Markdown previews.

## Objective

Make each file easy for humans and agents to find, understand, navigate, and
use correctly. Give both audiences the same semantic goals and equal weight
when evaluating changes.

Use the strengths of rendered Markdown and raw Markdown deliberately. A preview
can communicate through visual hierarchy, tables, and diagrams. Source can
communicate through explicit headings, metadata, readable links, and predictable
structure. Both forms must preserve the same meaning, conditions, and authority.

Humans also read source, and agents can consume rendered content. Evaluate the
audience and the reading form separately instead of assigning one form to each.

## The shared editing interface

People and agents edit the same files, so those files are the interface between
them. The format must be programmable: fields a schema validates, and views and
checks that tools generate. It must also be intuitive: prose and diagrams a
person reads and edits without tools. Markdown with frontmatter and Mermaid
meets both today. That is the current choice, not the goal.

[Editing software through Markdown](no-code-spec-goal.md#editing-software-through-markdown)
describes the workflow; this goal judges the interface itself, with the same
care a user interface gets.

The checks run on the files people and agents edit: markdownlint for structure,
Ubiq for links, fields, and diagram accessibility, and Vale for prose where a
repository configures it. AC8–AC10 are scheduled; AC1–AC7 and AC11 stay deferred.

| Environment | Role | Links that open on click |
| --- | --- | --- |
| GitHub | Canonical rendered and raw view | Relative Markdown links. `[[term]]` renders as plain text. |
| Obsidian | Editing | Relative Markdown links. `[[x]]` resolves by file name only, so Ubiq's `[[term]]` and `[[ns:term]]` do not open. |

This repository links a term with a relative Markdown link to its record, which
ubiq checks as a reference. `[[term]]` stays a supported reference for other
repositories.

## Shared outcomes

| Outcome | Human evidence | Agent evidence |
| --- | --- | --- |
| Find the right file | Locate it from its title, purpose, and navigation | Retrieve it from its identity, metadata, and references |
| Understand its meaning | Explain its purpose, scope, and important terms | Answer the same questions with supporting locations |
| Act correctly | Identify prerequisites, conditions, steps, and completion criteria | Identify the same requirements without guessing implicit context |
| Follow relationships | Reach the authoritative definition or required procedure | Resolve the same target and distinguish reference from required reuse |
| Maintain it safely | Make a focused edit with a readable diff | Preserve identity, meaning, and references through the same edit |

Use the same questions and expected answers for both audiences. Measure their
effort separately. Faster reading does not compensate for a wrong answer or a
missed condition.

## Use each reading form well

Start with the file's purpose and scope. Organize sections around the questions
readers need to answer. Keep a condition beside the instruction it controls.
Distinguish examples from requirements and optional details from required steps.

| Construct | Rendered Markdown | Raw Markdown |
| --- | --- | --- |
| Headings and spacing | Show hierarchy and support scanning | Expose section boundaries and useful search targets |
| Lists | Show sequence or parallel choices | Keep order, nesting, and conditions explicit |
| Tables | Compare facts with shared dimensions | Keep cells short enough to read without a wide viewport |
| Links | Use descriptive labels and usable destinations | Keep destinations inspectable and meaning clear without clicking |
| Code fences | Separate examples from prose | Preserve exact syntax and identify the example's language |
| Diagrams | Explain relationships or sequences visually | Provide readable diagram source or an equivalent textual account |
| Frontmatter | Make essential facts accessible when the preview hides metadata | Use named, typed fields with documented meanings |

Choose constructs for the content. A long procedure usually needs a list, while
a comparison benefits from a table. Avoid forcing every file into one layout.
Use meaningful labels and text alternatives so color or spatial position never
carries a required distinction alone.

Declare the Markdown dialect and preview environments used for acceptance.
Check renderer-specific features, including wiki-links, diagrams, and collapsible
sections, in those environments. A fallback must preserve required meaning when
an optional feature cannot render. Hidden comments must not contain instructions
that change the visible procedure.

Keep source readable during line-oriented search and review. Prefer focused
sections, stable headings, and short paragraphs. Avoid decorative markup or
wrapping changes that obscure a substantive edit.

## Keep one authoritative meaning

The [explicit domain models goal](domain-schema-goal.md) owns the division between
structured facts and explanatory prose. This goal adds a usability requirement:
readers must reach those facts from either reading form.

When a preview omits frontmatter, choose a supported way to expose required
facts. A derived display must identify its source and stay synchronized with it.
Do not require authors to maintain two independent copies of the same value.

A [reference](../../glossary/reference.md) must lead to the intended [glossary record](../../glossary/glossary-record.md) in the supported
reading environments. A [term](../../glossary/term.md) keeps its meaning across metadata, prose, and
link labels. Presentation changes must preserve identities and relationships.

The [composable knowledge goal](composable-knowledge-goal.md) owns reuse through a
[shared part](../../glossary/shared-part.md) and a [composition edge](../../glossary/composition-edge.md). Evaluate the reading cost of that
reuse here: readers must know when to follow an included procedure and how to
return to the task. Count required file visits and navigation failures alongside
the reduction in duplicated text.

## Make quality measurable

Choose representative files, tasks, preview environments, and acceptance targets
before changing their layouts. Include a glossary record, a skill with shared
parts, a procedure with conditions, and a document with substantial metadata.
Include long tables, unsupported visual features, and ambiguous labels as
adverse cases.

Report results separately for human and agent readers, and for source and
preview. State the sample size, exclusions, and denominator for every rate.

- Correctness: questions answered correctly out of all agreed questions.
- Completeness: required facts and conditions found out of all required facts
  and conditions for the task.
- Navigation: authoritative targets reached out of all required targets.
- Effort: time, file visits, and search steps for humans; reads and input volume
  for agents. Record the agent and its available tools.
- Parity: conflicting or missing required meanings between source and preview.
- Maintenance: edits that preserve meaning and references out of all sampled
  edits, with independently maintained duplicate facts counted separately.

Use deterministic checks for structural defects that Ubiq can establish.
Keep comprehension assessments separate and report their uncertainty. Passing
a schema or link check alone does not establish readability.

## Acceptance evidence

The goal is achieved when:

1. AC1: Representative files have an agreed set of questions, expected answers, and
   supporting locations shared by human and agent evaluations.
2. AC2: Both audiences meet the agreed correctness, completeness, and navigation
   targets in source and the declared preview environments.
3. AC3: No required fact, condition, or instruction conflicts between the two forms
   in the acceptance sample. Unsupported features preserve required meaning.
4. AC4: Before-and-after examples demonstrate useful layout choices in both forms,
   with measured effort and correctness reported separately.
5. AC5: Metadata displays and alternative presentations trace to their authoritative
   facts, with checks or review evidence that detect drift.
6. AC6: A representative edit preserves identities, references, procedure order, and
   conditions while keeping the source diff readable.
7. AC7: Repeatable checks cover supported structural guarantees and adverse cases.
   Human and agent task results provide separate evidence of comprehension.
8. AC8: Ubiq's Markdown passes markdownlint in CI and in the agent edit hooks,
   and every disabled rule states its reason in the configuration.
9. AC9: Every record is reachable from the README by clicking relative Markdown
   links, on GitHub and in Obsidian, without relying on `[[term]]` resolution.
10. AC10: A generated view inside a hand-edited file changes only when the records
    it renders change, so parallel pull requests that add unrelated records do not
    conflict in it.
11. AC11: In an editor, hovering a `[[term]]` or a record link shows the record's
    description, and go to definition opens the record, through a language server
    that Ubiq provides.

Set numerical targets and the evaluation sample during design. Implementation
choices remain open until the evidence identifies which changes help both
audiences. A new renderer or authoring format needs evidence beyond this goal.

Each evidence diagram shows what a criterion tracks and what evidence its
record cites. The issue links track the work. The criterion's cited tests
decide whether it holds. Refresh these views with `ubiq maps --write`.

<details>
<summary>AC9 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC9 base=7d75b2494fd2 -->
```mermaid
flowchart TD
  accTitle: Does human-agent-readability-goal meet AC9, and what supports it?
  accDescr {
    AC9 is partial.
    Supported by decision-records, which cites tests/test_reachable_indexes.py test_every_decision_and_plan_is_reachable_from_the_readme_by_relative_links.
    Supported by plan-records, which cites tests/test_reachable_indexes.py test_a_stale_plan_list_fails_the_check_and_maps_write_fixes_it.
  }
  goal["human-agent-readability-goal"]
  criterion["AC9 (partial)"]
  feature_1["decision-records"]
  check_1["tests/test_reachable_indexes.py#35;def test_every_decision_and_plan_is_reachable_from_the_readme_by_relative_links("]
  feature_2["plan-records"]
  check_2["tests/test_reachable_indexes.py#35;def test_a_stale_plan_list_fails_the_check_and_maps_write_fixes_it("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_2
  click feature_1 "../../src/ubiq/features/decision-records.md"
  click check_1 "../../tests/test_reachable_indexes.py#L28"
  click feature_2 "../../src/ubiq/features/plan-records.md"
  click check_2 "../../tests/test_reachable_indexes.py#L41"
```

**Open the records**

- [decision-records](../../src/ubiq/features/decision-records.md)
- [tests/test_reachable_indexes.py#def test_every_decision_and_plan_is_reachable_from_the_readme_by_relative_links(](../../tests/test_reachable_indexes.py#L28)
- [plan-records](../../src/ubiq/features/plan-records.md)
- [tests/test_reachable_indexes.py#def test_a_stale_plan_list_fails_the_check_and_maps_write_fixes_it(](../../tests/test_reachable_indexes.py#L41)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC10 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC10 base=d427a38af609 -->
```mermaid
flowchart TD
  accTitle: Does human-agent-readability-goal meet AC10, and what supports it?
  accDescr {
    AC10 is partial.
    Supported by adoption-scorecard, which cites tests/test_adoption.py test_view_shows_counts_but_stays_stable_across_them.
    Supported by decision-records, which cites tests/test_decision_records.py test_proposing_a_decision_leaves_the_decision_list_unchanged.
    Supported by graph-blocks, which cites tests/test_view_baseline.py test_a_digest_covers_the_facts_not_their_order_or_repeats.
  }
  goal["human-agent-readability-goal"]
  criterion["AC10 (partial)"]
  feature_1["adoption-scorecard"]
  check_1["tests/test_adoption.py#35;def test_view_shows_counts_but_stays_stable_across_them("]
  feature_2["decision-records"]
  check_2["tests/test_decision_records.py#35;def test_proposing_a_decision_leaves_the_decision_list_unchanged("]
  feature_3["graph-blocks"]
  check_3["tests/test_view_baseline.py#35;def test_a_digest_covers_the_facts_not_their_order_or_repeats("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_2
  criterion -->|supported by| feature_3
  feature_3 -->|cites| check_3
  click feature_1 "../../src/ubiq/features/adoption-scorecard.md"
  click check_1 "../../tests/test_adoption.py#L87"
  click feature_2 "../../src/ubiq/features/decision-records.md"
  click check_2 "../../tests/test_decision_records.py#L383"
  click feature_3 "../../src/ubiq/features/graph-blocks.md"
  click check_3 "../../tests/test_view_baseline.py#L23"
```

**Open the records**

- [adoption-scorecard](../../src/ubiq/features/adoption-scorecard.md)
- [tests/test_adoption.py#def test_view_shows_counts_but_stays_stable_across_them(](../../tests/test_adoption.py#L87)
- [decision-records](../../src/ubiq/features/decision-records.md)
- [tests/test_decision_records.py#def test_proposing_a_decision_leaves_the_decision_list_unchanged(](../../tests/test_decision_records.py#L383)
- [graph-blocks](../../src/ubiq/features/graph-blocks.md)
- [tests/test_view_baseline.py#def test_a_digest_covers_the_facts_not_their_order_or_repeats(](../../tests/test_view_baseline.py#L23)
<!-- /ubiq:map -->

</details>
