---
term: adding work
ns: part
---

# Adding work

Work in this repository is a record. A GitHub issue is a view of that record:
the sync opens, comments on, and closes issues from the records on `main`
([GitHub sync](../github-sync.md)). To add, schedule, or finish work, edit a
record and run `ubiq check`.

## Pick the record

| Work | Record | Where |
| --- | --- | --- |
| An outcome to prove | A criterion in an existing goal | `docs/goals/*-goal.md` |
| A step toward a criterion | A step in a plan | `docs/plans/*.md` |
| A capability of ubiq | A feature | `src/ubiq/features/*.md` |
| An answer to an open question | A decision | `docs/decisions/` |

Add a criterion to the goal that owns its outcome. Add a goal only when no goal
owns it, and stay within the
[work-in-progress limits](../goals/README.md#limiting-work-in-progress).

## Add it

1. Copy the fields from a neighboring record of the same kind. Its schema in
   `.ubiq/schemas/` names the required fields, and `ubiq check` reports what is
   missing.
2. For a criterion, add it to the goal's frontmatter and add its numbered item,
   with the same label, under `## Acceptance evidence`. Set
   `assessment: unassessed`, a `gap` that names the missing evidence, and a
   `priority` to schedule it. The sync then opens its issue
   ([goal behavior](../github-sync.md#goal-behavior)).
3. For a plan step, add it under `steps` with `requires` for the steps it waits
   on, and describe it in the plan's body. An active plan opens its issue
   ([plan behavior](../github-sync.md#plan-behavior)).
4. For a feature, `status: planned` opens its issue
   ([feature records](../github-sync.md#feature-records)).
5. For a decision, name the issue it answers in `question`. An `accepted`
   decision posts the answer there and closes the issue
   ([decision behavior](../github-sync.md#decision-behavior)).

## Finish it

Prove the record; don't close its issue.

- **Scenario proof:** set `scenario: true` and tag the cases in the `.feature`
  file beside the record.
- **Review proof:** a plan step gets `status: done` and a `review` with `by`,
  `note`, `at` (the reviewed commit), and `date`. A feature gets
  `status: shipped` and the same `review`. The `note` says what landed and which
  test shows it. An agent's `by` says that the review is automated.
- **Criteria:** a criterion is met by its scenarios, or by a review that follows
  the [goal evidence policy](../policies/goal-evidence.md).

In a pull request, write `Refs #n` for a tracked issue. Closing an unmet
criterion's own issue with a keyword fails the sync check.
