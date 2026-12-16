---
name: vale-vocabulary
question: 68
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-16
by: proposed in a Claude Code session on 2026-12-16, for step vale-vocabulary-decision of plan no-code-dogfood
built: false
options: [add a ubiq vale command, add vale formats to ubiq terms, generate the Vale files with ubiq maps, keep the export in a script of this repository]
outcome:
  - "`ubiq terms --format vale-vocab` prints a Vale vocabulary `accept.txt`: one escaped line for each spelling of each glossary term and alias, as written, in sorted order. `ubiq terms --format vale-swap` prints a Vale `substitution` style: one `swap` entry for each `use_instead` word, mapped to the spelling of the term that replaces it. Each prints to standard output, so a caller redirects it to `.vale/styles/config/vocabularies/NAME/accept.txt` or `.vale/styles/NAME/Swap.yml`, and `--ns` narrows both. `ubiq` keeps 17 top-level commands."
  - "A glossary record takes an optional `use_instead`, a unique list of nonblank words or phrases that prose replaces with the term. It sits beside `aliases` in `.ubiq/schemas/glossary-record.yaml`. An alias is an accepted spelling that resolves to the record, and a `use_instead` word is a spelling that Vale rejects, so the two lists never share a word. An overlay on the record may add words, and the union is the record's list, as for `aliases`. A word that is also a term or alias of any record, or that two records list, reports one new diagnostic, which the build step names."
  - "Vale 3.9.1 stays pinned where it is, in `scripts/check_no_code_recipe.sh` with its SHA-256, and the pin moves to a file that the recipe and the new check read. A `vale` job in `ci.yml` runs the export and Vale on this repository's prose after `ubiq check`, on the top of a stack only, like the other jobs that need the stack check. It does not touch the `scenarios` job of the sync."
  - "Two styles run on this repository's own prose. The generated vocabulary style runs on the live docs: `README.md`, `AGENTS.md`, `docs/*.md`, `docs/agents`, `docs/policies`, `docs/goals`, and `skills`. `Spec/Hedging` runs on `docs/spec.md` and `src/ubiq/features/*.md`. Records of past decisions, plans, and research are not linted, because they keep retired names on purpose. No spelling style runs."
  - "A part-of-speech field waits until a check reads it, as AC11 of the no-code specs goal requires. This decision adds no field but `use_instead`."
---

# Export the glossary to Vale from `ubiq terms`

