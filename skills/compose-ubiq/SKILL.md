---
name: compose-ubiq
description: Refactor repeated skill text into shared parts and declared edges, using ubiq's overlap report and composition checks as the baseline and the proof.
---

# Compose skills with ubiq

Use this skill in a skill repository that sets `edges` in `ubiq.yaml`, when the owner asks
for a refactor or a [maintain-ubiq](../maintain-ubiq/SKILL.md) pass hands off overlap clusters or W005 drift.
ubiq reports repeated text and broken edges; this skill decides what becomes a shared part.
Change skill text only within the scope the owner authorized.

Run `python3 -m ubiq.cli` if `ubiq` is not on `PATH`.

## 1. Record the baseline

1. Confirm that `ubiq.yaml` sets `edges`, with `install` globs that match what installers copy.
   If it doesn't, propose the section and wait for the owner. Composition checks need it.
2. Run `ubiq check --json`. Keep the result as the baseline.
   If it reports errors, fix them through [maintain-ubiq](../maintain-ubiq/SKILL.md) first.
3. Run `ubiq overlap --json`. Add `--unit line` for prose with one sentence on each line.

**Done when:** you have a passing baseline and the list of overlap clusters.

## 2. Decide each cluster

Record one decision for each cluster in a table with three columns: cluster, decision, and reason.

- **Extract a part** when the cluster holds one rule that must change together.
  An example is a precondition that six skills repeat in different words.
- **Extract a script** when the cluster holds a procedure that a command can run:
  the same commands in the same order, with no decision between them.
  Keep the text when a caller changes a step on purpose, or when the reader must judge a result.
- **Invoke the composite skill** when the repeated text only calls other skills.
  If the composite blocks model invocation (W003), keep the text and record that reason.
- **Keep the copies** when one of these conditions is true. Record the condition.
  - The match is coincidental.
  - The text is one line, and an include costs one more file read.
  - No directory that all callers install can hold the part.
  - The author wants the repetition.

**Done when:** every cluster has a decision and a reason.

## 3. Extract the parts

1. Put each new part where every caller can reach it after installation.
   Use an installed shared directory when the repository has one. Otherwise put
   it in `parts/` inside the skill directory that owns its subject.
   A top-level `_shared/` folder omitted from installation resolves only in the source tree (W004).
2. Give the part a naming field. If callers use the part in different modes, list the modes in `inputs`.
   Register its path with a glossary rule in a namespace from `edges.include.ns` (default: `part`).
   Follow the [schema change workflow](../references/schema-workflow.md) if registration needs a schema change.
3. Replace each copy with an include link. Write the mode after the link:
   ``Follow the [tracker setup](../setup/parts/tracker-setup.md) in `labels` mode.``
4. Keep text that only one caller needs in that caller.
5. For a cluster you decided to extract as a script, write one script that runs the procedure.
   Put it where every caller can reach it after installation, by the rule in step 1.
   Make it stop with a message that names the failed step.
   Replace each copy with a relative Markdown link to the script and the command that runs it:
   ``Run [check-hooks.sh](../setup/scripts/check-hooks.sh) from the repository root.``
   Keep in each caller the text that says when to run it and what to do when it fails.

**Done when:** each extracted cluster is one registered part or one script, and every caller links to it.

## 4. Check against the baseline

1. Run `ubiq check`. Compare the result with the baseline.
   The only differences must be the new part records, their include edges, and the links to new scripts.
   Fix E002, E012, W004, and W007. W007 reports a link to a script that does not exist.
   W004 reports a link to a script that installers do not copy.
2. Run `ubiq overlap` again. Check that each extracted cluster is gone.
   Run `ubiq graph <part> --callers` to see the new edges.
3. For each W005, declare the reference in one edge field.
   Use the invoke field (`uses`) for a dependency. Use the route field (`routes`) for `not for X; use Y` text.
   If the reference is wrong, fix the text. Do not add an edge only to remove a warning.
4. Follow the [validation procedure](../references/validate-changes.md); it uses /validate-change when installed.

A smaller overlap count alone does not show success. Removing shared rules also makes the count smaller.

**Done when:** `ubiq check` matches the baseline except for the new parts and edges.
The report lists each cluster with its decision, and each kept cluster with its reason.
