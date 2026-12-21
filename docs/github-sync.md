# GitHub sync

`ubiq sync github` mirrors records to GitHub issues. The records are the source;
the issues are a checked copy. It generalizes the goal-issue script, so a
repository chooses which records sync and where in `ubiq.yaml`.

```yaml
sync:
  repo: owner/name          # default: $GITHUB_REPOSITORY
  label_prefix: "priority: " # the sync owns labels that start with this; never empty
  create: always            # or `prioritized`: open goal-criterion issues only for priorities
  unbacked: report          # or `drift`: an open issue that no record names fails --check
  unbacked_ignore_labels: [] # issues with one of these labels (say `question`) are exempt
  stale_after_days: 14      # list tracked issues idle this long; never a failure
  records:
    - glob: "docs/goals/*-goal.md"
      kind: goal             # goal, plan, feature, or decision
    - glob: "docs/plans/*.md"
      kind: plan
    - glob: "src/ubiq/features/*.md"
      kind: feature
```

```bash
ubiq sync github             # same as --dry-run: print the plan as JSON, write nothing
ubiq sync github --apply     # perform the plan; needs GITHUB_TOKEN with issues: write
ubiq sync github --check     # exit 1 when GitHub differs from the records
ubiq sync github --repo o/n  # override sync.repo
ubiq sync github --check --ref origin/main  # read the records as they are at a revision
ubiq sync github --check --ignore-derived   # do not count the derived status labels
ubiq sync github --check --baseline base.json  # fail only on what is new since base.json
ubiq sync github --record-prs --results FILE   # write `pr:` into landed steps, and the status the proof decides
```

A dry run needs only read access. It reads public repositories without a token.
`--check` needs a token to read reliably, so without `GITHUB_TOKEN` it prints
`skipped` and exits 0 instead of failing a pull request that cannot read issues.
A request that GitHub refuses for its rate limit fails with an error that names the
quota left and the time it resets, instead of a bare `403 Forbidden`. A workflow's
`GITHUB_TOKEN` shares one hourly quota across every run in the repository.

