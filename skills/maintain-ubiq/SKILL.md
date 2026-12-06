---
name: maintain-ubiq
description: Keep a ubiq-wired repo healthy by upgrading pins and installed skills when versions change, fixing failing references, linking unlinked mentions, reviewing orphans, proposing new glossary terms, reporting repeated skill text for compose-ubiq, and recommending next features.
disable-model-invocation: true
---

# Maintain ubiq

The recurring pass after `apply-ubiq`. ubiq reports; this skill decides. Never weaken a check to reach green.

**Editing docs is opt-in.** Link mentions inside docs only when the repo owner wants ubiq links in their prose. Otherwise, fix through `ubiq.yaml`, `.ubiq/glossary/`, and `.ubiq/overlays/` alone, and list doc changes for a human. If you can't tell which applies, ask once.

Run `python3 -m ubiq.cli` if `ubiq` is not on `PATH`.

## 0. Upgrade pins and skills

Run this section when revisions disagree, a pin changed, or the owner requested an upgrade. A consistent installation skips it and continues at section 1.
A CLI version pin does not update installed agent skills. Check both.

### 0.1 Establish the baseline

1. Inspect the repository's ubiq configuration and installation instructions.
2. Locate package requirements, lockfiles, pre-commit revisions, CI Action pins, and local executable sources.
3. Run `ubiq --version`, or `python3 -m ubiq.cli --version` when the command is unavailable.
4. Inspect installed ubiq skills separately. Resolve symlink targets and identify their source revisions or local modifications.
5. Record each surface's configured revision, observed revision, and evidence. Use commit identities to resolve SHA pins.
6. Use history to identify the previous version when a pin already changed. Mark an unavailable baseline as unknown.
7. Use the requested target. Otherwise resolve the stable release from the configured upstream's release metadata. Check repository identity before selecting releases or installing packages with similar names.
8. Distinguish routine maintenance from authorization to upgrade. Ask for upgrade scope only when it is missing.
9. Run the existing checker before changes when available. Preserve its diagnostics as the baseline.

A newer release alone does not authorize changing pins. Read-only assessment can continue while authorization is missing.
Keep existing package sources and pin styles.

**Done:** the baseline, target, revision mismatches, and edit scope have evidence or explicit gaps.

### 0.2 Review compatibility and new capabilities

1. Read upstream release notes and migration instructions across the version interval.
2. Inspect target-version documentation or source when release notes omit a relevant behavior.
3. When the old revision is unknown, assess the current configuration against target documentation. Report the comparison limit.
4. Map required compatibility changes to the repository's actual files and configured guarantees.
5. Identify new capabilities relevant to those files, including features that need configuration before diagnostics appear.
6. Run relevant read-only analysis supported by the target version in an isolated environment when necessary.
7. Give each relevant capability a decision: adopt, defer, or not applicable. Record repository evidence and a reason.

For example, assess composition checks in a skill repository even when `edges` is absent.
Consider bold vocabulary discovery only when bold text names concepts. Check schema needs against actual record constraints.
New release features do not automatically become project requirements. Apply optional features only within the authorized scope.

**Done:** the migration list is complete, and each relevant new capability has an evidence-backed decision.

### 0.3 Apply the authorized upgrade

1. Preserve the original pins and affected configuration for recovery. Keep unrelated work intact.
2. Update each in-scope execution surface to the selected release or its equivalent commit.
3. Use the repository's package manager to update affected lockfiles and the intended local environment.
4. Refresh installed ubiq skills through their existing installer or links. Preserve local customizations and unrelated skills.
5. Check skill sources against the target release. Record any deliberate compatible revision difference with supporting evidence.
6. Check refreshed skill files and links directly. Report when skill discovery needs a new agent session.
7. Apply required compatibility fixes. Preserve documented guarantees instead of weakening checks to obtain a pass.
8. Enable approved optional capabilities and check their configuration against the target version.
9. For schema or record migrations, follow the [schema change workflow](../references/schema-workflow.md).

