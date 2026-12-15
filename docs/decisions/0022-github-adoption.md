---
name: github-adoption
question: 134
status: proposed
accept_on_merge: true
closes: false
decided: 2026-12-12
by: proposed in a Claude Code session on 2026-12-12, for step github-adoption of plan view-sync
built: false
options: [keep the mirror one-directional, apply GitHub edits to git from CI, print the frontmatter patch that adopts a GitHub edit]
outcome:
  - GitHub issues stay a view of the records, and a hand edit on GitHub is still drift. A person can now adopt an edit instead of losing it. `ubiq sync --from github` prints the frontmatter patch that would make the records match GitHub, for a priority label, a blocked-by link, and a sub-issue.
  - "`ubiq sync --from github` follows the writing-command rule: a dry run prints the patch as a unified diff and exits 1 when there is one, and `--write` applies it to the working tree. Nothing commits it: a person or a model reviews the patch and opens a pull request."
  - CI never writes to git. The scheduled drift job prints the same patch in its summary beside the drift, so whoever reads the failure can adopt the edit or let `--apply` restore the record's value.
  - "`ubiq sync github --apply` keeps restoring drifted facts on each push to `main`. Until an edit is adopted in a merged pull request, the record wins. This decision adds a way back. It does not change which side wins."
  - The baseline is the records on `main`, which the last `--apply` mirrored. A GitHub fact that differs from them is an edit on GitHub. The run adopts it only when the working tree's record still has the value from `main`. When the record changed too, the run names both and writes nothing, as decision 0021's conflict rule says.
  - Each adopted fact maps back through the same `FACTS` entry that mirrors it, so a fact that ubiq does not mirror cannot be adopted.
---

# Adopt GitHub edits as a frontmatter patch

Issue #118 made frontmatter the single source for work tracking. GitHub mirrors it in one
direction, and `ubiq sync github --apply` restores a fact edited by hand on GitHub, such as
a priority label or a blocked-by link ([priority](../github-sync.md#priority),
[requires](../github-sync.md#requires)). An edit on GitHub is therefore always lost. The
sync reports it as drift, and the next `--apply` reverts it.

The [view-sync plan](../plans/view-sync.md) treats every generated surface as a view that
can carry an edit back. Step `github-adoption` asks for the same on GitHub, and #134 asks
for `ubiq sync --from github`. That reverses part of #118's rule, so the plan waits for
this decision before the step starts.

## Options

- **Keep the mirror one-directional.** No change. A triager who sets a priority label on
  GitHub loses it, and has to find the record and edit it instead.
- **Apply GitHub edits to git from CI.** A scheduled job commits the adopted facts. That
  breaks the rule that the sync never writes to git, which keeps CI from holding push
  rights and keeps every record change reviewable in a pull request.
- **Print the frontmatter patch.** `ubiq sync --from github` turns each GitHub edit into
  the frontmatter edit that adopts it, and someone applies and reviews it. CI only prints
  the patch.

The patch is the outcome. It reverses #118 only where #118 discards information: a hand
edit is still drift, and the record still wins until a reviewed change adopts the edit.

## What changes

| Before | After |
| --- | --- |
| A hand edit on GitHub is drift that `--apply` reverts. | Unchanged, and `--from github` can turn it into a frontmatter patch first. |
| The scheduled drift job lists the drift. | It also prints the patch that would adopt it. |
| The sync never writes to git. | Unchanged. `--write` edits the working tree of whoever runs it, and nothing commits. |

## Open for review

- Whether a sub-issue added on GitHub should adopt as `part_of` on the child's record, or
  as a criterion or step of the parent's record. The step starts with priority labels
  and blocked-by links, which map to one field each.
- Whether the scheduled job's patch should go in its summary only, or also in an issue
  comment on the drifted issue.
