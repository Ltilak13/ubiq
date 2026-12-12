# Plans

Each plan in this folder is a record: an ordered set of steps, each proved by the tests it
cites or the scenarios it tags. The [GitHub sync](../github-sync.md#plan-behavior) opens and
closes each step's issue from the record, and [adding work](../agents/add-work.md) says how to
add or schedule a step.

## Picking free work

A step whose `pr` is empty is not free by that fact alone. Its work can have merged without
anyone recording the pull request. Before you call a step free and start it:

1. Run the cited tests and scenarios, then `ubiq next --results FILE` with `GITHUB_TOKEN` set
   ([work that can start](../github-sync.md#work-that-can-start)). A step it lists under
   `landed` already has merged work: prove it or record it, don't start it again.
2. Search the open and the merged pull requests for the step's issue, its branch, and its name.
   An open one means someone else holds it, and a merged one means it landed.
3. Run `ubiq check --results FILE --github`. A W019 names a step that landed, by its proof or its
   closed issue, and names no `pr`.

Nobody has to fill in `pr` by hand. The `record-prs` job in the
[sync workflow](../../.github/workflows/github-sync.yml) writes it on `main` when a step lands.
A pull request that works on a step whose merged pull request the step doesn't list fails the
sync check with `restarted-step`.
