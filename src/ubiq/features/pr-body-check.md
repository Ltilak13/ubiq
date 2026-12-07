---
name: pr-body-check
status: planned
requires: [github-sync, tracking-fields]
codes: []
config: []
docs: docs/github-sync.md#pull-requests
summary: Report pull request descriptions whose closing references, contained pull requests, or relative links disagree with the records and the head branch.
priority: P2
---

A pull request description is Markdown that the sync already reads and nothing checks.
In review, #416's description left out #142, which its merge closes, and #400's said
"Part of #379" while its record closes #379. #431 merged 14 stacked pull requests into
one branch and listed them only in prose, so nothing checked that the list matched the
branch.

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
3. Contained pull requests against the head branch, both ways. A pull request that merges
   other open pull requests, such as an integration branch for a stack, lists them on one
   line: `Contains: #398, #399, #422`. Like `Re-lands #n`, `Contains:` is not a closing
   keyword, so GitHub does not act on it.
   - The body lists an open pull request #m, and #m's head commit is not reachable from
     this pull request's head commit. If #m was pushed after it was merged in, the
     finding says the merged copy of #m is stale. A listed pull request that is already
     merged or closed is skipped, because a squash or rebase merge leaves its head
     unreachable.
   - Another open pull request's head commit is reachable from this pull request's head
     commit and not from its base branch, and the body does not list it. A pull request
     stacked on #m has #m's head as its base, so it does not have to list #m. A nested
     integration branch lists every open pull request it contains, at any depth.

Reachability compares head SHAs (`head.sha`, so fork pull requests work) through the
compare API. The other items need no compare calls. This one makes one call per pair of
open pull requests, so it can hit the rate limit when many pull requests are open. If
that happens, check only pull requests whose body has a `Contains:` line, plus pull
requests whose base is the trunk. The check does not close, retarget, or comment on
contained pull requests.

`[[term]]` links and claims in prose, such as counts, are out of scope for now.

## Severity

Each finding is report only, like `stack` and `step-landed`, and never fails a check.
Promote it to drift once it has run on real pull requests without false alarms.
