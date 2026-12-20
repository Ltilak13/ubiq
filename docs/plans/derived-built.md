---
name: derived-built
status: active
steps:
  derived-built-decision:
    requires: []
    branch: claude/trusting-cannon-dckwfn-derived-built-decision
    base: main
    pr: 1003
  derived-built-column:
    requires: [derived-built-decision]
---

# Derive the Built column of the decision list

The decision list shows whether each accepted decision is built, from a `built` flag that
a person sets. The flag cannot show work in progress, and it goes stale. This plan decides
that the list derives the column from the plan steps that build each decision, and builds
that.

## Steps

- `derived-built-decision`: Accept or reject [decision 0049](../decisions/0049-derived-built.md),
  which derives the Built column from the plan steps that require the step that tracks a
  decision. A decision is a judgment, so the step is done with a `review` when the owner
  accepts it.
- `derived-built-column`: Add `decides` to a plan step, make the list count the building
  steps of each accepted decision, and name the decision on each step that tracks one.

A step gets `checks:` in the pull request that starts its work.
