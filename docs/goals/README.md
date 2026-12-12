# Ubiq goals

Ubiq helps repositories make their knowledge explicit, connected, and checkable.

| Goal | Owns |
| --- | --- |
| [Explicit domain models](domain-schema-goal.md) | Concepts, identities, types, schemas, and supported formats |
| [Composable knowledge](composable-knowledge-goal.md) | Reuse and relationships with explicit semantics |
| [Checkable contracts and evidence](checkable-contracts-evidence-goal.md) | Validation outcomes, assessment evidence, and limits of judgment |
| [Human and agent usability](human-agent-readability-goal.md) | A shared interface for people and agents: finding, understanding, navigating, and correctly using information |
| [Safe adoption and evolution](safe-adoption-evolution-goal.md) | Setup, migration, maintenance, and recovery |
| [No-code specs](no-code-spec-goal.md) | Records that are the spec, docs, and tests, checked with no agent |
| [Code as records](code-records-goal.md) | One rule defined as data (AC4) and change impact derived from records (AC9) |
| [Checked examples](checked-examples-goal.md) | Fenced code examples as records: resolved references, source drift, and run evidence |
| [Work tracking](work-tracking-goal.md) | Issues, priority, order, and pull requests as frontmatter facts that GitHub mirrors |
| [Adoption in minutes](quick-adoption-goal.md) | The cost of starting and of each later record: derived registrations, fast paths, light installs |
| [Executable prose](executable-prose-goal.md) | Agent context and spec-driven development artifacts as one checked graph |
| [Ubiquitous meaning](ubiquitous-meaning-goal.md) | Terms linked to the code that implements them, and definitions compared by content |

The last three goals set the direction: adoption that costs minutes, a linker for
the prose that agents execute, and meaning that carries from terms into code.

## Architectural direction