Criterion AC5 of the [no-code specs goal](../goals/no-code-spec-goal.md#acceptance-evidence)
wants controlled vocabulary in checkable records that export Vale rules, so prose uses the
checked terms. Issue #68 tracks it. Glossary records already hold the terms and aliases, and
`ubiq check` resolves every reference to them. Nothing yet tells Vale which words to accept
or which words to refuse, and the rationale check of AC1 runs only on the sample repository
in `examples/no-code-checks`, not on this repository's prose. Step `vale-vocabulary-export`
of plan [no-code-dogfood](../plans/no-code-dogfood.md) builds the export, and step
`vale-vocabulary-decision` tracks this decision.

`question` is #68. `closes` is false, because that issue tracks the whole criterion and
this decision settles only its export.

## Options

The command shape comes first, because [decision 0024](0024-command-surface.md) fixed the
top-level commands at 17, and a test states the maximum. A new command changes that number
in the same pull request, and the decision gives the reason it was fixed: each name is
something a user reads in `--help` and something the guide, skills and tests keep current.

- **Add a `ubiq vale` command.** It reads as the obvious home, and it makes the count 18.
  The export is a view of the glossary that `ubiq terms` already lists, so a second command
  would be the same listing under another name, which decision 0024 declined for `discover`
  and `explain`.
- **Add Vale formats to `ubiq terms`.** This is the recommendation. `terms` has a
  `--format` option with `list` and `context` today, and `context` is already a rendering
  of the glossary for another tool: it prints the `## Language` section that an agent
  reads. `vale-vocab` and `vale-swap` are two more renderings. Each prints one file, so the
  output needs no `--out` and no directory layout, and Vale's two file types, the vocabulary
  `accept.txt` and a style YAML, map to two formats. The cost is that `--format` grows from
  two values to four, and `TERMS_OPTIONS` already limits it to the list mode.
- **Generate the files with `ubiq maps`.** `maps` writes a block between markers inside a
  Markdown record, and a Vale style is a standalone YAML file with no place for a marker.
  Its stale check would have to learn a second kind of target.
- **Keep the export in a script of this repository.** It would not break the cap, and an
  adopting repository could not use it. AC5 asks for an export that a repository of any
  kind gets.

## The `use_instead` field

A glossary record takes an optional `use_instead`, a list in the same form as `aliases`
(`primitives.yaml#/$defs/uniqueTextList` with `minItems: 1`):

```yaml
---
term: line item
aliases: [order line]
use_instead: [row, order row]
---
```

`aliases` and `use_instead` are opposites. An alias is a spelling that resolves to the
record, so `ubiq check` accepts it as a reference, and the accept list carries it. A
`use_instead` word is a spelling that prose must not use, and the swap style carries it. A
word in both is a contradiction, as is a word that two records claim, so the build step
reports each with one diagnostic of its own and does not guess.

Other shapes were considered and set aside:

- **A `reject` list with no replacement.** Vale's `existence` style would take it, but the
  message could not name the term, and the point of the field is the term that prose uses
  in its place.
- **A map from the rejected word to the term in one file.** It takes the vocabulary out of
  the record that defines the term, which is the fact home that
  [fact homes](../policies/fact-homes.md) wants for a term.
- **A `deprecated` status on a second record.** It adds a record for each rejected word.

The field needs a reader, because AC11 of the same goal fails a field with none. The
reader is the swap export. A part-of-speech field, which the plan mentions, has no reader
yet, so it stays out.

## What Vale gets

The accept list is a Vale vocabulary file, which Vale reads as one regular expression per
line. Each term and alias is written as `spellings` holds it, `line-item` where the record
says so, escaped for a regular expression and sorted so the output is stable. The
swap style is a `substitution`:

```yaml
extends: substitution
message: Use '%s' instead of '%s'.
level: error
ignorecase: true
swap:
  row: line item
```

Each key is a `use_instead` word and each value is the term as the record writes it. The
diagnostic above keeps a key from appearing twice.

## Pinning Vale in CI

Vale is pinned today, and only in one place. `scripts/check_no_code_recipe.sh` downloads
Vale 3.9.1 and checks its SHA-256, and a test runs that script
when `UBIQ_RUN_RECIPE=1`, which only the sync jobs (`sync-check` in `ci.yml` and the jobs of
`github-sync.yml`, through `scripts/sync_check.sh`) set, with Node set up for Cucumber. It runs the sample repository in
`examples/no-code-checks`, never this one.

- **Add a job that runs Vale on this repository.** This is the recommendation. A `vale`
  job in `ci.yml` has `needs: stack` and runs on the top of a stack, as `repo-tests` and
  `sync-check` do, so a stack of five layers runs it once. The version and checksum move to
  one file, which both the recipe script and the new script read, and a test pins that
  neither script names a version of its own. That is the same shape as the `pre-commit`
  pin, which `tests/test_local_checks_match_ci.py` ties to `pyproject.toml`.
- **Extend the recipe script.** It would run Vale twice, on the sample and on this
  repository, in `sync-check`, whose run takes 385 to 486 s against a 20-minute limit.
  A failure of the sample and one of this repository would look the same in the log.
- **Use a Vale action.** The workflows pin each action to a commit, and a third-party
  action would be one more pin that can drift from the release the recipe documents.

Merged pull requests 772 and 773 moved the sync scenarios into a `scenarios` job of
`github-sync.yml` with a cache by commit. The new job shares nothing with them: it reads
no GitHub issue and spends none of the quota that the workflows share, so it does not
join `apply`'s queue.

## Which styles run on this repository's prose

Vale reads prose, and most of this repository's files are records whose frontmatter and
code fences Vale skips by default.

- **The generated substitution style on the live docs.** It is the point of AC5, and it
  has no false positives by construction, because it fires only for a word that a record
  rejects. It starts empty: no record has a `use_instead` yet, so the first run changes
  nothing, and each word a later change adds is a rule that CI enforces.
- **`Spec/Hedging` on `docs/spec.md` and the feature records.** The style is the one the
  sample repository uses. It matches `should`, `might` and `probably`, and the spec has two
  such words today, so it can run at `error` once those are fixed. `docs/` as a whole has
  41 uses of `should`, most in guides where the word is ordinary, so the style does not
  run there.
- **A spelling style.** It would flag every identifier and path in the docs, and the
  accept list would carry the glossary but not the code. It stays off.
- **Records of past decisions, plans, and research.** `ubiq terms --candidates` already
  leaves historical docs out because they keep retired names on purpose, and Vale follows
  it.

Which style runs on which file stays in `.vale.ini`, as the plan says. The generated
files are not committed: CI and a developer run the same two `ubiq terms` commands to
write them into those two paths. Vale 3.9.1 accepts a style whose `swap` is empty, so the
style can exist before any record has a `use_instead`.

## Open points

- The name of the new diagnostic code, and whether it is a warning or an error. The build
  step chooses with `docs/spec.md`, which owns the codes.
- Whether the spelling in a `use_instead` word is matched with `ignorecase`. The
  recommendation is yes, because prose capitalizes the first word of a sentence, and a term
  that is a proper name can opt out later with a field this decision does not add.