If a shared installation affects other repositories, check that the existing authorization covers them before changing it.
When a target release lacks a required skill, report that gap. Keep the existing skill until you identify a compatible source.
If installation or migration fails, stop dependent edits. Restore only this upgrade's changes when recovery is safe.
For partial work, record completed steps, remaining mismatches, and the recovery action. Reinspect that state before resuming.
Commits, pushes, and releases require separate authorization.

**Done:** each authorized surface matches the target, or its blocker has a recovery action.

### 0.4 Check and return the upgrade

1. Check the local runtime version and every configured execution revision against the selected target.
2. Run `ubiq check` with the target validator. Compare diagnostics with the baseline.
3. Use /validate-change when installed. Supply changed paths, acceptance criteria, and existing check evidence.
4. Otherwise run the repository's documented checks directly, including affected schema and migration tests.
5. Exercise the local commands used by hooks and CI where available. Distinguish configuration inspection from remote execution.
6. Check that adopted capabilities are active and detect their intended invalid cases. Report checks that could not run.
7. Report old and new revisions, compatibility fixes, capability decisions, validation evidence, and remaining gaps.

On a repeated failure, stop after three fix attempts and report the failing check with the remaining recovery steps.
Keep the retry count across continuation. Do not restart the upgrade during the same maintenance pass.

If the upgrade is blocked, keep dependent maintenance pending. Continue only with checks the current version supports.
After a successful upgrade, continue at section 1 and reuse this pass's evidence. Do not repeat the upgrade in the same pass.

**Done:** the repository passes on the target version. Each revision matches the target or comes with compatibility evidence. Each relevant capability has an adoption result or an explicit deferral. An incomplete result names the blocked validation, installation, or migration.

## Schema changes

For maintenance tasks that add or revise a type or domain schema, follow the [schema change workflow](../references/schema-workflow.md).

## 1. Discover groups and run the check

Run `ubiq discover --json` before the check.
Compare the current groups and schema proposals with `ubiq.yaml`, overlays, catalogs, and existing context glossaries.
The report is read-only. `.ubiq/discovery.json`, when present, is the initialization snapshot and can be stale.

Inspect new, moved, and renamed files in each group.
Choose naming fields from actual frontmatter. Preserve aliases, IDs, and explicit namespaces.
Keep different formats separate when one naming rule would change their meaning.
Use sidecars for scripts, hooks, or rules without suitable frontmatter.
Maintain separate inventory arrays for each asset family and matching catalog coverage.
Compare discovered paths with registered records because catalog coverage cannot detect files without records.
Exclude generated copies and dependencies after you identify their canonical sources.

Read `GLOSSARY-MAP.md` and context glossaries when they exist.

Follow the [domain review procedure](../references/domain-review.md) for changed concepts, relationships, or context boundaries; it uses /domain-modeling when installed.

Use directory candidates to investigate domain boundaries through vocabulary, ownership, and dependencies.
A technical folder does not establish a business context.
Do not rename a namespace solely because a directory moved.
Preserve qualified references when reorganizing records, and check every affected reference.
Keep one glossary for a single context. Group records by established context when meanings differ across domains.
Ask the owner if the evidence cannot resolve competing meanings.
Apply the new-vocabulary criteria in step 5 before adding records.


```bash
ubiq check --json
```

Group diagnostics by code. Fix errors before warnings.

**Done when:** you have the list of errors and warnings to work through.

## 2. Fix errors

- **E002 unresolved** — a typo: fix the reference (if editing is allowed) or add an overlay alias. A rename: add the old name as an alias, or update the references.
- **E003 ambiguous** — qualify it: `[[ns:term]]`.
- **E001 duplicate** — keep one record; move the other name into its `aliases`.
- **E006 / E007 catalog** — bring the inventory and the records back in sync.
- **E013 field value** — set the link label to the value the message names, or fix the field in frontmatter. When the fragment names no field or heading, fix its spelling.
- **E005 / E008** — fix the file or setting the message names.

Never delete a failing reference, mark a live doc `historical`, widen a delimiter `except`, or lower a kind's severity or `scans` under `references:` just to pass.

