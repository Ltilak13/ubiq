---
name: composable-knowledge-goal
status: active
summary: Reuse and relationships with explicit semantics
criteria:
  AC1:
    scenario: true
  AC2:
    scenario: true
  AC3:
    assessment: partial
    support:
    - feature: overlap
      implementation:
        path: src/ubiq/overlap.py
        anchor: def find_overlap(
      check:
        path: tests/test_survey.py
        anchor: def test_public_collection_overlap_is_pinned(
    - feature: overlap
      implementation:
        path: src/ubiq/overlap.py
        anchor: def find_overlap(
      check:
        path: tests/test_survey.py
        anchor: def test_personal_repository_overlap_is_pinned(
    gap: "The public collection's clusters are pinned and rerun in CI. The personal repository's pinned locations are checked only where its checkout is present; in CI that test skips."
    untestable: "The second surveyed repository is a personal checkout outside this repository, so CI cannot run overlap on it."
  AC4:
    scenario: true
  AC5:
    assessment: partial
    support:
    - feature: overlap
      implementation:
        path: src/ubiq/overlap.py
        anchor: def find_overlap(
      check:
        path: tests/test_routes_composable_knowledge.py
        anchor: def test_extracting_the_tracker_part_reduces_overlap_and_adds_only_include_edges(
    - feature: composition-edges
      implementation:
        path: src/ubiq/graph.py
        anchor: def build_edges(
      check:
        path: tests/test_routes_composable_knowledge.py
        anchor: def test_extracting_the_tracker_part_reduces_overlap_and_adds_only_include_edges(
    gap: "A test replays the tracker-precondition extraction on the vendored public collection: paragraph clusters fall from 6 to 5, the 26 check findings stay the same, and the only new edges are six includes of the part. The maintainer's review of each extraction, and of each cluster left alone, is not recorded."
    untestable: "Whether an extraction is worth an extra read, and whether a cluster is coincidental or wanted, is the maintainer's judgment, which the cluster table records."
  AC6:
    scenario: true
  AC7:
    assessment: partial
    support:
    - feature: record-graphs
      implementation:
        path: src/ubiq/integrity.py
        anchor: def assess_integrity(
      check:
        path: tests/test_goal_governance.py
        anchor: def test_registered_goal_governance_queries(
    - feature: record-graphs
      implementation:
        path: src/ubiq/related.py
        anchor: 'def lookup('
      check:
        path: tests/test_related.py
        anchor: def test_an_unresolved_target_names_the_file_and_field(
    gap: "This repository composes non-skill records through typed relationships with checked targets: a policy governs a goal, a feature names its parts, and an unresolved or wrongly typed target fails with its file and field. Declaration locations are not exact: `xref.line_of` gives every item of a list of mappings the line of the first item, so 52 of the 195 typed non-skill edges here report a line that does not name their target."
    missing_checks: "A test that each edge from an item of a list of mappings, such as the second `supported_by` entry of a criterion, reports the line of that item."
  AC8:
    assessment: partial
    support:
    - feature: tracking-fields
      implementation:
        path: src/ubiq/xref.py
        anchor: def groups(
      check:
        path: tests/test_part_of.py
        anchor: def test_more_than_one_part_of_target_fails_check_with_its_location(
    - feature: record-graphs
      implementation:
        path: src/ubiq/integrity.py
        anchor: def assess_integrity(
      check:
        path: tests/test_goal_governance.py
        anchor: def test_registered_goal_governance_queries(
    - feature: composition-edges
      implementation:
        path: src/ubiq/graph.py
        anchor: def walk(
      check:
        path: tests/test_graph.py
        anchor: def test_route_edges_are_shown_but_not_followed(
    gap: "Decomposition (`part_of`), a policy constraint (`governs`), evidence (`supported_by`), and routing apart from dependency are distinct typed edges with their own rules. No record declares a required quality, a motivation, or a skill's contribution to a goal, so no example sets all six side by side."
    missing_checks: "A fixture that declares all six relationships of the goal's table, and a test that each keeps its own rules: motivation and evidence never complete a criterion, and a contribution is not a dependency."
  AC9:
    assessment: partial
    support:
    - feature: tracking-fields
      implementation:
        path: src/ubiq/xref.py
        anchor: def find_cycles(
      check:
        path: tests/test_requires_cycles.py
        anchor: def test_a_requires_cycle_fails_check_and_names_it(
    - feature: plan-records
      implementation:
        path: src/ubiq/advances.py
        anchor: def needs_attention(
      check:
        path: tests/test_advances.py
        anchor: def test_needs_attention_names_the_step_goal_criterion_and_proof_when_a_proved_step_leaves_the_criterion_unmet(
    - feature: plan-records
      implementation:
        path: src/ubiq/tracking/sync.py
        anchor: def _fact_plan_complete(
      check:
        path: tests/test_landed_steps.py
        anchor: def test_record_prs_marks_an_active_plan_done_when_every_step_is_proved(
    gap: "Declared `acyclic` edges fail on a cycle (E014), include cycles fail while invoke cycles pass (AC6), a proved step's `advances` link leaves its criterion unmet, and a plan is done only when every step is proved. No relationship declares its own completion condition: `part_of` neither completes nor is completed by its parent, and the plan rule is built in."
    missing_checks: "A test that a completion condition declared on a decomposition edge decides its parent, and that children whose links all resolve do not complete a parent that declares none."
  AC10:
    scenario: true
    issues: [174]
  AC11:
    checks:
      - tests/test_installed_collisions.py::test_configuration_order_wins_regardless_of_path
      - tests/test_installed_collisions.py::test_winner_without_heading_reports_fragment_in_both_orderings
      - tests/test_installed_collisions.py::test_winner_with_heading_has_no_fragment_warning
      - tests/test_installed_collisions.py::test_local_directory_overrides_without_collision
      - tests/test_routes_composable_knowledge.py::test_moving_either_checkout_keeps_the_winner_and_the_diagnostic
    issues: [214]
  AC12:
    assessment: partial
    support:
    - feature: cross-repository-composition
      implementation:
        path: src/ubiq/graph.py
        anchor: def _names_field(
      check:
        path: tests/test_installed_fragments.py
        anchor: def test_a_stale_or_missing_installed_field_warns(
    - feature: cross-repository-composition
      implementation:
        path: src/ubiq/graph.py
        anchor: def _names_field(
      check:
        path: tests/test_installed_fragments.py
        anchor: def test_a_missing_installed_heading_warns_with_caller_and_target(
    gap: "A field or heading fragment through the installed layout resolves against the installed record, and a renamed or missing field or a missing heading is W004 naming caller and target. The link's label is not compared with the installed record's field value: `[3](../to-tickets/SKILL.md#version)` against `version: '2'` reports nothing, though the same link by source path is E013."
    missing_checks: "A test that a field link through the installed layout whose label differs from the installed field's value reports E013 with caller and target."
    issues: [215]
  AC13:
    checks:
      - tests/test_decision_records.py::test_rejects_must_name_a_decision
      - tests/test_decision_records.py::test_rejects_target_must_have_status_rejected
      - tests/test_decision_records.py::test_a_rejected_decision_needs_an_accepted_rejecting_decision
      - tests/test_decision_records.py::test_rejected_decision_named_by_two_decisions_fails
      - tests/test_decision_records.py::test_rejection_pair_passes_and_graph_edge_shows_both_sides
      - tests/test_decision_records.py::test_a_superseded_rejecter_still_rejects
      - tests/test_decision_records.py::test_rejected_comment_names_the_rejecting_decision_and_the_question_closes
      - tests/test_advances.py::test_a_missing_goal_is_e006_at_the_goal_field
      - tests/test_advances.py::test_a_missing_criterion_is_e006_at_the_entry
      - tests/test_advances.py::test_needs_attention_names_the_step_goal_criterion_and_proof_when_a_proved_step_leaves_the_criterion_unmet
      - tests/test_moves.py::test_a_step_moved_from_another_plan_passes_and_graph_edge_lists_it_from_the_old_plan
      - tests/test_moves.py::test_moved_from_an_unknown_plan_is_e006
      - tests/test_moves.py::test_a_step_the_old_plan_still_has_did_not_move
      - tests/test_moves.py::test_renamed_stays_in_its_plan_and_the_other_reasons_leave_it
      - tests/test_moves.py::test_a_plan_merged_into_another_is_done_or_abandoned
      - tests/test_plan_records.py::test_an_old_step_marker_stays_an_orphan_unless_moved_from_names_it_on_that_issue
---

# Goal: composable knowledge

Prior acceptance evidence is recorded; see the last section. Shared parts
register as records with configuration alone. `ubiq graph` shows invoke, include,
and route edges, and `ubiq overlap` reports repeated text. `ubiq check` reports
include cycles (E011), part inputs that an include does not name (E012), invokes
the model can't follow (W003), links that break once installed, across
repositories too (W004), and drift between references and edges (W005).

## Objective

Let repositories compose knowledge from records with stable identities, explicit
contracts, and typed relationships. Keep each shared rule in one authoritative
place. Skills are one application alongside goals, policies, decisions, and ideas.

Ubiq stays deterministic. It checks declared structure and reports broken edges
and repeated text. Maintainers decide what becomes a shared part.

## Scope and relationship semantics

The skill examples and AC1–AC6 retain their original scope and evidence.
They establish a concrete foundation, not proof of support for every record type.
AC7–AC10 define the broader outcomes. Scenarios accept AC10; AC7, AC8, and AC9 are partial.

A [composition edge](../../glossary/composition-edge.md) must define its meaning and which constraints apply. Other relationships can organize knowledge without implying reuse or execution.
The following relationships are proposed domain semantics, not new built-in edge kinds:

| Source | Relationship | Target | Meaning |
| --- | --- | --- | --- |
| Goal | Decomposes into | Subgoal | Part of the desired outcome, with an explicit completion rule |
| Goal | Is constrained by | Principle or policy | A condition that applies while pursuing the outcome |
| Goal | Requires | Quality or trait | A property with observable acceptance criteria |
| Goal | Is motivated by | Idea or hypothesis | Rationale that does not establish completion |
| Acceptance criterion | Is supported by | Evidence | Grounds an assessment within a stated scope |
| Skill | Contributes to | Goal | A procedure that can help achieve the outcome |

A moral commitment can be recorded as a principle. Checks can establish declared
constraints and evidence links, but cannot establish moral correctness.
The [contracts and evidence goal](checkable-contracts-evidence-goal.md) owns that validation boundary.

Records resemble objects, schemas resemble contracts, and shared procedures resemble
functions with inputs. Links do not execute prose. Inclusion, invocation, and an
informational reference require different rules. Decomposition does not imply that
completing all children automatically completes the parent.

The [domain model goal](domain-schema-goal.md) owns identities, types, and format support.
A file extension does not determine whether a record can participate in composition.

## Typed transformations

The [type and value model](domain-schema-goal.md#types-values-and-schemas)
applies to relationships and callable artifacts as well as ordinary records.
An edge declaration names the permitted source and target types, its meaning,
and applicable constraints such as cardinality and acyclicity. A relationship
instance connects particular records. A typed association does not by itself
imply execution, causation, or proof.

A transformation has an input contract and an output contract. In the pure
case, if one transformation maps A to B and another maps B to C, their
composition maps A to C. In practice, compatibility requires that the first
output satisfy the next input contract, not merely that the names match.
For effectful procedures, account for state, failure, side effects,
preconditions, and postconditions as well.

For example, a conceptual workflow can refine an idea into a requirement,
design from a requirement, implement a design, and verify an implementation.
Each stage consumes and produces artifacts that have contracts. A composed
workflow can itself expose a contract without repeating the contracts of its
constituents. Skills are one possible implementation of these transformations;
[executable prose](executable-prose-goal.md#workflow-contracts) owns their
application to agents.

Explore static checks of input and output compatibility, missing inputs,
incompatible substitutions, and graph-wide invariants. Contract compatibility
can inform dependency discovery and parallel execution, but it cannot alone
prove that two steps are independent or that an alternative preserves behavior.
Use declared effects and constraints to distinguish safe composition from
merely compatible shapes.

Compare existing schema-declared edges and graph checks with
[SHACL](https://www.w3.org/TR/shacl/) for graph constraints and Datalog-style
rules for declarative inference. Prefer extending existing mechanisms or
delegating to established tools over inventing new semantics for every
relationship. These are exploration directions, not new built-in edge kinds
or acceptance criteria.

## Vocabulary

A skill reuses other logic in one of three ways:

| Way | Example | Ubiq today |
| --- | --- | --- |
| Invoke another skill | "call the Skill tool for `grilling`", `/commit-slices` | Invoke edge when the record or its overlay declares it in `uses` |
| Include a shared part | `[PR scope](../_shared/pr-scope.md)` | Include edge from the link to a registered part; inputs checked |
| Copy the text | the same precondition pasted into six skills | `ubiq overlap` clusters it |

Text can also point at a skill without reusing it: "not for X; use Y". A route
edge, declared in a field such as `routes`, records that relation so it is
neither mistaken for a dependency nor reported as drift.

A [shared part](../../glossary/shared-part.md) holds one procedure, policy, or precondition that several skills
follow. Skills include it by link. Nobody invokes it on its own.

A [composition edge](../../glossary/composition-edge.md) connects a skill or part to what it reuses. An invoke edge
runs another skill as its own step, so the target's invocation policy applies.
An include edge tells the agent to read a part and follow it in place, so the
link has to resolve wherever the skill is installed. Copying is what this goal
removes.

## Evidence from two repositories

In November 2026 we surveyed two skill repositories that already pass
`ubiq check`: a personal repository that keeps shared parts in `skills/_shared/`,
and a clone of the public `mattpocock/skills` collection. A throwaway script
compared word shingles between paragraph blocks of different skills.

- The public collection has 11 clusters of near-duplicate text. The largest is a
  tracker precondition repeated in six skills. The personal repository has almost
  none. One of its skills restates a step from a part it already includes, and
  another restates a step from a part it could include.
- `triage`, `wayfinder`, and `improve-codebase-architecture` declare both of the
  `uses` edges that make up `grill-with-docs`, and `triage` and `wayfinder`
  restate its one-line body four times between them. They can't invoke it,
  because `grill-with-docs` sets `disable-model-invocation: true`.
- Include paths break in one of two layouts. The personal repository's
  `../_shared/` links resolve only when the path follows the installed symlink.
  The public collection's `../retro/SKILL.md` link resolves only from the
  installed directory, because the source tree keeps the two skills in different
  buckets. `ubiq check` passes both.
- Several skills mention other skills they don't declare in `uses`. Some of those
  mentions are dependencies. Others are routing, such as "not for X; use Y".

A trial on a copy of the public collection registered `skills/_shared/*.md` with
`ns: part` and extracted two parts. No code changed. The six include links became
checked references that fail with `E002` when the part moves, `ubiq refs
part:tracker-setup` listed every caller, and the overlap clusters dropped from 11
to 7.

## Register shared parts

A glossary rule registers parts, with a naming field and a namespace such as
`part`. Every link to a part is then a checked reference. This works today and
needs a regression test so it stays true.

Some parts take an input. `pr-checkout.md`, for example, runs in `new`,
`existing`, or `branch` mode. The part lists its enumerated inputs in frontmatter
(`inputs: {mode: [new, existing, branch]}`), and each include names one value as a
code span followed by the input name, the way callers already wrote it: ``Follow
[PR checkout](../_shared/pr-checkout.md) in `existing` mode.`` A missing or
undeclared value is E012. Ubiq checks the field's shape itself; a repository
that wants more, such as required inputs or descriptions, binds a frontmatter
schema to its parts through the [schema change workflow](../schema-workflow.md) like
any other [domain-schema](../../glossary/domain-schema.md).

## Show one graph with typed edges

Invoke edges come from `uses` and any other field configured for invocation.
Route edges come from fields configured for routing. Include edges come from links
to part records. Authors shouldn't declare an
include twice, once as a link and once in metadata, because the two copies drift.

Each edge kind is a policy: what declares the edge, how its target resolves, and
which constraints apply. Kinds compose the same way reference kinds do, so a
repository can add a kind without new branching in the checker. Queries return
dependencies and callers, filtered by kind, with the declaration location of each
edge.

Cycles follow the edge's meaning. An include cycle sends the agent around the
same files forever, so it is an error. An invoke cycle can be legitimate, as when
two workflows hand off to each other, so ubiq allows it. A route edge is not a
dependency, so graph walks show it but do not follow it.

## Find overlap

A new advisory command, tentatively `ubiq overlap`, reports repeated text and
never fails the check, like `candidates`. It splits skill files into blocks,
skips frontmatter and fenced code, and compares word shingles between blocks from
different skills. Similar blocks form clusters, and each cluster lists its
locations and the number of skills it spans. The algorithm uses only the standard
library, gives the same output for the same input, and has configurable
thresholds with defaults.

Overlap labels two cases separately. A block that restates text from a part its
skill already includes is the strongest signal, since the fix is to delete it. A skill
whose invoke edges contain all of a composite skill's edges, and whose text
repeats that composite, should probably invoke the composite.

## Check that edges can be followed

An invoke edge fails when the target can't be invoked by the caller, for example
a model-reachable skill that uses a skill marked user-invoked only. Harnesses name
this setting differently, so the field comes from configuration.

An include edge must resolve from where the skill is installed as well as from
the source tree. That needs a declared install layout, for instance "each
`skills/*/` directory becomes a sibling under one root, and parts install at
`<root>/_shared/`". Ubiq reports links that resolve in only one layout.

A skill can also include part of another repository's skill. `breakdown` in the
personal repository applies section 3 of `to-tickets` from the public collection,
which it cannot invoke because `to-tickets` is user-invoked only. With
`edges.external` naming the other checkout, a link such as
`../to-tickets/SKILL.md#3-draft-vertical-slices` resolves through that
repository's installed directories, its heading is checked, and a missing checkout
in CI leaves such links unchecked instead of failing. The link is also an include
edge to that repository's record, so `ubiq graph` shows
`skill:breakdown -include-> skills/skill:to tickets` with its file and line.
Four decisions shape that edge:

- Names. Both repositories define `code-review`, and the installer lets the local
  one win the directory. The other repository's records are therefore named
  `<repository>/<ns>:<term>`, and a query resolves a bare name here first, the
  same way the installer does.
- Fragments. Across repositories, every link to a record is an include, because
  no field here can name that record. Inside one repository, a `#fragment` does
  not make a link to a skill an include. In the personal repository,
  `triage-pr-comments/gh-commands.md` and `live-input.md` link each other's
  sections, which E011 would read as a cycle between two records. Also,
  `idea-to-pr` links the post-comment review section of `triage-pr-comments` and
  repeats a line from another section, which overlap would label as restating an
  include.
- Callers and drift. `--callers` from the other repository's record lists the
  skills here that include it. A walk ends there, because ubiq does not read that
  repository's edges. W005 counts the edge as declared, but it never asks for an
  edge to that record, because references here resolve only to records here.
- Cost. Ubiq reads the other repository's glossary rules and overlays, one
  frontmatter per record. It does not scan its other documents.

Severity is configurable per edge kind. `edges.include.severity`,
`edges.invoke.severity`, and `edges.route.severity` set the severity of that
kind's constraints: E011 and E012, W003, and W005 for a declared edge. An include
link that resolves nowhere still fails under any configuration. The spec states
this as a guarantee, enforced like the existing ones: the link is E002 at the
`markdown` kind's severity, so `references.markdown.severity: warn` reports
`E008` while a glossary rule sets an include namespace. Another repository's
directories do not excuse it either, even when that repository is unreadable.

## Detect drift

W005 warns when a skill references another skill without an edge, and when it
declares an edge it never names. It depends on typed relations: without route
edges, routing text ("not for X; use Y") reads as a missing dependency and buries
the real findings. Only explicit references can be missing an edge, because plain
words such as "research" match skill names; any mention satisfies a declared edge.
Both records must be in `edges.drift.ns`, and an edge in either direction counts,
so a skill may name its callers.

On a scratch copy of the personal repository at the surveyed commit, a first
version reported 32 findings, 26 of them from glossary definitions and rules
rather than skills. Scoped to skills, with reverse edges counting, it reports 4:
one routing reference, two caller references with no edge either way, and one
declared edge the text never names. On the refactor branch of the public
collection it reports 38 (43 at the surveyed commit, before five references to
`/setup-matt-pocock-skills` moved into the extracted part): 26 from `ask-matt`, a
router that names every skill and would declare them as routes, and 6 edges
named only inside code spans, which `references.mention.scans: [inline_code]`
resolves.

## Support the refactor loop

The maintenance skill drives the change, and ubiq supplies the evidence:

1. Run overlap and pick clusters that hold a rule which must change together.
2. Extract a part, or replace the copies with an invoke edge when the shared text
   only composes other skills.
3. Replace each copy with an include link. Keep caller-specific differences in
   the caller.
4. Run `ubiq check`, then overlap again to confirm the cluster is gone, and
   inspect the new edges in the graph.
5. Report clusters left alone, with the reason: coincidental similarity, or
   repetition the author wants.

Extraction has a cost. Every include is one more file the agent has to read, so
a one-line composition is usually better as an edge than as a new part. Text that
matches by accident should stay where it is.

## Refactor of the public collection

On a branch of the public collection, the loop ran on the six clusters that
`ubiq overlap` reports. The configuration added `edges.install` and a part rule,
`skills/*/*/parts/*.md`. Each cluster was reviewed:

| Cluster | Decision | Reason |
| --- | --- | --- |
| Tracker precondition in six engineering skills, three wordings | Extracted `setup-matt-pocock-skills/parts/tracker-setup.md` with `mode: [tracker, labels]` | One rule that must change together, already drifting. Callers keep their own additions. |
| Prototype snippets in `to-spec` and `to-tickets` | Left | Two callers and no directory both install; the include would cost a read. |
| `grill-with-docs` restated in `triage` and `wayfinder` | Left | A one-line composition, and the composite is user-invoked only (W003). |
| `handoff` and `claude-handoff` | Left | Different buckets, so no relative link resolves in both layouts; one is in progress. |
| `writing-beats` and `writing-shape` | Left | In progress, and their terms differ on purpose. |
| ADR and learning-record numbering | Left | Coincidental. |

The part lives inside the skill that all six callers already send the user to,
because installers copy or link only skill directories; a top-level `_shared/`
would resolve only in the source tree. Check results stayed the same except for
the new part record and six include edges. Paragraph overlap fell from 6 clusters
and 27 blocks to 5 and 21; line overlap from 8 and 35 to 7 and 29. The first
pass raised line overlap instead, because the six new include lines matched each
other. Overlap now blanks links to parts before comparing, since an include is
the call and not repeated prose.

## Make quality measurable

Report each measure with its denominator:

- Overlap: clusters that span two or more skills, and the blocks inside them, out
  of all blocks in live skill docs.
- Edge coverage: skills with declared invoke metadata, separate from skills whose
  metadata is missing.
- Edge integrity: edges that resolve, can be invoked, and resolve in the installed
  layout.
- Drift: mentions without edges, and edges without mentions.
- Extraction cost: parts with a single caller and the deepest include chain.

A falling overlap count alone isn't success. A repository can reach zero overlap
by dropping the shared rules instead of extracting them.

## Relation to explicit domain models

This goal uses the contracts from [explicit domain models](domain-schema-goal.md). A shared
part is a record type. Invoke and include edges are typed relationships in the
knowledge tree, and part inputs become schema fields.

## Acceptance evidence

The goal is achieved when:

1. AC1: Registering shared parts needs configuration only, and every link to a part is
   a checked reference.
2. AC2: Graph queries return invoke and include edges with their kind, direction, and
   declaration location.
3. AC3: Overlap reports the same clusters for the same input on both surveyed
   repositories.
4. AC4: Fixtures reproduce each defect found in the survey: an invoke edge to a
   user-only skill, and include links that resolve in only one layout. The edge
   checks report each one.
5. AC5: Refactoring a representative skill repository through the loop reduces overlap
   without changing check results beyond the intended new edges, and the
   maintainer reviews each extraction.
6. AC6: A part that includes another part is followed and is no cycle, parts that
   include each other fail as an include cycle, skills that invoke each other pass, and
   overlap reports near-duplicate blocks just above its threshold but not just below.

7. AC7: A representative repository composes non-skill records through typed relationships with checked targets and declaration locations.
8. AC8: Examples distinguish subgoal decomposition, principle constraints, required qualities, motivation, evidence, and procedural contribution without treating them as equivalent dependencies.
9. AC9: Tests enforce declared relationship semantics, including cycle rules and parent completion conditions, without inferring completion from links alone.
10. AC10: A declared relationship is navigable from both records with its inverse named correctly. Tests verify both lookups, a moved relationship, and an unresolved target. A separate check catches a stale generated view.
11. AC11: When two named dependencies install a directory with the same name, moving either checkout preserves the resolution or the ambiguity diagnostic. The result identifies the chosen owner or both conflicting owners.
12. AC12: A field link to an externally installed skill resolves against the installed record. A matching field and value pass, and a stale value, missing field, or missing heading produces a diagnostic that identifies the caller and target.
13. AC13: When the two ends of a relationship constrain each other, Ubiq checks the relationship from both ends, as [AC10](#acceptance-evidence) makes it navigable from both ends. A link whose target is missing or in the wrong state fails `ubiq check`, and so does a status that needs a link that no record makes, such as a `rejected` decision that no accepted or superseded decision names. Only a state that the other end has not caught up with yet, such as a proved plan step whose criterion is not yet met, is reported as needing attention and fails nothing. Decision `rejects`, plan-step `advances`, and plan-step `moved_from` are the relationships checked this way. Tests cover a missing target, a target in the wrong state, a rejected decision that nobody names or two name, a rejecting decision that a later decision supersedes, a valid pair that `ubiq graph --edge` shows from both records, a rejected decision whose question the sync closes with a comment naming the rejecting decision, a missing goal or criterion for an `advances` entry, a proved step that leaves its criterion unmet, a `moved_from` that names an unknown plan, a step its old plan still has, a reason that contradicts the plans, or a merged plan that is still open, a move that `ubiq graph --edge` shows from the old plan, and an old step marker that only the moved step's own issue may keep.

Criteria 1, 2, 4, and 6 are accepted by the scenarios tagged with their labels in
[composable-knowledge-goal.feature](composable-knowledge-goal.feature). Each one is
met when its scenarios pass on `main`; their frontmatter stores no assessment.
Criterion 3 has pinned results in `tests/test_survey.py`: the public collection is
vendored at the surveyed commit, and the personal repository is read through git at
its surveyed commit when present, pinning locations without its text. Criterion 5 is
the reviewed refactor above: tests/test_routes_composable_knowledge.py replays its tracker
extraction on the vendored collection, and the maintainer's review of each extraction stays
a judgment. Criterion 11 cites the tests that accept it.

Open: a field such as `uses` cannot name another repository's record, so
invoking an upstream skill still needs a glossary stub here, and E012 does not
read the inputs of another repository's parts. Paths written in code spans, such
as the public collection's `` `../retro/SKILL.md` ``, are not links, so W004 does
not check them. A field link through the installed layout is not compared with the
installed field's value, so a stale label passes (AC12).

Each evidence diagram shows what a criterion tracks and what evidence its
record cites. The issue links track the work. The criterion's cited tests
decide whether it holds. Refresh these views with `ubiq maps --write`.

<details>
<summary>AC3 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC3 base=aaa5a3ef2590 -->
```mermaid
flowchart TD
  accTitle: Does composable-knowledge-goal meet AC3, and what supports it?
  accDescr {
    AC3 is partial.
    Supported by overlap, which cites tests/test_survey.py test_public_collection_overlap_is_pinned.
    Supported by overlap, which cites tests/test_survey.py test_personal_repository_overlap_is_pinned.
  }
  goal["composable-knowledge-goal"]
  criterion["AC3 (partial)"]
  feature_1["overlap"]
  check_1["tests/test_survey.py#35;def test_public_collection_overlap_is_pinned("]
  check_2["tests/test_survey.py#35;def test_personal_repository_overlap_is_pinned("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click feature_1 "../../src/ubiq/features/overlap.md"
  click check_1 "../../tests/test_survey.py#L31"
  click check_2 "../../tests/test_survey.py#L45"
```

**Open the records**

- [overlap](../../src/ubiq/features/overlap.md)
- [tests/test_survey.py#def test_public_collection_overlap_is_pinned(](../../tests/test_survey.py#L31)
- [tests/test_survey.py#def test_personal_repository_overlap_is_pinned(](../../tests/test_survey.py#L45)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC5 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC5 base=8c8d65dc4cf4 -->
```mermaid
flowchart TD
  accTitle: Does composable-knowledge-goal meet AC5, and what supports it?
  accDescr {
    AC5 is partial.
    Supported by overlap, which cites tests/test_routes_composable_knowledge.py test_extracting_the_tracker_part_reduces_overlap_and_adds_only_include_edges.
    Supported by composition-edges, which cites tests/test_routes_composable_knowledge.py test_extracting_the_tracker_part_reduces_overlap_and_adds_only_include_edges.
  }
  goal["composable-knowledge-goal"]
  criterion["AC5 (partial)"]
  feature_1["overlap"]
  check_1["tests/test_routes_composable_knowledge.py#35;def test_extracting_the_tracker_part_reduces_overlap_and_adds_only_include_edges("]
  feature_2["composition-edges"]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_1
  click feature_1 "../../src/ubiq/features/overlap.md"
  click check_1 "../../tests/test_routes_composable_knowledge.py#L106"
  click feature_2 "../../src/ubiq/features/composition-edges.md"
```

**Open the records**

- [overlap](../../src/ubiq/features/overlap.md)
- [tests/test_routes_composable_knowledge.py#def test_extracting_the_tracker_part_reduces_overlap_and_adds_only_include_edges(](../../tests/test_routes_composable_knowledge.py#L106)
- [composition-edges](../../src/ubiq/features/composition-edges.md)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC7 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC7 base=36b05e2a9f16 -->
```mermaid
flowchart TD
  accTitle: Does composable-knowledge-goal meet AC7, and what supports it?
  accDescr {
    AC7 is partial.
    Supported by record-graphs, which cites tests/test_goal_governance.py test_registered_goal_governance_queries.
    Supported by record-graphs, which cites tests/test_related.py test_an_unresolved_target_names_the_file_and_field.
  }
  goal["composable-knowledge-goal"]
  criterion["AC7 (partial)"]
  feature_1["record-graphs"]
  check_1["tests/test_goal_governance.py#35;def test_registered_goal_governance_queries("]
  check_2["tests/test_related.py#35;def test_an_unresolved_target_names_the_file_and_field("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click feature_1 "../../src/ubiq/features/record-graphs.md"
  click check_1 "../../tests/test_goal_governance.py#L21"
  click check_2 "../../tests/test_related.py#L66"
```

**Open the records**

- [record-graphs](../../src/ubiq/features/record-graphs.md)
- [tests/test_goal_governance.py#def test_registered_goal_governance_queries(](../../tests/test_goal_governance.py#L21)
- [tests/test_related.py#def test_an_unresolved_target_names_the_file_and_field(](../../tests/test_related.py#L66)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC8 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC8 base=d2d67298a633 -->
```mermaid
flowchart TD
  accTitle: Does composable-knowledge-goal meet AC8, and what supports it?
  accDescr {
    AC8 is partial.
    Supported by tracking-fields, which cites tests/test_part_of.py test_more_than_one_part_of_target_fails_check_with_its_location.
    Supported by record-graphs, which cites tests/test_goal_governance.py test_registered_goal_governance_queries.
    Supported by composition-edges, which cites tests/test_graph.py test_route_edges_are_shown_but_not_followed.
  }
  goal["composable-knowledge-goal"]
  criterion["AC8 (partial)"]
  feature_1["tracking-fields"]
  check_1["tests/test_part_of.py#35;def test_more_than_one_part_of_target_fails_check_with_its_location("]
  feature_2["record-graphs"]
  check_2["tests/test_goal_governance.py#35;def test_registered_goal_governance_queries("]
  feature_3["composition-edges"]
  check_3["tests/test_graph.py#35;def test_route_edges_are_shown_but_not_followed("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_2
  criterion -->|supported by| feature_3
  feature_3 -->|cites| check_3
  click feature_1 "../../src/ubiq/features/tracking-fields.md"
  click check_1 "../../tests/test_part_of.py#L48"
  click feature_2 "../../src/ubiq/features/record-graphs.md"
  click check_2 "../../tests/test_goal_governance.py#L21"
  click feature_3 "../../src/ubiq/features/composition-edges.md"
  click check_3 "../../tests/test_graph.py#L227"
```

**Open the records**

- [tracking-fields](../../src/ubiq/features/tracking-fields.md)
- [tests/test_part_of.py#def test_more_than_one_part_of_target_fails_check_with_its_location(](../../tests/test_part_of.py#L48)
- [record-graphs](../../src/ubiq/features/record-graphs.md)
- [tests/test_goal_governance.py#def test_registered_goal_governance_queries(](../../tests/test_goal_governance.py#L21)
- [composition-edges](../../src/ubiq/features/composition-edges.md)
- [tests/test_graph.py#def test_route_edges_are_shown_but_not_followed(](../../tests/test_graph.py#L227)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC9 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC9 base=5716b44ed103 -->
```mermaid
flowchart TD
  accTitle: Does composable-knowledge-goal meet AC9, and what supports it?
  accDescr {
    AC9 is partial.
    Supported by tracking-fields, which cites tests/test_requires_cycles.py test_a_requires_cycle_fails_check_and_names_it.
    Supported by plan-records, which cites tests/test_advances.py test_needs_attention_names_the_step_goal_criterion_and_proof_when_a_proved_step_leaves_the_criterion_unmet.
    Supported by plan-records, which cites tests/test_landed_steps.py test_record_prs_marks_an_active_plan_done_when_every_step_is_proved.
  }
  goal["composable-knowledge-goal"]
  criterion["AC9 (partial)"]
  feature_1["tracking-fields"]
  check_1["tests/test_requires_cycles.py#35;def test_a_requires_cycle_fails_check_and_names_it("]
  feature_2["plan-records"]
  check_2["tests/test_advances.py#35;def test_needs_attention_names_the_step_goal_criterion_and_proof_when_a_proved_step_leaves_the_criterion_unmet("]
  check_3["tests/test_landed_steps.py#35;def test_record_prs_marks_an_active_plan_done_when_every_step_is_proved("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_2
  feature_2 -->|cites| check_3
  click feature_1 "../../src/ubiq/features/tracking-fields.md"
  click check_1 "../../tests/test_requires_cycles.py#L33"
  click feature_2 "../../src/ubiq/features/plan-records.md"
  click check_2 "../../tests/test_advances.py#L60"
  click check_3 "../../tests/test_landed_steps.py#L314"
```

**Open the records**

- [tracking-fields](../../src/ubiq/features/tracking-fields.md)
- [tests/test_requires_cycles.py#def test_a_requires_cycle_fails_check_and_names_it(](../../tests/test_requires_cycles.py#L33)
- [plan-records](../../src/ubiq/features/plan-records.md)
- [tests/test_advances.py#def test_needs_attention_names_the_step_goal_criterion_and_proof_when_a_proved_step_leaves_the_criterion_unmet(](../../tests/test_advances.py#L60)
- [tests/test_landed_steps.py#def test_record_prs_marks_an_active_plan_done_when_every_step_is_proved(](../../tests/test_landed_steps.py#L314)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC12 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC12 base=7b5c23658931 -->
```mermaid
flowchart TD
  accTitle: Does composable-knowledge-goal meet AC12, and what supports it?
  accDescr {
    AC12 is partial.
    Tracked by issue #215.
    Supported by cross-repository-composition, which cites tests/test_installed_fragments.py test_a_stale_or_missing_installed_field_warns.
    Supported by cross-repository-composition, which cites tests/test_installed_fragments.py test_a_missing_installed_heading_warns_with_caller_and_target.
  }
  goal["composable-knowledge-goal"]
  criterion["AC12 (partial)"]
  issue_215["Tracking issue #35;215"]
  feature_1["cross-repository-composition"]
  check_1["tests/test_installed_fragments.py#35;def test_a_stale_or_missing_installed_field_warns("]
  check_2["tests/test_installed_fragments.py#35;def test_a_missing_installed_heading_warns_with_caller_and_target("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_215
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click issue_215 "https://github.com/Ltilak13/ubiq/issues/215"
  click feature_1 "../../src/ubiq/features/cross-repository-composition.md"
  click check_1 "../../tests/test_installed_fragments.py#L39"
  click check_2 "../../tests/test_installed_fragments.py#L46"
```

**Open the records**

- [Tracking issue #215](https://github.com/Ltilak13/ubiq/issues/215)
- [cross-repository-composition](../../src/ubiq/features/cross-repository-composition.md)
- [tests/test_installed_fragments.py#def test_a_stale_or_missing_installed_field_warns(](../../tests/test_installed_fragments.py#L39)
- [tests/test_installed_fragments.py#def test_a_missing_installed_heading_warns_with_caller_and_target(](../../tests/test_installed_fragments.py#L46)
<!-- /ubiq:map -->

</details>