Most reads cost one request per issue or pull request: an issue's comments, blocked-by links and
sub-issues, an open pull request's commits, and a closed one's `compare`. A sync run makes up
to [4](../src/ubiq/tracking/github.md#symbols.READ_WORKERS.value) of those at once, and `UBIQ_GITHUB_WORKERS` sets that number, from 1 to 8; 1 reads one after
another. The number is small on purpose: GitHub asks clients to make requests one after another
and answers a burst with a secondary rate limit, so 4 stops the run waiting on one connection
at a time and stays far below the 100 concurrent requests GitHub allows. Set it to 1 if a run
ever reports a secondary rate limit. The requests are the same ones, each made once, and the
plan, stdout and stderr do not depend on which reply arrives first. Lists are paged, and
writes made, one at a time, with the pause between writes. A read that GitHub refuses ends the
run as before: nothing after it is started, and the error is printed once.

## How it plans

Each sync is a difference between the desired state (the records) and the actual
state (a `Snapshot` of the repository's issues, pull requests, and branches).
`plan(desired, snapshot, options)` is a pure function that returns actions; each
finding about a record comes from one function in `FACTS`, and `options` holds
the `sync:` settings that decide `unbacked` and `stale`:

| Action | Counts as | Meaning |
| --- | --- | --- |
| `create` | drift | A record that is not done has no issue; open one (with its priority label). |
| `label` | drift | An open issue's priority label differs from the record; add and remove labels. |
| `link` | drift | Add a missing blocked-by or sub-issue link. |
| `unlink` | drift | Remove an unexpected blocked-by or sub-issue link. |
| `body` | drift | The generated "Blocked by" section differs; rewrite it between its markers. |
| `decision-comment` | drift | A decision's question issue has no generated comment; post one. |
| `decision-comment-update` | drift | The generated comment differs from the record; PATCH it. |
| `stack` | report only | A pull request is not stacked on the branch of its required record's pull request: that branch is neither its base nor below its base in the stack. |
| `plan-complete` | note | Every step of a plan is proved and its status is not `done`. |
| `contested-step` | note | Two or more open pull requests work on one plan step: each references one of its issues (`Refs`, a closing keyword, an `issue-<n>` branch), carries its marker in the body, or edits the step in the plan's frontmatter. Only an `--apply` run reads each pull request's files to find frontmatter edits, which costs calls per open pull request; check, preview, and dry runs use the references and markers alone. Names the plan, the step, and every pull request. Quiet when the step's `pr` lists them all. |
| `restarted-step` | report only | An open pull request works on a plan step that landed (it is proved, or its issue is closed): the step lists it in `pr`, it works on the step as in `contested-step`, or its head is the step's `branch`. A merged pull request that reached the trunk covers the step, and the step's `pr` does not list it. A step still in progress, whose work lands across several pull requests, is not reported. A missing `pr` made landed work look free. Check the merged work, then list it in the step's `pr`, or close the open one. A pull request that adds itself to such a step fails its sync check. |
| `step-landed` | report only | A listed pull request merged into the plan trunk and the step lacks proof. |
| `step-pr` | report only | A pull request (open or closed) from a plan step's `branch` is not in the step's `pr`. A landed step's branch is spent: a pull request created after it landed is not reported. |
| `pr-landed` | report only | A merged stacked pull request said it closes an issue that is still open, and its commits reached the trunk. Names the issue, the pull request, and its record. |
| `stranded` | report only | A pull request merged into a branch that had already landed, so its head is not on the trunk. Names the pull request, base, and commit. |
| `base-landed` | report only | An open pull request is based on a branch that already landed; change its base to the trunk. In a pull request's check only its own base counts. |
| `closed-unproved` | report only | A tracked issue is closed while its record is not done (`met`, `shipped`, a proved step, `done`, `deferred`, `accepted`). Prove the record or reopen the issue. |
| `close` | drift | A record that is done still has an open issue; close it with a comment. |
| `comment` | drift | A record that is done has an issue that closed without the sync's "met at" comment (GitHub closed it by keyword); post the comment. |
| `warn` | report only | A record lists a number that is not an issue (a pull request, a typo), or records that track one issue disagree on its priority, links, or state. On a state disagreement (one record is done, another still needs the issue open) the sync neither closes the issue nor reports `closed-unproved`; prove the open record or stop it tracking the issue. |
| `orphan` | report only | An open bot-authored issue has a marker whose record no longer exists. |
| `unbacked` | depends on sync.unbacked | An open issue has no record or trusted marker. With `sync.unbacked: drift` the message names the record kinds that could track it. |
| `stale` | listed | A tracked open issue with no open pull request or branch and no update for `sync.stale_after_days`. Listed on stderr. The last update of the issue stands in for the last record change. |
| `needs-attention` | note | A proved plan step lists `advances` for a criterion that is neither met nor deferred. Listed on stderr. |
| `proposed-plan-proved` | note | A `proposed` plan has more than half of its steps proved; set its status to `active`. |
| `noop` | in sync | The issue already matches. |

`--check` exits 1 on any action that counts as drift. `report only` is drift that `--apply` cannot fix: a
person changes a record or a pull request. A note or a `listed` action is printed on stderr and never fails a
run. `depends on sync.unbacked` is drift, and report only, when `sync.unbacked` is `drift`, and only informational otherwise.
`--apply` performs actionable changes, but reports `orphan` and other warnings for manual resolution.
Every entry in its `warnings` output fails the run, and a failed run ends with one stderr line that
counts them by action and names the first few, such as
`apply failed: 2 findings a sync cannot fix: 1 step-pr: simplification/file-helpers (#458); 1 unbacked: #460`.
The `drift:` line of a failed `--check` names its differences the same way.
Each mirrored fact is one small function in `FACTS` (`src/ubiq/tracking/sync.py`); a new
fact adds a function and an adapter handler (`GitHub.handlers` in
`src/ubiq/tracking/github.py`), and the planner, drift check, and command stay as they are.

## Priority

A criterion's `priority` (`P1`, `P2`, or `P3`, one of the [tracking fields](../glossary/tracking-field.md)) is
mirrored as the label `<label_prefix>Pn`, for example `priority: P1`. The `_fact_priority`
function in `FACTS` plans it, and one `GitHub` handler performs it.

- An open issue that tracks the criterion carries exactly that label. A missing label
  is added, and any other label with the prefix is removed, in one `label` action
  for the issue.
- Only labels that start with the prefix are added or removed. Every other label is left alone.
  Names compare without regard to case, as GitHub does.
- Changing `priority` in the record is therefore one `label` action in the dry run. A
  label edited by hand on GitHub is the same action, so `--check` reports it as drift
  and `--apply` restores it.
- A criterion with no `priority` leaves labels unmanaged, so adopting the sync does not
  strip labels that were set by hand. A closed issue, or an issue whose criterion is
  `met`, is not relabelled.
- A new issue is created with its label.
- Several records that track one issue must agree. When their `priority` (or `requires`)
  values differ, the plan has one `warn` naming the issue, the records, and the values, and
  skips that fact for the issue until the records agree; the fix is in the records. Records
  that agree produce one action, not one each.

## Priority inheritance

A plan's `priority`, and a goal's top-level `priority`, is the default for the items it
contains. A step or criterion without its own `priority` takes its container's; an
explicit value on the item wins. The resolved value (`resolve_priority` in
`src/ubiq/tracking/sync.py`) goes through the same `_fact_priority` as any other priority, so the
dry run shows each resulting change as a `label` or `create` action.

- Adding `priority` to a plan or goal that already tracks issues relabels every
  open issue whose item has no own value. Read the dry run before `--apply`.
- A container with no `priority` changes nothing: items without their own value stay unmanaged.

A criterion's `issue` number, like each number in `issues`, names an issue the sync tracks.

A plan's own `issue` is checked the same way: it carries the plan's `priority` label, so a
plan and its umbrella issue cannot disagree. This holds for a `proposed` plan too, though
its steps mirror nothing. A plan with no `priority` leaves its issue's labels alone.

A plan with `status: done` closes its own `issue` with a comment that lists each step and
its proof (the passing scenarios, or the review), or `no proof`. A step is proved as in
[plan behavior](#plan-behavior). `ubiq check` reports E019 for a `done` plan with a step that
has no executable proof (`checks:`, `scenario: true`) and not `status: done` with a `review`. A plan that is not `done`
while every step is proved gets a `plan-complete` note naming the plan; set its status to
`done` so its issue closes. Only a person knows whether the plan will gain more steps, so the
note is never drift and never fails `--check` or `--apply`. The sync never reopens the issue.

## Sub-issues

A criterion is `part_of` one record, and the sync makes the criterion's issues
sub-issues of that record's issue. By default a criterion is part of its own goal.
An explicit `part_of` names the parent instead. A schema-bound record with an
`issue` can also declare `part_of` to link that issue to its parent.
`ubiq check` rejects more than one name for a field annotated with `single` (E009). `_fact_part_of` in `FACTS` plans it, and two `GitHub`
handlers perform it.

- **The goal's issue.** A goal gets its own issue through a goal-level `issue` field
  (`issue: 118` beside `name` and `status` in the goal's frontmatter). This is the
  smallest design that works: the sync does not create goal issues, so a goal is
  opened by hand (or by an earlier tool) and named once. A goal with no `issue` has no
  parent issue, and its criteria's issues are not nested; nothing is planned or
  reported for them.
- **Which issues.** Every issue that tracks the criterion (its `issue`, its `issues`,
  and the marked issue), open or closed, except the parent itself.
- **`link`.** An issue missing from the parent's sub-issues is added with
  `POST repos/{o}/{r}/issues/{parent}/sub_issues` and the issue's numeric `id` as
  `sub_issue_id`. GitHub allows one parent per issue, so the request sets
  `replace_parent` and moves an issue that has another parent. A new issue is created
  and then attached in the same `--apply`.
- **`unlink`.** A sub-issue of the parent that no record asks for was added on GitHub.
  `--check` reports it as drift, and `--apply` removes it with
  `DELETE repos/{o}/{r}/issues/{parent}/sub_issue` and the `sub_issue_id` in the body.
  An issue that a record moves to a different parent is a `link`, not an `unlink`.
- **`warn`.** A parent `issue` that is not an issue in the repository.
- **Reading.** The snapshot reads `GET repos/{o}/{r}/issues/{parent}/sub_issues` for each
  parent issue, so the token needs `issues: read`, as before.
- **Lagging list.** The issue list (`state=all`) can omit issues created minutes earlier,
  while a parent's `sub_issues` already lists them. The snapshot then reads each such
  sub-issue with `GET repos/{o}/{r}/issues/{n}` and adds it, so its markers and id are
  known. A sub-issue that is not in this repository (404) is left out, and an unexpected
  sub-issue that is still missing has no id, so it is a `warn`, never an `unlink`.
- **Duplicates.** When two or more open issues carry one record's marker, the record tracks
  all of them, no `create` is planned, and a `warn` names them. Close the duplicates by hand.
  A closed duplicate closed as `not_planned` is not tracked while an open issue carries
  the marker, so it is neither linked nor reported as closed-unproved.

## Pull requests

A record's `pr` (one of the [tracking fields](../glossary/tracking-field.md)) lists its implementing pull requests.
Each sync reads the open pull requests (`GET repos/{o}/{r}/pulls?state=open`): head
ref, base ref, and closing references from each PR body. REST has no closing-issues field, so the
sync reads the body for `Closes #n`, `Fixes #n`, or `Resolves #n` (also `closed`,
`fixed`, `resolved`, and `owner/repo#n` for this repository). The token needs
`pull-requests: read`.

### Stack check

When record X `requires` record Y, and Y has an open pull request, X's pull request must
be stacked on the head ref of Y's: its base is that ref, or its base is the head of an
open pull request that is stacked on it. So a linear stack may hold unrelated pull
requests between X and Y, and its bottom-to-top order is the merge order. A pull request
that is not stacked on Y's head, such as one based on the trunk or one below Y's pull
request in the stack, is a `stack` action in the dry run, which is drift and fails `--check`. The sync only reports it and
never retargets a pull request.

This repository's stack is #116, #132, #135, #145: each pull request is based on the
head ref of the one before. Its records say so:

```yaml
# sync-github.md        (head: claude/..-sync-github, base: main)
name: sync-github
pr: [132]
# tracking-fields.md    (head: claude/..-tracking-fields, base: claude/..-sync-github)
name: tracking-fields
pr: [135]
requires: [sync-github]
# requires-links.md     (head: claude/..-requires-links, base: claude/..-tracking-fields)
name: requires-links
pr: [145]
requires: [tracking-fields]
```

With those records, #145 must be stacked on `claude/..-tracking-fields`, the head of #135.
If `requires-links` required `sync-github` instead, #145 would still pass, because #132's
head is below its base. If #145 were opened against `main`, the dry run reports:

```json
{"action": "stack", "record": "requires-links", "pr": 145, "base": "main",
 "expected": ["claude/..-tracking-fields"], "requires": ["tracking fields"],
 "reason": "pull request is not stacked on the head branch of a required record's pull request"}
```

- The check covers every schema-bound frontmatter record with a `pr`, and every goal
  criterion the sync mirrors; the required record can be any record with a `pr`.
  `requires` names are shown normalized. `pr: <n>` entries in `requires` are not records.
- Only open pull requests count. When #135 merges it is no longer open, so #145 makes no
  claim until it is retargeted to the trunk; a merged or closed `pr` entry is ignored.
- A pull request has one base. A record that requires several records with open pull
  requests passes when it is stacked on the head of any of them.
- The walk down the stack follows open pull requests only, by head ref name, and stops
  at a branch it has already visited.
- `--apply` does nothing for a `stack` finding, prints it with the warnings, and exits 1.
- A pull request from a fork is compared by head ref name only.

### Landing checks

The sync also reads the 300 most recently updated closed pull requests. GitHub acts on a
closing keyword only when a pull request merges into the default branch, so a stack hides
three failures. The sync reports each and never closes or retargets anything: the record
stays the source, so prove it or add one.

- `pr-landed`: a stacked pull request said `Closes #n`, merged into another branch, and its head is
  now reachable from the trunk, yet #n is open. Repeat the closing reference in the pull
  request that reaches `main`.
- `stranded`: a pull request merged into a branch after that branch's own pull request had
  already merged into the trunk, so its commits never reached it. Land the work again in a pull
  request to the trunk whose body says `Re-lands #<n>`; once it merges, #n is no longer reported.
  The re-landing pull request must be among the closed pull requests the sync reads.
- `base-landed`: an open pull request still targets such a branch. Delete merged head
  branches, or change the base to the trunk.
- `step-pr`: a plan step with a `branch` whose branch has a pull request the step's `pr` does not list.
  A closed step whose listed pull requests all merged landed at the latest of those merges. Its
  branch is then spent, so a pull request created from it later (a session reusing the branch
  name) is not reported. While a listed merge is outside the closed pull requests the sync reads,
  the landing time is unknown and every unlisted pull request is reported.

Whether the head of a merged stacked pull request is on the trunk costs one read each
(`GET repos/{o}/{r}/compare/{default}...{sha}`). The reply names the trunk's newest commit, so it
changes with every push to the trunk and a stored ETag rarely answers it. The sync makes the read
only where the answer decides a finding (`reachable_used` in `src/ubiq/tracking/sync.py`): for a pull
request that says it closes an issue that is still open (`pr-landed`), for one whose base landed
and that no pull request re-lands (`stranded`), and for one that covers a landed step which an
open pull request works on and whose `pr` does not list it (`restarted-step`). `--record-prs`
makes it for the pull requests that cover a step it would fill. `ubiq next` makes it for every
merged stacked pull request that names an issue or whose base landed.

### Derived status: in review

An open issue carries `status: in review` when an open pull request implements it.
Sync recognizes these kinds of evidence:

- `Refs #n` (or `Part of #n`) in a commit message of the pull request, or `issue-<n>`
  in its branch name (`claude/records-issue-70`). This is the preferred way to name the
  issue of a goal criterion, which the sync closes when the criterion is met.
- A closing reference on a pull request that targets the default branch.
- A closing reference on a stacked pull request that targets the branch of another
  open pull request in the repository. GitHub enables automatic closing by keyword
  when the pull request targets the default branch.
- A record, or a plan step, whose tracked issue and `pr` link it to an open implementing pull request.

Sync removes the label when the issue closes or the last evidence of an open
implementing pull request disappears. It derives the label on every sync. An issue that
several records track gets one label action, not one per record.

### Derived status: in progress

An open issue without an open pull request carries `status: in progress` when a branch
for it exists on GitHub. Two kinds of evidence count:

- The `branch` of the plan step that tracks the issue (`GET repos/{o}/{r}/branches`). A
  `branch` written in the plan but never pushed is only a plan, so it shows no label.
- A branch named `issue-<n>`, the same rule as for pull requests. This covers an issue
  that no record tracks.

The label goes when the issue closes, when the branch is deleted (delete a branch after its pull
request merges), or when no evidence remains. On an issue a record tracks, a hand-added label is
drift that `--apply` removes, so a stale `status: in progress` cannot outlive the work.
On an issue that no record tracks, the sync only adds: it never removes a hand-added `status: `
label from an open issue, whatever the evidence, and removes the labels only when the issue
closes. (When a pull request puts such an issue in review, `in progress` gives way to `in review`.) The label is never
stored in a record. It is part of the same `label` action as `status: in review`, which
replaces it once a pull request opens.

- Pushing a branch triggers no workflow. The label appears at the next sync: a pull request
  event, a push to `main`, or a manual run.
- A `status: in review` label always wins; the two are never both present. Every other
  `status: ` label (`blocked`, `ready`, and so on) is left alone.
- Both labels apply to all issues in the repository. A draft pull request counts. On a tracked issue, a hand-added or hand-removed label is drift that `--apply` restores.
- The label name is fixed (`STATUS_PREFIX` in `src/ubiq/tracking/sync.py`) and is independent of
  `sync.label_prefix`.
- The `github-sync` workflow runs on pull request events (opened, reopened, edited,
  synchronized, closed, ready for review, converted to draft) for pull requests from this
  repository, with the default branch checked out, so the label follows pull requests.
  An edit runs it only when it changes the base: a new title or body changes no record, and
  a label that a body's closing keyword sets waits for the next sync.
  A pull request merged into the default branch is the exception: the push to `main` updates its label.
  In a stack, only the top pull request runs it, because every run syncs `main` alike. A
  closed pull request runs it at any layer, since no push to `main` follows to fix its label.
  Fork pull requests get a read-only token and no label update until a push to `main`.
- Pull request CI runs `--check --ignore-derived`: the label is the one fact that a
  pull request's own opening changes, so the check skips it. The scheduled drift job also
  passes `--ignore-derived`, so a label that lags a pull request is not drift.
  The flag also skips a "met at" comment still owed to an issue that GitHub closed by
  keyword, which waits only for the next sync of `main`. The scheduled drift job
  counts both. A check with the flag does not read the comments of those closed issues,
  which saves one read for each; it still reads the comments of a decision's question.
- Pull request CI (`sync-check`) runs `--check` on the base revision, then on the pull
  request with `--baseline` set to the base's output. It fails only on a difference that
  the pull request adds and `--apply` cannot fix, such as `step-landed` or `stack`, or on
  such a difference that names the pull request in its `pr` or `prs`, even when the base
  has it too: a `restarted-step` or `stack` finding shows on the base while the pull request
  it names is open, and that pull request causes it or has to fix it. The check reads the
  pull request's number from `GITHUB_REF`, and charges the layers below it in its stack to it
  as well, because only the top of a stack runs the check. It
  lists the other differences on stderr without failing: `pending on merge` for what
  `--apply` fixes and only the pull request adds; `pending on the base` for what `--apply`
  fixes and the base already has, such as an issue the apply run on `main` has not created
  yet (that run also reverts a fact edited by hand on GitHub, which the scheduled drift job
  reports); `already on the base` for what `--apply` cannot fix and the base already has;
  `fixed by this change` for what `--apply` cannot fix and the pull request removes; and
  `no longer pending` for what `--apply` fixes and the head no longer has, because the pull
  request removed it or an apply run finished between the two reads. When the pull request check fails, the job reads the base again and compares
  once more, because another pull request can merge and change GitHub between the two
  reads. It does not read again after a rate-limit error, which another read would only repeat. The scheduled drift job still fails on every difference.
- In `sync-check`, both checks set `UBIQ_GITHUB_READS` to one file. A `--check` run with it set
  answers each GitHub read the file holds from the file and adds the others, so the head's check
  reads nothing that the base's check read and both compare against one state of GitHub. Only
  `--check` uses the file. The job caches the base's scenario results by base commit, under the
  key that the apply run on `main` saves, so a pull request whose base is a commit of `main`
  restores them instead of running the base's scenarios. It does not cache the base's drift,
  which depends on GitHub too.
- With `UBIQ_GITHUB_ETAGS` set to a file, every `ubiq sync github` run that reads GitHub keeps each
  GET reply with its ETag in that gzipped JSON file (URLs, ETags and bodies; no token), and sends the
  ETag as `If-None-Match` on the next read of the same URL. GitHub answers an unchanged reply with
  304, which does not count against the rate limit, and the run uses the kept body. A kept body is
  never used without that 304, writes never use the file, and each page of a list has its own ETag.
  A missing or corrupt file means plain requests. A run that finishes keeps only what it read, so the
  file holds one pass of reads. It sits below `UBIQ_GITHUB_READS`, so a read the checks share is not
  sent twice. The run prints how many reads it made and how many were answered 304 on stderr.
  The `apply` job and the nightly `drift` job keep the file in an `actions/cache` entry named by its
  content and saved only on `main` (a pull request run's cache is out of reach of other refs), and
  the `apply`, `drift` and `sync-check` jobs restore the newest entry (`restore-keys`), which a pull
  request run finds on the default branch. `sync-check` runs the base's code, so the first run
  after this lands on a base that lacks it reads plainly.

## Requires

A criterion's `requires` (one of the [tracking fields](../glossary/tracking-field.md)) is mirrored two ways. A name
that resolves to a record with an `issue` (a feature record, for example) becomes a
native GitHub blocked-by link on the criterion's open issue. An entry `"pr: <n>"`
cannot be a link, because GitHub rejects a pull request as a blocker ("Target issue may
only be an issue"), so it becomes text.

- `_fact_requires` plans `link` (POST `issues/{n}/dependencies/blocked_by` with the
  blocker's numeric `issue_id`) for each missing link and `unlink` (DELETE
  `.../blocked_by/{issue_id}`) for each extra one. Both are drift, so adding or removing
  a `requires` entry is one action in the dry run, and a link added by hand is reported
  and removed by `--apply`.
- The snapshot reads an issue's links (GET `.../blocked_by`) only when its
  `issue_dependencies_summary.total_blocked_by` is above zero (`blocked_by` counts open
  blockers only, so it would hide a link to a closed issue). It does not read the links of
  a closed issue, in any mode: `_fact_requires` compares the links of open issues only, and
  the sync never reopens an issue.
- `_fact_body` plans a `body` action that writes one line, `Blocked by: #12, #15
  (pull requests, generated from requires)`, between `<!-- ubiq-blocked-by:begin -->` and
  `<!-- ubiq-blocked-by:end -->`. The section is appended when missing, replaced in
  place when it differs, and removed when no `pr:` entry remains. Text outside the
  markers is never changed.
- A criterion with no `requires` removes the generated section and leaves native links alone; `requires: []`
  removes every link. A name that resolves to no record with an `issue` makes no link. A
  required issue that is not in the repository is a `warn`.

## Goal behavior

- A criterion that is neither `met` nor `deferred`, lists no `issues`, and has no issue with the
  marker `<!-- ubiq-goal: <name> <AC> -->` gets a new issue. With
  `create: prioritized`, it gets one only when the criterion or its goal sets a
  `priority`; a criterion without one is still tracked through listed and marked issues.
- A criterion with `assessed_in` is assessed by the criterion it names, so it is not
  mirrored at all.
- A criterion that is `met` closes its listed and marked issues that are open,
  with a "met at `<commit>`" comment that names the scenarios or the review.
- A criterion with `assessment: deferred` closes its listed and marked issues that are open
  as not planned, with a comment that quotes its `gap`, and never gets a new issue. An issue
  that was already closed gets no comment. A goal criterion's issue closed as not planned on
  GitHub while the record is not `deferred` is a `warn` (drift): set the criterion `deferred`,
  or reopen the issue.
- An issue that closed before the sync could (a closing keyword on merge, or by hand)
  still gets that comment, once, for every record kind that closes with a proof comment
  (criteria, features, and plan steps). The sync reads the bot's comments only for the closed
  issues of met criteria.
- A pull request that closes an unmet criterion's own issue (the one carrying its
  marker) by keyword, in its body or a commit message, is a `warn`, and fails
  `--check`: write `Refs #n` so that the issue closes when the criterion is met. Issues
  a criterion lists in `issues:` are work items, and their pull requests may close them.
  A plan step's issues get the same `warn` while the step is unproved (see
  [plan behavior](#plan-behavior)).
- Only markers in issues opened by `github-actions[bot]` count, because anyone
  can write a marker into an issue. Listed issues are trusted.
- An open bot-authored issue with a marker whose record no longer exists is an `orphan`
  finding, including after a record or item is renamed or deleted. It fails `--check` and
  `--apply`, and the finding does not edit or close the issue. An explicitly listed issue
  remains tracked by the record that lists it. A plan step that moved or was renamed names
  the step it was in `moved_from` ([plan records](spec.md#plan-records)) and adopts the
  issue it lists in `issue`: the old step marker on that issue is no orphan, and `_fact_body`
  plans a `body` action that replaces it with the step's own marker. The old marker on
  any other issue is still an orphan. When a step lists the orphan's issue but its
  `moved_from` does not name the old step, the finding names that step and says to add
  `moved_from` to it.
- An open issue that no record names (not as `issue`, `issues`, or `question`, and with no marker
  from the bot) is an `unbacked` action in the plan. It is information, not drift: `--check` still
  passes and prints the numbers on stderr (`--apply` prints them too), so file a record for the
  work or close the issue.
- The sync never reopens an issue, edits a title, or touches other issues.

Limits: deleting
a record leaves its issues open. An issue created with a personal token has no
bot author, so list its number in `issues:` to track it.

## Criterion scenarios

A goal criterion can be accepted by Gherkin scenarios instead of a recorded review.
Its frontmatter sets `scenario: true` and stores nothing else about its state: no
`assessment`, `support`, `gap`, or `review`. The scenarios sit in the feature file
beside the goal, `<goal>.feature`, each tagged with the criterion's label:

```gherkin
@AC1
Scenario: A part registered by configuration alone is a checked reference
  Given the part "checkout" in "skills/_shared/checkout.md"
  ...
```

- `ubiq check` reports E016 when a `scenario: true` criterion has no tagged scenario,
  and when a tag names no such criterion. A tag on `Feature:` applies to every scenario.
  The same check covers a [feature record](#feature-records) with `scenario: true` (tag
  `@<name>`) and a [plan step](#plan-behavior) with `scenario: true` (tag `@<step>`).
- `pytest -p ubiq.pytest_plugin --ubiq-results FILE` writes each scenario's outcome.
  The plugin ships with the package but loads only when named with `-p`, so other
  test suites never see it; scenarios run with pytest-bdd
  ([decision 0002](decisions/0002-gherkin-binding.md)). Results identify the feature,
  declaration line, and outline example values and index. Regenerate reports written
  by older plugin versions before using them as evidence. The plugin collects the
  workers' reports under pytest-xdist, so `run_sync_scenarios.py` runs with `-n auto`.
- `ubiq sync github --results FILE` treats the criterion as met exactly when every
  declared case tagged with it, including each outline row, passed, and closes its
  issues with a comment naming the commit. Without `--results`, or when a case did not
  run, the criterion stays open. A run with an execution error (collection, setup or
  teardown error, missing step definition) or duplicate or unknown rows certifies
  nothing.
- A scenario that fails after its criterion's issues closed opens a new
  `Regression:` issue, even when an execution error elsewhere in the run withholds
  passes. A missing step or teardown error is recorded as `error`, not as a failure,
  so it never opens a regression. The sync still never reopens an issue.
- A goal's own `issue` closes when every criterion holds: a scenario criterion passed,
  any other criterion is `met`, and an `assessed_in` criterion holds when the one it
  names does. Nothing creates the goal issue.

Each sync workflow runs `tests/scenarios` and every [cited test](#cited-tests) in the
checkout it evaluates and passes its results to the sync command. A scenario failure can open a regression; collection,
setup, or other execution errors stop the sync instead. The approval that matters is
the review of the scenario text in the pull request that adds it.

## Cited tests

A goal criterion, a plan step, or a feature record can be proved by the tests it cites in
`checks:`. They work like tagged scenarios, with a test function as the unit of proof instead
of a Gherkin case. Each entry is a group: the path of a pytest file, mapped to the names of the
tests in it, so the path is written once ([decision 0042](decisions/0042-grouped-checks.md)):

```yaml
criteria:
  AC3:
    checks:
      - tests/test_sync.py:
          - test_check_exits_nonzero_on_drift_and_zero_when_in_sync
          - test_pull_request_workflow_checks_base_code_and_previews_head_code
      - tests/test_index.py:
          - test_a_check_reads_each_schema_bound_file_once
```

A group stands for the pytest node id `PATH::NAME` of each name, in its place, and every reader
of `checks:` sees those node ids. A test is cited only in the group of its file: a node id
written as a string, such as `tests/test_sync.py::test_drift`, is E020, and the message names
the group to write. Write each group as a block list, one test name per line, even a group of
one, so adding or removing a test changes one line of the diff.

A name in a group is `test` or `Class::test`. A formal citation is the only string entry.
`ubiq check` reports E020 for a node id cited twice and for two groups of one test file in one
`checks:` list: each file's tests are one group. Two records may cite the same file.

- The record is met, done, or shipped exactly when every cited test passed on `main`.
  A node id covers each of its parametrized cases. A test that was not run, was skipped,
  or errored withholds the pass; a failure after the issue closed opens a `Regression:`
  issue. A criterion that cites tests stores no `assessment`, `support`, `gap`, or
  `review`, as a scenario criterion does.
- A record can declare both `scenario: true` and `checks:`; then both must pass. A record
  with executable proof is never closed by a `review` instead.
- `ubiq check` reports E020 for a cited test that names no test function or method in the
  repository, at the line that cites it, so a renamed test fails the pull request that
  renames it.
- CI fails a pull request that edits or deletes a test function, decorators included,
  that a record cites at the merge base, unless the pull request also changes that
  criterion, step, or feature, so its reviewer sees the edit
  ([cited_test_edits.py](../scripts/cited_test_edits.py)). Helpers and fixtures that the
  test calls are not compared.
- A test edit that keeps its citation, such as a refactor of the call form with the same
  assertions, is acknowledged by an `edits:` entry on the record part that cites the test:
  `{test: NODE_ID, why: TEXT}`. Don't rename the test to change its citation. The
  entry is for the pull request that adds it: CI reports one that names a test the record
  doesn't cite or the pull request doesn't edit, and one left from an earlier pull request
  when a later pull request changes the same step, criterion, or feature, so the entry
  leaves with the next change to its record. A pull request that edits the test again
  replaces the earlier entry with one that gives its own `why`.
- In this repository, CI runs `scripts/cited_checks_fail_on_base.py` on each pull request.
  It fails when a test that the pull request newly cites in a record's `checks:` exists at
  the merge base and passes there, because that test proves nothing about the change. A
  newly cited test that does not exist at the merge base passes. So does any test cited by
  a goal criterion: a criterion records the state of the repository, not new work, so a test
  that already passes may be its proof (decision 0039). A plan step or a feature that cites a
  passing test still fails. Renaming a step or moving
  a record makes its cited tests count as new.
- The pytest plugin records the outcome of every test it runs beside the scenario
  outcomes, and `scripts/run_sync_scenarios.py` adds every cited test to the scenario run,
  so one results file holds every proof.

### Formal citations

An entry of `checks:` can also cite a model check or a proof as `CHECKER:PATH#NAME`.
[Decision 0030](decisions/0030-evidence-citations.md) owns the form, the checkers, and what
`ubiq check` reads in each kind of file. A pytest test is never a string entry; it is cited in
the group of its file.

```yaml
steps:
  claim-model:
    checks:
      - tests/test_claims.py:
          - test_a_step_has_one_owner
      - tla:specs/claim.tla#NoDoubleClaim
```

- `ubiq check` reports E020 for a formal citation whose checker is unknown, whose file has
  the wrong suffix, is missing, or is outside the repository, or whose file defines nothing
  of that name. It reads the file as text and runs no checker. A name in a comment does not
  count.
- Ubiq runs no checker. The result of a formal citation is a row of `checks` in the results
  file, as a test's is, with the citation exactly as the record writes it as `test`. With
  no row the citation withholds the pass, and `failed` fails the record. Nothing in this
  repository writes such a row yet.
- When a record cites a formal check, the proof text that a closing comment quotes names
  the strength of each citation after it: ``Every cited check passed at <sha>: `tests/test_claims.py::test_a_step_has_one_owner`
  (example), `tla:specs/claim.tla#NoDoubleClaim` (model).`` The strengths are a label for
  each citation, which decision 0030 defines, and ubiq never merges them into one. A
  record that cites only tests keeps the text it had before: ``Every cited test passed at
  <sha>: `tests/test_claims.py::test_a_step_has_one_owner`.``
- `scripts/run_sync_scenarios.py` hands pytest the cited tests only. The two pull request
  checks above read cited tests only: neither compares nor runs a cited model or proof.
- An issue body lists every citation and tells its reader to run pytest on the tests alone.

Write the proof first. Each acceptance criterion of an issue becomes a cited test or a
tagged scenario before the work starts; it fails until the work lands, and its passing run
on `main` closes the issue. A criterion that no test can decide is rewritten until one can:
"CI checks drift nightly" becomes a test that runs the workflow's own job. Only what stays
a matter of judgment keeps a `review`, and the review says why in `untestable`. `ubiq
check` reports W014 for a record proved by a review alone without that reason. The
[track-work skill](../skills/track-work/SKILL.md) walks through it.

An agent proposes a `review`, and the owner signs it by merging the pull request that
adds it. The review's `by` names the owner, and an agent never puts its own name there.
Reviews on `main` that an agent signed before this rule are history and stay as they are.

## Trials

A goal criterion can name a [trial](trials/README.md) in `trial:`, next to `scenario: true` and
`checks:` ([decision 0023](decisions/0023-trials-outside-ci.md)). It stores no `assessment`, `support`,
`gap`, or `review`, and a criterion that declares more than one kind of proof is met when each passes.
Nothing in the sync starts an agent: it reads the committed result of the trial.

- With `--results`, the criterion is met exactly when the trial's result file is fresh, records every run
  of every task, and its runs pass at the trial's threshold. The sync closes the criterion's issues with a
  comment that names the commit. A stale, unreadable, or missing result leaves the issue open. The sync
  reads the recorded verdicts; `ubiq check` grades each recorded output again (E023).
- A fresh result that fails after the issues closed opens a `Regression:` issue, as a failing scenario
  does. The sync still never reopens an issue.
- `ubiq next` prints a note for each criterion whose trial has no result, an unreadable one, or a stale
  one, naming the inputs that changed. A proved step that advances such a criterion is a
  `needs-attention` action, as for any criterion that is not met.

## Plan behavior

A `plan` record (see [plan records](spec.md#plan-records)) syncs each of its steps as one
item, with the marker `<!-- ubiq-plan: <plan> <step> -->`.

- The plan's own `issue` is optional. An active plan that names none gets an issue that the
  sync opens, with the marker `<!-- ubiq-plan: <plan> -->` and the plan's heading in its
  title. A proposed, done, or
  abandoned plan that names none gets none, and a plan that names its `issue` keeps it. The
  plan marker has one word after `ubiq-plan:` and a step marker two, so neither is read as
  the other, and a plan's marker is no orphan while the plan exists.

- A step that lists an `issue` tracks that issue. An active plan opens a new issue for
  a step with no `issue`, no `pr`, and no issue with its marker. A step that names a `pr` and no `issue` is
  tracked by that pull request and gets no issue. If an open issue already carries its marker, the
  plan has a `warn` naming the issue, because nothing would close it; add the number as the step's `issue`.
  `ubiq check` reports [W017](spec.md#diagnostics) for a step whose issue no proof can close.
- An active or done plan closes each step's issue when that step has proof, without
  waiting for the other steps or the plan's own `done`. Cite the tests that prove it
  in `checks:` ([cited tests](#cited-tests)), or set `scenario: true` and tag the step's
  cases `@<step>` in the `.feature` file beside the plan, bound under `tests/scenarios`.
  With `--results`, every cited test and tagged case must pass. Only a step that no test
  can prove keeps manual proof: `status: done` and a `review` with the reviewer's `by`,
  `note`, `at` (the reviewed commit), `date`, and why it is `untestable`. The sync comments on any tracked issue
  that lacks the proof comment, including one already closed. An exact copy of
  the proof counts, including a comment posted with a personal token.
- An open pull request that closes an unproved step's open issue by keyword (its `issue`, or the
  issue that carries its marker), in its body or a commit message, is a `warn`, and fails
  `--check`: GitHub would close the issue on merge whatever the proof says. Write `Refs #n`, so
  that the issue closes when the step is proved. A step proved at the checked revision is
  quiet. An issue that closed anyway is `closed-unproved`; the sync does not reopen it.
- Each unproved step with a listed PR merged into the plan's `trunk` reports
  `step-landed` drift for that PR, unless the step is partial. The sync leaves the issue's state alone.
- A step that lands in parts sets `remaining`: what its merged pull requests did not deliver
  ([decision 0044](decisions/0044-partial-steps.md)). It needs a `pr`, and it cannot be set next
  to `checks`, `scenario`, `status`, or `review`. The sync reports no `step-landed` for it, W017
  skips it, and its issue stays open. The pull request that finishes the step adds its number to
  `pr`, adds the route to proof, and removes `remaining`. It learns whether a
  listed pull request merged, and into which base, from the closed pull requests it reads anyway;
  only a listed number outside those 300 costs a read of its own.
  A proposed or abandoned plan skips step mirroring.
- Each step's issue becomes a sub-issue of the plan's issue. When the plan names no `issue`,
  the parent is the issue that carries the plan's marker, and the snapshot reads its sub-issues.
  Until that issue exists, the step's sub-issue links wait with a `warn`; when the same run
  opens it, the `warn` carries `pending: true`, and the next run links the steps. The step's `requires` are
  mirrored like a criterion's (see [Requires](#requires)): a required step becomes a
  blocked-by link on the step's open issue. A required step is found by its `issue`, in this
  plan or another (`<plan>/<step>`), or, when it has none, by the marker of the issue the sync
  opened for it (`requires_markers`). If neither exists yet, the plan has a `warn` and that
  step's links are left alone until the issue exists; nothing is unlinked meanwhile. When the
  same run creates that issue, the `warn` carries `pending: true`: the next run links it, so
  it fails neither `--apply` nor a pull request's sync check. A step
  that has only a `pr` makes no link. A step that omits `requires` leaves its links alone;
  `requires: []` means no blockers, so a link added by hand is drift. An active plan is
  compared with GitHub. A `proposed` plan mirrors nothing, so its links are not compared.
  Two plans with the same `name` make a `<plan>/<step>` name ambiguous; the sync warns on stderr.
- A step's `priority` is optional. A step without one takes the plan's (see
  [Priority inheritance](#priority-inheritance)).
- A step's `pr` records that its work merged. `ubiq sync github --record-prs` writes it, so no
  person has to: for each step of an active or done plan that names no `pr` while it is proved or
  its `issue` is closed, it finds the merged pull requests that reached the trunk and cover the
  step (its `branch`, a closing keyword or `Refs #n` for its issue, an `issue-<n>` branch, or its
  marker in the body), among the 300 most recently updated closed ones. When none does, it uses
  the pull requests that brought the commits that last changed the step's cited tests,
  `scenario: true`, or `status: done` line (`git blame`, then
  `GET repos/{o}/{r}/commits/{sha}/pulls`). When a stack landed through its bottom pull request,
  it names the layer merged into it whose own diff wrote those lines. A step with no `issue` whose
  marker is on an issue the sync opened also gets that `issue`, so it keeps tracking it. A step that
  already names a `pr` and no `issue`, because an earlier run wrote the `pr` before the sync opened
  the issue, gets that `issue` on the next run. It adds
  `pr` as the step's last field. An active plan with no `issue` gets `issue: <n>` after its
  `status`, where `<n>` is the issue that carries the plan's marker. It prints what it wrote,
  and what it could not match, as JSON. It edits only the plan and feature files in the checkout.
  In this repository the `record-prs` job of the sync workflow runs it on `main` and commits the
  change once the required checks pass on it. `ubiq check --results FILE --github` reports each
  step it would fill as [W019](spec.md#diagnostics).
- The same run writes the status that the proof decides ([AC14](goals/work-tracking-goal.md)).
  An active plan whose every step is proved gets `status: done`, which closes the plan's issue on the
  next sync, so no person marks it. A proposed plan keeps its `proposed-plan-proved` note. Until the
  job runs, a finished plan that is not `done` gets the `plan-complete` note, which is never drift.
- A proved step that lists `advances` entries ([plan records](spec.md#plan-records)) for a
  criterion that is neither met nor deferred gets a `needs-attention` action and a stderr line.
  A criterion proved by tests or scenarios that have no results yet is not reported.
  It is not drift, so `--check`, `--baseline`, and `--apply` do not fail on it.

### Work that can start

`ubiq next` reports the work that can start, from the same plan records and proof. It
writes nothing and always exits 0; it names on stderr what it could not read, and it marks
the steps it could not verify in its output.

```sh
ubiq next                      # each active or proposed plan's startable steps
ubiq next --json               # the same report as JSON
ubiq next --results FILE       # decide the steps that cite tests or tag scenarios
```

- A step is done when it has the proof that closes its issue. A step is ready when it is
  not done and every step in its `requires`, in this plan or another (`<plan>/<step>`), is done.
- With `GITHUB_TOKEN` and a repository (`--repo`, `sync.repo`, or `GITHUB_REPOSITORY`), each
  ready step lists the open pull requests that cover it: its `pr`, or one whose head is its
  `branch`. Without them, every `pr` the step lists counts, open or not, and no step is free:
  each ready step has `status: unverified` in the JSON and reads `unverified, not known free` in
  the text, because merged work that no `pr` names is not seen. A step has `status: ready` only
  when the open and the closed pull requests were read. The exit code stays 0, since the output
  carries the gap and exit 2 is for a run that could not report
  ([command surface](decisions/0024-command-surface.md)).
- Without `--results`, a step that declares tests or scenarios cannot be decided. It is
  listed as undecided instead of ready, and a step that requires it is not ready.
- A proposed plan also lists its steps that have no `issue`.
- With GitHub, the closed pull requests are read too. A step that would be ready but whose work
  merged, through a pull request in its `pr` or one that covers it as `--record-prs` reads it, is
  listed under `landed` instead: prove it or record it, don't start it again. A missing `pr` is not
  evidence that a step is free ([picking free work](plans/README.md#picking-free-work)).

### Claiming a step

`ubiq claim PLAN STEP` claims a ready step by creating the branch `claim/PLAN/STEP`
([decision 0034](decisions/0034-atomic-step-claim.md)). It needs `GITHUB_TOKEN` and a repository,
as `ubiq next` does, and it claims only a step that `ubiq next` lists as ready with the pull
requests read: not proved, not landed, not covered by an open pull request, and with every
required step proved. The branch starts with one empty commit on the plan's `trunk` whose message
names the step and the session (`--session`, or `$UBIQ_SESSION`).

```sh
ubiq claim checked-evidence claim-command --session "$SESSION"
```

GitHub creates a reference only when it does not exist, so of two sessions that claim one step,
one succeeds. The command exits 0 when it claimed the step, 1 when the step is not free or the
branch exists (the message names the holder), and 2 when it could not try.

A reply lost after GitHub created the branch exits 2 with the branch in place, so a retry reports the
step held by the caller's own session; check the holder named before you delete the branch.

[`ubiq query`](query.md) selects records by exact field values, so it cannot work out which
prerequisites are done. `ubiq adoption --plan --next` lists the ubiq features a repository has not adopted.

## Feature records

A `kind: feature` entry mirrors [feature records](features.md) (`src/ubiq/features/*.md`),
one issue per feature, with the same actions as goals.

- A `planned` feature that has no `issue` and no issue marked
  `<!-- ubiq-feature: <name> -->` gets a new issue (a `create`), titled
  `<name>: <summary>`, with its `priority` label if it sets one.
- A feature with `issue: N` tracks that issue. Set `issue` to link work that already
  has one; leave it out to let the sync create one, then add the number if you want it listed.
- A `shipped` feature closes its open tracked issues with a comment (a `close`). A
  record with no `status` is shipped, so adopting the kind creates nothing for existing
  records and closes only issues they name.
- Nothing is reopened: setting a shipped feature back to `planned` leaves a closed
  issue closed.
- A feature can be proved instead of marked. Cite its tests in `checks:`
  ([cited tests](#cited-tests)), or set `scenario: true` and tag its cases `@<name>` in
  `<record>.feature` beside the record (`src/ubiq/features/<name>.feature`), bound by
  `tests/scenarios/test_feature_scenarios.py`. With `--results`, the issue closes with a
  comment naming the commit and the proof exactly when all of it passed on `main`;
  `status` does not decide it. The `record-prs` job then writes `status: shipped` into a
  `planned` record whose proof passed, so the record agrees with its issue. Without
  results, or with one case failed, the issue stays open, and a failure after the issue
  closed opens a `Regression:` issue ([criterion scenarios](#criterion-scenarios)).
- A feature that no test can prove keeps the hand route, `status: shipped`, and adds a
  `review` with `by`, `note`, `at` (the reviewed commit), `date`, and why it is
  `untestable`. The close comment quotes it. `ubiq check` reports W011 for `status:
  shipped` with no proof, and W014 for a review without `untestable`.

## Decision behavior

A `decision` record (see [decision records](spec.md#decision-records)) is mirrored as one
comment on the issue its `question` names, and closes that issue.

- An `accepted`, `superseded`, or `rejected` decision gets exactly one generated comment, which starts
  with `<!-- ubiq-decision: <name> -->` and ends with `<!-- /ubiq-decision: <name> -->`
  (`_fact_comment` in `FACTS`; the `decision-comment` and `decision-comment-update` handlers).
  Editing the record changes the comment in place with
  `PATCH /repos/{owner}/{repo}/issues/comments/{id}`, so `--check` reports an edited record
  or an edited comment as drift.
- Only a comment written by `github-actions[bot]` that starts with the marker is read or
  edited. A person's comment, even one that copies the marker, is never touched and does not
  count; the sync then posts its own. A second generated comment is a `warn`. A comment made
  with a personal token has no bot author, so run `--apply` from the workflow.
- A `superseded` decision's comment says `superseded by <name>` with the replacement's
  question and date, taken from the record whose `supersedes` names it.
- A `rejected` decision's comment says `rejected by <name>` the same way, taken from the
  accepted or superseded record whose `rejects` names it.
- An `accepted`, `superseded`, or `rejected` decision closes its question issue if it is open, unless the
  record sets `closes: false` (default `true`), for a `question` that is a tracking issue with
  other work under it; the comment is still posted. The sync
  never reopens an issue, and a `proposed` decision mirrors nothing.
- A decision that does not close its question has no say over the issue's state. A
  `proposed` decision, or one with `closes: false`, never disagrees with a record that
  closes the issue, and a closed question is not `closed-unproved` drift for it.
- A `question` that is not an issue (a pull request, a typo) is a `warn`, so
  `--check` fails.
- The sync reads the comments of the question issues only.

The map's "Decisions so far" list is generated as Markdown in `docs/decisions/README.md`
(`ubiq maps --write`) and kept current by `ubiq check`. Mirroring that block into the
wayfinder map issue body is follow-up work: the sync has no fact for an issue body yet, and
the map issue is not a record.

## What the sync writes

The sync never writes to git: no commits, no branches, no pull requests. It
reads records (from the working tree, or from a revision with `--ref`, through a
read-only `git show`) and writes only to GitHub issues and their generated comments, and only with
`--apply`. Changing a fact means a pull request that edits the record.

## Drift and pending changes

Drift is GitHub disagreeing with the plan produced by a revision's code and
records. On a pull request, CI reads the drift of the base (the merge commit's
first parent, in a separate worktree) and of the merge commit, and compares them.
CI runs its scenarios in the base worktree and supplies those results to the check;
a base that collects no scenario tests fails the check rather than inventing evidence.
The steps are subcommands of [sync_check.sh](../scripts/sync_check.sh), which the tests run.

The `compare` step also prints the pending list as "Pending on merge" in the job summary,
using the scenarios run at the merge commit. CI caches the base's scenario results by base
commit, so a rerun, or a pull request whose base the apply run on `main` has synced, runs
the scenarios once less. The workflow's `scenarios` job saves them as soon as they run, and
`apply` saves them before its sync when it has to run them itself, because a sync with findings
fails the job and a job that fails saves no cache at its end. The `record-prs` job and the
nightly drift check restore the same results instead of running the scenarios again.
[run_sync_scenarios.py](../scripts/run_sync_scenarios.py) writes each
feature path relative to the checkout, so a job that checks the commit out elsewhere reads them.

The pull request checks use the current state of GitHub when the revision
supports pull request sync. Opening, editing, retargeting, or closing a pull
request can change review labels between pushes to `main`. Use the manual
`github-sync` workflow to apply those changes between pushes.

## Workflow

`.github/workflows/github-sync.yml` runs `--apply` on every push to `main`, on manual
dispatch, and on pull request events from this repository. A pull request merged into
`main`, alone or in a stack, applies only from the push. Apply runs wait in one queue,
so two never write at once. A pull request run that finds a newer run of the workflow
still waiting for its own `apply` job ends without syncing
([sync_queue.py](../scripts/sync_queue.py)), because every run syncs every record as
GitHub is when it starts; pushes and dispatches never end this way. The scenario results
are cached by the commit of `main`, so runs on one commit run the scenarios once. A
`scenarios` job runs them before `apply` joins the queue, so the queue holds only the sync;
`apply` runs them itself only when `main` moved while it waited. The workflow has no `paths:` filter, because GitHub path
filters cannot read `sync.records` from `ubiq.yaml`, and a plan with nothing to do is cheap. A
daily schedule runs `--check --ignore-derived` against `main`, reports edits made on GitHub in
the step summary, and may fail the run; it never applies. The apply and scheduled
check run scenarios from their own checkout. Apply names that checkout commit in
closure comments, including for pull request events where the event SHA can differ.

A pull request run checks out `main`, not the pull request, so its findings are drift on
`main`. It still applies and writes the plan to the step summary, but a finding (exit 1)
exits 0 with a notice: the push run on `main` fails on drift there, and `sync-check` fails on
drift the pull request adds. Any other nonzero status is an error, such as a rate-limit 403,
an apply that stopped part way, or a crash: the sync of `main` did not complete. The run still
exits 0, because the pull request cannot fix it, but it adds an `::error` annotation that names
the status. Runs on `main` (push and manual dispatch) fail on findings and on errors.