**Done when:** `ubiq check` reports no errors.

## 3. Unlinked mentions (W002)

Requires `unlinked_mentions: warn` in `ubiq.yaml`. First count the warnings per term. Then decide each term before its lines:

- **The word is ordinary here** (`PR` for a skill named `pr`, "implement" for a skill named `implement`) — add the term to `unlinked_except` once. Don't link around it file by file.
- **The term is the repo's core noun** (`skill` in a skills repo, `record` in ubiq) and warns in most sections — add it to `unlinked_except`. A link in every section is noise.

For each remaining warning:

- **The mention means the term** — link it at the reported line, in the style the repo already uses: a Markdown link to the record, `[[term]]`, or `/slug`. Link only the first mention in the section and leave the rest plain.
- **The mention is a literal the reader must keep as written** — leave it. Examples: a quoted name in an agent instruction (`call the Skill tool with "tdd"`), a command argument, a label string.
- **Unclear** — leave it and list it in the summary.

Don't add links inside headings, code, or quoted text. A SKILL.md body is an agent prompt: link there only where the link helps the agent find the record.

**Done when:** every W002 is linked, excepted, or listed for a human.

## 4. Orphans (W001)

A new term not yet used is fine; leave it. A term whose concept is gone: propose deleting the record, and delete it only after confirmation.

## 5. New vocabulary

Run `ubiq candidates --json` for names used in two or more docs with no record. It reports backticked identifiers. It also reports bold names when `candidate_shapes` in `ubiq.yaml` includes `bold`. For each one, decide:

- **A retired name of a term** (`to-prd` after a rename to `to-spec`) — add it as an alias.
- **A retired name that appears only as invocation syntax** (`superpowers:old`) — mark it historical. Do not add it as an alias.
- **A real concept** — propose a record.
- **A literal, not vocabulary** (a label string, a package or config name, bold emphasis, a bold list label) — reject it: add it to `candidate_except` in `ubiq.yaml` so later runs do not propose it again.

If most bold candidates are emphasis, propose to remove `bold` from `candidate_shapes`.

Then scan the files changed since the last pass (`git diff --name-only <base>`) for what `candidates` can't see:

- New asset groups, including skills, rules, scripts, hooks, and domain records
- New naming fields or metadata formats reported by `ubiq discover --json`
- Bold definitions (`**Term**:`) when `candidate_shapes` does not include `bold`
- `CONTEXT.md` / `GLOSSARY.md` entries with no record

Propose each candidate with where it appears. Create a record only for a name used in two or more files or defined in a human glossary. Confirm the rest first.

**Done when:** each candidate is created, rejected, or listed for a human.

## 6. Composition

Use this step in a skill repository that sets `edges` in `ubiq.yaml`. Skip it in other repositories.
Report overlap and drift in each pass. Do not change skill text in this pass.

1. Run `ubiq overlap --json`. Add `--unit line` for prose with one sentence on each line.
2. List each cluster with its files, and each W005 from the check in section 1.
3. When the owner asks for a refactor, hand off to [compose-ubiq](../compose-ubiq/SKILL.md)
   with the clusters and the check result. Continue at section 7 after it returns.

**Done when:** the report lists the overlap clusters and W005 drift, or compose-ubiq has returned.

## 7. Re-check and report

Follow the [validation procedure](../references/validate-changes.md); it uses /validate-change when installed.

Run `ubiq check` again. When a previous pass revision is available, run `ubiq adoption --since <revision>` and include its change report. Report what you fixed, linked, excepted, created, and left for a human. Include schema changes, group coverage, overlap clusters or composition decisions, and unresolved context candidates.

**Done when:** `ubiq check` exits 0 and the summary lists everything not resolved.

## 8. Recommend next features

Run `ubiq plan --next` and `ubiq adoption` and list the features they name as next, in their order.
List each path that `ubiq discover --json` found and no record covers, with the group it belongs to. Route each one through section 5 before proposing a record.
The recommendation is advice. Do not start a feature without the owner's request.

**Done when:** the summary names the next features from both commands and every uncovered path, or states why a command could not run.