Use the [type and value model](domain-schema-goal.md#types-values-and-schemas)
as the foundation for new designs. The
[code-as-records exploration](code-records-goal.md#type-theoretic-architecture)
relates it to type theory and the boundaries of Ubiq as a checker.
Consider these foundations before choosing new primitives, expanding schemas,
or committing to implementation mechanisms. Reuse existing records and
specialized verification tools where they satisfy the intended contract.
The [[plan:simplification]] plan gives each responsibility that several modules
implement today one owner.

Store each relationship once, in the record that owns it. Ubiq derives the
inverse, and when the two ends constrain each other, it checks the relationship
from both ends
([composable knowledge AC13](composable-knowledge-goal.md#acceptance-evidence)).

The direction informs future design across goals; it does not promote the
exploration questions to criteria or change the current work-in-progress limit.

## Limiting work in progress

- Add a criterion to the goal that owns its outcome, and write it as a scenario
  when it can be one. Add a goal when no goal owns the outcome.
- Keep at most one plan `active` per goal.
- Set a goal's `status` to what its work shows. `proposed` means no plan step advances
  the goal and none of its criteria is scheduled; a criterion that carries a `priority`
  or an open issue, or a step of an active plan that advances the goal, makes it `active`.
  The sync does not read a goal's `status`, so the field says only whether work is scheduled.
- Move a speculative outcome to the goal's Exploration section and the wayfinder map,
  not to its criteria.

## Organization and dependencies

These are product outcomes, not five required domains or folder hierarchies.
Keep their records together in `docs/goals/`. A repository defines its own domains
from evidence about responsibilities and interactions.

Explicit domain models provide contracts for composition and validation. Adoption
uses those contracts and checks to introduce changes safely. Usability evaluates
all of them from the reader's perspective. These relationships describe the roadmap.
They do not declare executable dependencies or automatic completion propagation.

Skills are one record type. File formats are storage choices. Principles, qualities,
and ideas can also become record types when a repository needs them. The
[composition goal](composable-knowledge-goal.md#scope-and-relationship-semantics)
defines how their relationships differ.

## Acceptance continuity

Existing criterion labels, acceptance text, assessments, and evidence locations
remain in their original records. The composition record is renamed from
`composable-skills-goal` to `composable-knowledge-goal`. The other existing record
names remain stable even where their display titles broaden.

| Existing criteria | Outcome owner | Authoritative assessment |
| --- | --- | --- |
| Domain schema AC1–AC2, AC6, AC9 | Explicit domain models | [Domain model criteria](domain-schema-goal.md#acceptance-evidence) |
| Domain schema AC4–AC5 | Checkable contracts and evidence | [Domain model criteria](domain-schema-goal.md#acceptance-evidence) |
| Domain schema AC3, AC7–AC8, AC10 | Safe adoption and evolution | [Domain model criteria](domain-schema-goal.md#acceptance-evidence) |
| Composable skills AC1–AC6 | Composable knowledge | [Composition criteria](composable-knowledge-goal.md#acceptance-evidence) |
| Human and agent readability AC1–AC7 | Human and agent usability | [Usability criteria](human-agent-readability-goal.md#acceptance-evidence) |

Domain schema AC9 also supplies mixed-format and ambiguous-case obligations for
adoption. Shared obligations retain one assessment. New criteria extend coverage
and start unassessed. Historical skill evidence does not establish broader composition.

## Assessment and evidence

Each goal is a [[glossary record]] in the `goal` namespace. Its frontmatter
connects acceptance criteria to supporting features and evidence. The body
explains the objective and defines each criterion with a stable `AC` label.
Preserve those labels when reordering criteria.

A criterion that sets `scenario: true` is accepted by the scenarios tagged with
its label in the goal's feature file (`<goal>.feature`). Its frontmatter stores no
assessment: the [sync](../github-sync.md#criterion-scenarios) treats it as met exactly
when those scenarios pass on `main`, and closes the goal's issue when every criterion
holds. Reviewers approve the scenario text in the pull request that adds or changes it.
Prefer this form. A criterion that cannot be written as a scenario is a sign it needs
restating; the forms below remain for criteria that need human judgment.

For the other criteria, frontmatter owns the current assessment. `unassessed` means no criterion review
is recorded. `partial` means supporting evidence is identified but a gap remains.
Neither value asserts that the criterion passed. `met` records that a reviewer
checked the cited evidence against the acceptance text and found that it holds.
A `met` criterion needs at least one supporting feature and a `review` record
with a non-empty `by` (who reviewed), `note` (what they checked), `at` (the full
commit SHA they checked), and `date`. Only a `met` criterion can carry `review`.
`python scripts/review_freshness.py` reports a review as stale when a file its
criterion cites changed after `at`; CI prints the report on every run.

`deferred` records that the owner deliberately does not schedule the criterion. Its
`gap` states why, and what would bring it back; it needs no support and carries no
`review`. It is not `met`, so its goal's issue stays open. To schedule it again, set
another assessment and reopen its issue by hand.

A criterion that restates another goal's criterion sets `assessed_in` to it
(`goal` and `criterion`). It keeps its label, stays `unassessed` with no support,
and the sync opens no issue for it.

For each supporting feature, `feature` names a [feature record](../features.md)
(`ubiq check` fails with E006 when it names none), `implementation` identifies its
source, and `check` identifies a test. Each location uses a repository-relative `path` and an exact
text `anchor`. The `gap` states what those locations do not establish. Existing
narrative evidence remains useful context, including past acceptance claims.

`python3 -m ubiq.cli check` validates the frontmatter shape and registered
references. `python3 -m pytest tests/test_goals.py` checks criterion labels and
source locations. Neither command proves that a feature satisfies a goal.
Run the cited tests and review their assertions against the criterion before
claiming corroboration. Anchors detect missing evidence, but do not detect every
semantic change within a feature or test.

Use the [GitHub preview check](github-preview.md) to read canonical metadata
through the native frontmatter display or Code/Raw. The procedure separates
source integrity from observed preview access.

## Criterion issues

Each criterion can list the GitHub issues that track it in `issues:`, as issue
numbers. When a change reaches `main`, the `github-sync` workflow
runs `ubiq sync github --apply` on every goal ([GitHub sync](../github-sync.md)):

- A criterion that is neither `met` nor `deferred`, lists no `issues`, has no issue with the
  marker `<!-- ubiq-goal: <name> <AC> -->`, and has a `priority` (its own or its
  goal's) gets a new issue. This repository sets `sync.create: prioritized`, so a
  criterion without a priority waits until someone decides to schedule it. Its body quotes the
  criterion, its `gap`, and its cited checks, and gives the commands to verify it.
- A criterion that is `met` closes its listed and marked issues that are still
  open, with a comment that names the review and the commit.
- A criterion that is `deferred` closes its listed and marked issues that are still
  open as not planned, with a comment that quotes its `gap`, and never opens one. A
  criterion issue that someone closed as not planned while its record is not
  `deferred` is reported as drift: defer the criterion or reopen the issue.
- A listed number that is not an issue, such as a pull request or a typo, is
  reported as a warning, and the workflow run fails after the other actions.

Only markers in issues opened by `github-actions[bot]` count, because anyone can
write a marker into an issue. The sync never reopens an issue, edits a title,
or touches other issues. On a pull request, CI prints the same plan
read-only. Run `ubiq sync github --dry-run`
to see it locally.

Limits: deleting a goal file leaves its issues open. If someone closes a marked
issue while its criterion is not `met`, the sync does not open a replacement.
