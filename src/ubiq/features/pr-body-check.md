---
name: pr-body-check
status: planned
requires: [github-sync, tracking-fields]
codes: []
config: []
docs: docs/github-sync.md#pull-requests
summary: Report pull request descriptions whose closing references or relative links disagree with the records and the head branch.
priority: P2
---

A pull request description is Markdown that the sync already reads and nothing checks.
In review, #416's description left out #142, which its merge closes, and #400's said
"Part of #379" while its record closes #379.

## Where it runs

The check runs inside the sync's existing [pull request read](../../../docs/github-sync.md#pull-requests),
which already fetches each open pull request's head ref, base ref, and the closing
references in its body. It is not a separate CI job. Descriptions stay on GitHub; no
per-pull-request file is committed.

## What it checks

1. Closing references against records, both ways:
   - The body says `Closes #n`, and merging will not close #n: no record tracks #n, or
     the record that tracks it lacks the proof the sync needs to close it.
   - Merging will close #n through a record whose `pr` lists the pull request, and the
     body does not name #n.
2. Each relative Markdown link in the body resolves to a file on the pull request's head
   branch.

`[[term]]` links and claims in prose, such as counts, are out of scope for now.

## Severity

Each finding is report only, like `stack` and `step-landed`, and never fails a check.
Promote it to drift once it has run on real pull requests without false alarms.
