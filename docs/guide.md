# Ubiq guide

[Back to the quick start](../README.md)

Setup details, configuration, and the full command reference.

## Navigate record maps

Choose a map by the question it answers and the relationships the reader needs.
The [no-code dogfood plan](plans/no-code-dogfood.md#how-to-read-the-steps)
shows which prerequisites unlock work. The
[no-code goal's evidence view](goals/no-code-spec-goal.md#acceptance-evidence)
shows where a reader can check a claim. The links below each diagram work in
ordinary Markdown. The diagram and links are regenerated from the same records.

The [map coverage decision](decisions/0020-record-map-coverage.md) records
which views have a map, which stay a link or table, and where each map lives.
The [fact homes policy](policies/fact-homes.md#diagrams) says when a table or
list serves the reader better than a map.

## Apply ubiq to your project

Start with the language your team already uses. You can keep existing glossary
files and naming fields; ubiq can register them without changing their format.
Use `apply-ubiq` for adoption and `maintain-ubiq` for ongoing work. Both workflows
include the domain review and validation relevant to the change.

```mermaid
flowchart TD
    accTitle: What steps does adopting or maintaining Ubiq follow?
    accDescr: First-time setup and ongoing changes both start by discovering files and running a first check, then resolve terms and boundaries, update records, stage and promote any schema change, validate with ubiq check, and report open questions before the next project change.
    A["First-time setup: apply-ubiq"] --> D["Discover files and review the existing model"]
    M["Ongoing changes: maintain-ubiq"] --> D
    D --> K["First check: ubiq check and the scanned count"]
    K --> Q{"Terms or boundaries need work?"}
    Q -->|Yes| B["Domain modeling: resolve meanings and relationships"]
    Q -->|No| C["Update configuration and records"]
    B --> C
    C --> S{"Schema changes?"}
    S -->|Yes| T["Stage and test schema plus record migration"]
    T --> P["Promote a passing candidate within authorized scope"]
    S -->|No| V["Validate active state: ubiq check"]
    P --> V
    V --> R["Review results and report open questions"]
    R -.->|Next project change| M
```

Start with [apply-ubiq](../skills/apply-ubiq/SKILL.md), then return to
[maintain-ubiq](../skills/maintain-ubiq/SKILL.md) as your project changes. Domain
modeling and validation are work inside these flows. The companion skills
described below can help with that work when installed.

### 1. Understand the domain

Read the existing `GLOSSARY.md`, or `GLOSSARY-MAP.md` when the project has
multiple contexts. Check important terms against real examples and the code.
If a word means different things in different parts of the project, resolve
that distinction before assigning namespaces. A folder named `billing` is a
clue to investigate, not proof of a separate domain.

The `domain-modeling` companion skill helps challenge fuzzy terms, test
relationships with concrete scenarios, and capture agreed definitions. It is
not bundled with ubiq. If it isn't installed, do that analysis directly with
your agent or team as part of setup or maintenance. An established glossary may
already give you what you need; a routine reference repair doesn't require
redesigning the model.

### 2. Set up the checks

Ubiq ships four agent skills: `apply-ubiq`, [maintain-ubiq](../skills/maintain-ubiq/SKILL.md), [compose-ubiq](../skills/compose-ubiq/SKILL.md), and [track-work](../skills/track-work/SKILL.md).
Follow the [skill installation instructions](../README.md#install-the-skills),
or give your agent this checkout and ask it to follow the linked `SKILL.md`.

Start with `apply-ubiq`. It discovers existing files, reviews their vocabulary
and domain boundaries, and creates the configuration and supporting metadata.
Existing source files stay intact; overlays attach aliases and relationships
where needed. Setup finishes with a passing check and CI integration.

For a manual setup, follow the [README quick start](../README.md#quick-start-with-the-cli).
`ubiq init` creates a starting configuration. Review its discoveries before
treating them as your domain model.

For a repository created with [GitHub Spec Kit](https://github.com/github/spec-kit),
use `ubiq init --preset spec-kit`. The preset scans `specs/**/*.md` (including
each feature's `spec.md`, `plan.md`, and `tasks.md`) and enables the Spec Kit
freshness check. Declare a requirement in its spec as a list item such as
`- **FR-001**: Export a report.` A plan or task that references an `FR-###` or `NFR-###` absent
from that feature's spec fails `ubiq check`; explicit `[[term]]` links use the
same glossary resolution as the rest of the repository.

### 3. Validate as you work

Run `ubiq check` locally and in CI. A passing check means the configured
references and constraints pass. Domain modeling still requires reviewing
meaning, responsibilities, and relationships. Running `discover`, `check`, and
`terms --candidates` alone does not complete that review.

If you need typed records or domain constraints, use the
[schema change workflow](schema-workflow.md): stage the schema and record
changes together, test affected records and invalid cases, then promote the
candidate by registering it in `ubiq.yaml`. The normal `ubiq check` must enforce
the promoted schema. Simple vocabulary linking needs no custom schema.
The optional `validate-change` companion skill can coordinate repository checks
for schema and migration changes. Without it, run those checks directly. The
required validation is the same either way.

For version changes, use [maintain-ubiq](../skills/maintain-ubiq/SKILL.md) section 0 to reconcile CLI, CI, and skill revisions.
It reviews compatibility and relevant new capabilities before maintenance continues.

When ubiq mirrors your issues from records, use [track-work](../skills/track-work/SKILL.md)
to add work: each criterion cites the tests that prove it before the work starts, and the
sync closes the issue when they pass on the default branch.

### 4. Maintain the vocabulary

Use `maintain-ubiq` after adding concepts, renaming files, or changing how parts
of the project interact. It compares fresh discovery with registered records,
fixes errors, and reviews orphan terms and possible new vocabulary. Return to
domain modeling when a change exposes conflicting meanings or boundaries.
In a skill repository it reports repeated text; [compose-ubiq](../skills/compose-ubiq/SKILL.md)
extracts shared parts when you ask for that refactor.

The maintenance report should say what changed, what was checked, and what
still needs a decision. Linking mentions inside existing prose is opt-in.
Commits and pushes are separate actions.

#### Review a candidate's scope

`ubiq terms --candidates --scope` joins each candidate name with the evidence for
deciding what it should become: every use with the record that owns that file, the
defined terms it resembles (local or imported), and the near-duplicate paragraphs around
it from `ubiq overlap`. Evidence the repository cannot give reads `unavailable` and says
why. The report is deterministic, needs no agent, and runs in CI as advice. `ubiq check`
fails only on the references and views the repository declares. Candidate volume never
promotes a record.

Read each candidate against this checklist before you promote it:

| Finding | Becomes |
| --- | --- |
| A resembling term has the same meaning | An alias of the existing definition |
| The name has one meaning that no record states | A new term |
| The repeated paragraph is a rule or a procedure | A shared part that the owners link to |
| The name is something an agent or a person calls | A callable artifact, such as a skill |
| The overlap runs through ordered steps that several records follow | A workflow record |
| The uses share only the word | Incidental wording: add it to `candidate_except` |

The right unit is often larger than the repeated token. In a repository where two
skills both say "label the issue `ready-for-agent`, assign it to the next free agent,
and post the summary comment", the report shows the same paragraph under both owners.
The repeated unit is that procedure, and one shared part replaces both copies. A term
for `ready-for-agent` alone would leave the two copies in place.

Record what you adopted, staged, and deferred in the plan step that ran the review,
so the next review starts from it.

## Start from the goal and feature starter

[examples/starter](../examples/starter) is a small repository that `ubiq check` passes: one
[goal](../examples/starter/docs/goals/greeting-goal.md) whose criterion a
[feature](../examples/starter/docs/features/greeting.md) supports with a cited test, the
schemas that validate both, and the generated evidence map that
[decision 0020](decisions/0020-record-map-coverage.md) asks for. Take it at a release tag, so
the schemas match that release. To adopt it, copy the starter's files into your repository, then
rename the goal and feature, replace the sample code and test with your own, and run:

```sh
ubiq maps --write   # refresh the evidence map after you edit a record
ubiq check          # schemas, references, the cited test, and the map
```

The starter's schemas are copies of this repository's goal, feature, tracking, and primitives
schemas without the reader annotations that name this repository's code.
`scripts/sync_starter_schemas.py` rewrites them, and a test fails when they drift. The
[starter tests](../tests/test_starter.py) copy the starter to a new directory and check it.
Whether a second repository keeps the checks enabled is not yet measured.

## Link records and prose

Install and initialize with the [README quick start](../README.md#quick-start-with-the-cli).
Then add a record at `.ubiq/glossary/session.md`:

```markdown
---
term: session
---

A period of play.
```

Reference it from your README with an ordinary Markdown link:

```markdown
Start a [session](.ubiq/glossary/session.md).
```

That link is a checked vocabulary reference. If the file disappears or no longer
defines a record, `ubiq check` fails with `E002` and the source location.
Link the first useful mention in a section and leave repeated mentions plain.
Those plain mentions still appear in `ubiq terms --refs session`.

To find sections that skip the link, turn on the unlinked-mention warning:

```yaml
unlinked_mentions: warn       # W002, once per term per section; never fails the check
unlinked_except: [pr]         # terms that are ordinary words here ("PR")
```

Headings, historical docs, a term's own record, and overlay sidecars are not
reported. The [maintain skill](../skills/maintain-ubiq/SKILL.md) works through
these warnings.

A value that lives in a record's frontmatter should not be copied into its prose,
where it goes stale when the field changes. List the fields to guard:

```yaml
restated_values: [pct, max_retries]   # W008 when a record's body repeats one of its own values
```

With `pct: 10` in the frontmatter, a body line such as "It takes 10% off" reports
`W008`. Code, links, booleans, one-character values, and the term itself are skipped.
`ubiq sync` rewrites each such value into a field link, `[10](#pct)%`.

Wiki-links remain available. A typo such as `[[sesion]]` reports:

```text
E002 unresolved reference [[sesion]] — no defining record. Did you mean [[session]]?
```

## Repository groups and schemas

`ubiq init` inspects the repository before it writes configuration. Skills and
rules with a naming field become records, and the naming fields stay in their source
files. `init` writes no asset catalog and no sidecars: scripts, hooks, and rules
without a naming field stay as proposals in `.ubiq/discovery.json`.
Initialization preserves source files and refuses to overwrite existing configuration or metadata paths.
Skills get one glossary rule per skill root, with a glob such as `skills/*/SKILL.md`
(`skills/**/SKILL.md` when depths vary), and a `/` delimiter. `docs:` lists only the
guide files and folders that exist. `init` and `check` print `scanned N of M Markdown files`,
where M counts the Markdown files that the configured `ignore` patterns do not exclude;
a large gap means some Markdown is outside `docs:`.

The current schema proposals describe naming-field mappings and available metadata.
Opt-in [native schema validation](schema-validation.md) checks typed frontmatter,
structured inventories, record relationships, coverage, and evidence through `ubiq check`.
The broader goal is [explicit domain models](goals/domain-schema-goal.md).
A schema property whose name is another with `s` or `es` added must be a list of what the other
holds, must not allow a value and also a list of it, and has one shape wherever it appears, or
carries `x-ubiq-name` with the reason; see [field names](spec.md#field-names).

For setup or maintenance, inspect the current structure without writing files:

```bash
ubiq discover --json
```

The report groups assets by directory and proposes schemas from frontmatter.
Each schema identifies its files, naming field, available metadata fields,
namespace evidence, and whether it needs review. Mixed formats remain separate.
For example, a folder containing `term:` records and `title:` records gets two
schema proposals. Unknown naming fields remain unresolved for review.

Existing glossaries and directories under `src`, `packages`, `services`, `apps`,
`domains`, `contexts`, or grouped `glossary` folders supply context candidates. A directory name alone cannot
establish a domain boundary. The setup and maintenance skills check vocabulary,
ownership, and code dependencies before assigning domain namespaces. A single
context can keep one glossary. Established contexts can have separate glossary
folders and namespaces, with a map that preserves their relationships.

Discovery skips symlinks, common dependency/build directories, and configured
ignore patterns. It reports current files; `.ubiq/discovery.json` is only the
initialization snapshot. Generated catalog coverage checks registered records.
Use discovery during maintenance to find new files that have no record yet.

## References

- Inline Markdown links to registered records or paths matching configured
  glossary globs must resolve. The destination selects the record, so the label
  can be natural prose. Link titles are allowed, and so are fragments; in a file with frontmatter a fragment must name a heading, an HTML anchor, or a field (`E013`). Other relative
  links must land on an existing file or directory; a missing one is `W007`, a
  warning that `references.link.severity` can raise or silence. URLs,
  anchor-only links (`#x`) in files without frontmatter, root-relative paths (`/x`), and code are not
  checked. `W004` handles Markdown links that leave an `edges.install`
  directory and resolve only after installation, or target an external installed
  directory. Other missing destinations still report `W007`. Path-shaped wiki-links (`[[MISSION.md]]`) are not checked. Full `[label][id]`, collapsed `[id][]`,
  and shortcut `[id]` links work with a single-line `[id]: path/to/record.md`
  definition. Labels ignore case and repeated whitespace; the first definition wins.
- Wiki-links such as `[[session]]` and `[[game:session]]` resolve by name, alias,
  or record ID. Qualify a name when multiple namespaces define it.
- Configured delimiters support slash-commands such as `/tdd`. Qualify a name
  with a known namespace as `/skill:tdd`; it resolves only within that namespace.
  A colon after a word that is not a namespace is not part of the reference. With
  `only_known: true`, unknown names, including typos, are ignored. With
  `ns: skill`, an unqualified `/tdd` resolves only within `skill`, so a skill and
  a command that share a name do not report E003. With `ns: [skill, command]`, it
  resolves in the first namespace that defines it: the skill, as in Claude Code.
- Configured ID patterns and frontmatter reference fields must resolve too.
  Plain mentions are indexed for search and never fail the check.
- A link whose fragment names a frontmatter field of its target is a field
  value reference: the label must equal that field's value, or the check reports
  `E013`. Write the value once in frontmatter and link it from prose as
  `[10](#pct)` (this file) or `[10](glossary/discount.md#pct)` (another record).
  A heading with the same slug wins, so rename the heading to value-link that field.
  A fragment may also be a dotted path into nested maps, such as
  `[3](sync.md#symbols.MAX_READ_WORKERS.value)`; `ubiq sync` rewrites such a label when
  the field changes, and reports an edited label instead of writing it back.
  When the field does not exist yet and a schema bound to the record defines it, `ubiq sync`
  writes it from the label, typed through the schema (`[10](#pct)` gives `pct: 10`).

**Upgrade note:** links into any file with frontmatter now check their
fragment. An anchor link such as `[x](skills/a/SKILL.md#setup)` should name a
heading or an HTML `id`/`name` anchor of that file, or a frontmatter field.
A mistyped fragment and a stale label on a field link both fail (`E013`), and so
do line anchors such as `#L10`. Fix the fragment or label. If ubiq cannot slug a
repository's anchors, set `references.value.severity: warn` (or `off`).

Each kind has a policy you can tune per repository: how severe its failures are
and which regions it scans besides plain prose (`inline_code`, `address`,
`comment`):

```yaml
references:
  id: {severity: warn}       # report unknown ids without failing the check
  delimiter: {severity: off} # keep /commands searchable, report nothing
  wiki: {scans: []}          # ignore [[links]] in URLs and HTML comments
```

Settings that would break a spec guarantee, such as scanning fenced code or
letting a plain mention fail the build, are rejected with `E008`. The
[spec](spec.md#reference-kinds) lists every kind's defaults.

Records use YAML frontmatter with `term`, optional `ns`, `aliases`, `use_instead`, and `id`.
A `use_instead` word is one that prose replaces with the term; `ubiq terms --format vale-swap` exports it.
The body contains the definition. Existing schemas can use another term field,
including skill `name:` fields. Sidecar overlays attach metadata and dependencies
without editing the source files. Equivalent glossary globs register each file
once. Conflicting namespace or term-field rules report `E008`; two overlays
for one source report `E005` and must be consolidated.

An overlay can declare dependencies for an ordinary document such as `README.md`.
Include a field listed in `ref_fields`, such as `uses`, and omit term metadata
(`term`, `ns`, `aliases`, `use_instead`, and `id`). An empty dependency list is valid.
The document stays outside the glossary, and each dependency must resolve.

An overlay can also make one section of a document a record. Set `source:` to the
file and a heading slug, such as `CONCEPTS.md#discovery`. The record takes the
heading text as its name unless the overlay sets `term`, and a link to
`CONCEPTS.md#discovery` resolves to it.

## Commands and CI

```bash
ubiq check                             # exit 1 on errors, 0 otherwise
ubiq check --json                      # diagnostics for CI and agents
ubiq terms                             # list the glossary
ubiq terms --format context --ns repo   # emit a CONTEXT.md Language section
ubiq terms --format vale-vocab > .vale/styles/config/vocabularies/Ubiq/accept.txt   # a Vale accept list
ubiq terms --format vale-swap > .vale/styles/Ubiq/Swap.yml   # a Vale substitution style
ubiq terms --refs session              # find links and ordinary mentions
ubiq terms --refs game:session         # restrict the query to a namespace
ubiq terms --refs session --json       # structured definitions and references
ubiq terms --refs session --kind explicit --kind markdown
ubiq discover --json                   # propose groups and schemas from source files
ubiq explain                          # show why files were discovered
ubiq explain --json                    # the same discovery evidence as JSON
ubiq terms --candidates                # marked names in 2+ docs with no record
ubiq terms --candidates --json --min-files 3
ubiq graph skill:ship                  # invoke, include, and route edges from a record
ubiq graph part:checkout --callers     # who reuses a shared part
ubiq overlap --unit line               # prose that several records repeat
ubiq adoption --plan --next           # ubiq features to adopt next (docs/features.md)
ubiq next                              # plan steps that can start (docs/github-sync.md)
ubiq impact --since main              # changed records and the callers they affect
ubiq compare --since main --markdown  # new and resolved findings for a PR comment
ubiq coverage                          # how many selected files have typed metadata
ubiq coverage --since main --markdown  # coverage change and policies for a PR comment
ubiq init --preset spec-kit            # scaffold configuration (--preset agent-config for agent files)
ubiq new .ubiq/glossary/term.md        # write a stub record from the schema bound to the path
ubiq graph skill:ship --edge uses      # records whose uses field names it
ubiq query --kind plan --json          # select complete records from declared collections
ubiq diagram state plan:my-plan        # Mermaid state diagram of a record's states
ubiq diagram schema --format table     # the bound schemas as Mermaid or field tables
ubiq sync                              # carry edited views back to frontmatter
ubiq sync github                       # mirror records to issues (docs/github-sync.md)
ubiq maps                              # preview every generated block and list (--write rewrites them)
ubiq adoption                          # feature adoption scorecard (--write updates its README)
```

Every subcommand, under its `--help` group and in the order of the
[command catalog](../src/ubiq/commands.json), generated by `ubiq maps --write`:

<!-- ubiq:reference view=commands -->
| Command | Group | What it does |
| --- | --- | --- |
| `ubiq init` | Get started | infer asset schemas and scaffold grouped glossary metadata |
| `ubiq adoption` | Get started | derive a feature adoption scorecard, or with --plan list ubiq's features in adoption order |
| `ubiq coverage` | Get started | how much selected repository content has typed metadata |
| `ubiq discover` | Get started | group assets and propose contexts from repository structure |
| `ubiq explain` | Get started | explain discovered files and their inclusion rules |
| `ubiq check` | Check | lint the vocabulary |
| `ubiq terms` | Check | list the glossary, every use of a term (--refs), or names marked as vocabulary with no record (--candidates) |
| `ubiq compare` | Check | new, resolved, and unchanged findings since a baseline |
| `ubiq overlap` | Check | list near-duplicate prose shared across records |
| `ubiq new` | Write | write a stub record from the schema bound to a path |
| `ubiq sync` | Write | carry edited views back to frontmatter, or mirror records to a tracker |
| `ubiq maps` | Write | preview or write the generated blocks: the record maps that the maps: presets select, the decision, plan and goal lists, the support table, and the reference blocks |
| `ubiq graph` | Explore | show composition edges: invoke, include, route, and reference, derived feature interactions with --kind interacts, or with --edge the records one edge away |
| `ubiq impact` | Explore | records a change touches and the callers it affects |
| `ubiq diagram` | Explore | print a Mermaid diagram: one record's states, the bound schemas, or the workflows |
| `ubiq query` | Explore | select complete records from declared metadata collections |
| `ubiq next` | Explore | report the plan steps that can start, unverified without pull requests; never fails |
<!-- /ubiq:reference -->

`--kind` is repeatable: results include any selected kind (`explicit`, `id`,
`field`, `mention`, `catalog`, `markdown`, `value`, or `link`) or policy (`wiki` or `delimiter`,
the two halves of `explicit`). Without filters, `--refs` includes all kinds. Its JSON output contains `query`, `definitions`, `references`, and
`count`; an unknown query returns an empty result with `error` and exits 1.
Paths inside the repository are relative to its root; external paths are absolute.

`explain` shows matching globs, followed links, overlays, and historical rules.
It reports ignored candidates encountered during discovery and globs with no
matching files. Every path setting shares one pattern language: patterns start at
the repository root, `**` enters dot-directories, and `**/node_modules/**` (a
default) ignores nested copies. An `ignore:` list you set replaces the defaults,
so keep the ones your repository still needs. A repository with `symbols:` that other repositories pin should ignore in-tree build output such as `build/**`, or `pip install <checkout>` leaves dirty pinned inputs. It doesn't search other directories just to explain exclusions.
The JSON output distinguishes files selected for discovery from documents actually
scanned. Use `check` to validate references; `explain` reports discovery and
assembly errors. Invalid configuration reports `E008` instead of a traceback.

`terms --candidates` lists possible missing terms: inline-code spans that are a whole
hyphenated lowercase identifier (`ready-for-agent`), match no term or alias, and
appear in at least `--min-files` live docs (default 2). If your docs bold their
terms (`**tracer bullet**`), set `candidate_shapes: [code, bold]` to report bold
names too. Bold is off by default because most bold text is emphasis. List the
names you reject in `candidate_except` so later runs stop proposing them. It reads
the same docs as `check`, minus historical ones, and never writes. Deciding what
becomes a record or an alias is left to the
[maintenance skill](../skills/maintain-ubiq/SKILL.md).

Use the bundled GitHub Action (`uses: Ltilak13/ubiq@v0.18.1`) or the
[pre-commit](https://pre-commit.com) hook in `.pre-commit-hooks.yaml`; Markdown, YAML, and JSON changes trigger it.
The [integration skill](../skills/apply-ubiq/SKILL.md) covers setup in another repo.
The [no-code checks recipe](no-code-checks.md) combines `ubiq check` with `cue vet`,
`vale`, and `cucumber` in pre-commit and CI.

`coverage` measures typed metadata over the files a `coverage:` section
selects. List the asset families you own, give every exclusion a reason, and
add `min_typed_percent` or `no_regression` to gate CI. A file counts as typed
when a schema binding selects it or a record checked through
[`x-ubiq`](../glossary/x-ubiq.md) names it as source. A vocabulary entry alone
does not provide typed coverage. When the report shows a gap, add a
schema rather than an exclusion. Run it in CI with full history
(`fetch-depth: 0`) and `--since` the pull request base, next to `ubiq check`,
which stays the validation gate. This repository's `ubiq.yaml` and CI workflow
are a working example; the [spec](spec.md#coverage) has the full contract.

The [spec](spec.md) defines the resolution rules and diagnostics, including
catalog checks and historical-document exceptions. Ubiq checks its own docs.

## PR validation

Run the checks in [AGENTS.md](../AGENTS.md#before-you-finish) before publishing,
and set up the checkout with [dev-env.sh](../scripts/dev-env.sh). CI is the source
of truth ([ci.yml](../.github/workflows/ci.yml)).

Pull request titles must follow [Conventional Commits](https://www.conventionalcommits.org/):
`type(optional-scope)!: description`, for example `feat(sync): add retries`. The
allowed types are feat, fix, docs, test, ci, chore, refactor, perf, build, style,
and revert. The required `pr-title` check enforces this; run
`python scripts/check_pr_title.py "<title>"` to check a title locally.

Name the issues a change works on with `Refs #n` in a commit message or `issue-<n>` in
the branch name. Use a closing keyword (`Closes #n`) only for an issue the change
finishes by itself; a goal criterion's issue closes when its scenarios pass on `main`
(see [GitHub sync](github-sync.md#derived-status-in-review)).

The protection for `main` is recorded as a repository ruleset in
[main-required-checks.json](../.github/rulesets/main-required-checks.json): the GitHub
Actions checks that must pass on a commit that is up to date with `main`, and no
deletion or force-push. Nothing bypasses it, administrators and the release included,
so a commit reaches `main` only after it passed every check. In practice that is a
tested pull request. Keep its check names aligned with the workflows.

Besides the test, build and `pr-title` checks, it requires `markdownlint`,
`cited-test-edits` and `cited-checks-fail-on-base`. `sync-check` stays advisory, and
`decision-gate` is not required: a failure shows on the pull request and blocks nothing. Lower layers of a
[stack](agents/stacks.md) skip these jobs, and a skipped check satisfies a required check,
so only the top pull request has to pass them. A required check that never reports would
block the merge, so a required job in `ci.yml` has no path filter.

The Release workflow satisfies the required checks the same way. It pushes its
`chore(release): prepare vX.Y.Z` commit to a temporary `release/vX.Y.Z` branch,
dispatches the workflows behind the required checks on it (pushes made with the
workflow token start no workflows), waits until every check recorded in
`main-required-checks.json` passes on that exact commit, and only then pushes `main`
and the tag together. `pr-title` skips on dispatch, and a skipped job satisfies a
required check.

The `self-adoption-proof` job runs on every pull request and main push. It checks
the self-adoption scenarios and the no-code recipe, so changes to their inputs
cannot bypass the proof through a path filter.

The tracked file does not change live settings. An administrator creates the ruleset
with `POST repos/Ltilak13/ubiq/rulesets` and updates it with
`PUT repos/Ltilak13/ubiq/rulesets/<id>` (`gh api repos/Ltilak13/ubiq/rulesets` lists
the ids), or recreates it under Settings → Rules:

```bash
gh api --method POST repos/Ltilak13/ubiq/rulesets \
  --input .github/rulesets/main-required-checks.json
```

Classic branch protection on `main` must stay off, and neither it nor the ruleset may
require a pull request: the release pushes its checked commit directly.

## Workflows

[workflows.json](../.ubiq/catalogs/workflows.json) lists every GitHub workflow, the composite
action, and the pre-commit hooks of this repository, because GitHub validates the workflow YAML
and the description cannot live inside it. Each entry says what the file is for, which feature
records it implements (`implements`), and which records it reads or enforces (`reads`, one list
per namespace). A file with no entry, or an entry naming a record that does not exist, fails
`ubiq check`, and the diagram below is checked against the catalog (W009). Run
`ubiq diagram workflows` to print it again.

<!-- ubiq:graph view=workflows -->
```mermaid
flowchart LR
  accTitle: Features, the files that implement them, and the records they read
  accDescr: 8 files, 12 features, and 6 records, joined by 21 arrows. 4 more files name neither.
  _github_workflows_ci_yml[".github/workflows/ci.yml"]
  _github_workflows_decision_gate_yml[".github/workflows/decision-gate.yml"]
  _github_workflows_github_sync_yml[".github/workflows/github-sync.yml"]
  _github_workflows_inventory_example_yml[".github/workflows/inventory-example.yml"]
  _github_workflows_no_code_checks_yml[".github/workflows/no-code-checks.yml"]
  _github_workflows_stack_top_yml[".github/workflows/stack-top.yml"]
  _pre_commit_hooks_yaml[".pre-commit-hooks.yaml"]
  action_yml["action.yml"]
  decision_decision_first_stack["decision:decision first stack"]
  feature_adoption_scorecard["feature:adoption-scorecard"]
  feature_change_review["feature:change-review"]
  feature_cited_tests["feature:cited-tests"]
  feature_frontmatter_schemas["feature:frontmatter-schemas"]
  feature_github_sync["feature:github-sync"]
  feature_glossary["feature:glossary"]
  feature_graph_blocks["feature:graph-blocks"]
  feature_no_code_checks["feature:no-code-checks"]
  feature_overlap["feature:overlap"]
  feature_record_graphs["feature:record-graphs"]
  feature_support_matrix["feature:support-matrix"]
  feature_typed_coverage["feature:typed-coverage"]
  goal_self_adoption_goal["goal:self adoption goal"]
  goal_work_tracking_goal["goal:work tracking goal"]
  part_cloud_stacks["part:cloud stacks"]
  plan_frontmatter_tracking["plan:frontmatter tracking"]
  plan_no_code_dogfood["plan:no code dogfood"]
  _github_workflows_decision_gate_yml --> decision_decision_first_stack
  _github_workflows_github_sync_yml --> goal_work_tracking_goal
  _github_workflows_github_sync_yml --> plan_frontmatter_tracking
  _github_workflows_no_code_checks_yml --> goal_self_adoption_goal
  _github_workflows_no_code_checks_yml --> plan_no_code_dogfood
  _github_workflows_stack_top_yml --> part_cloud_stacks
  feature_adoption_scorecard --> _github_workflows_no_code_checks_yml
  feature_change_review --> _github_workflows_ci_yml
  feature_cited_tests --> _github_workflows_ci_yml
  feature_frontmatter_schemas --> _pre_commit_hooks_yaml
  feature_frontmatter_schemas --> action_yml
  feature_github_sync --> _github_workflows_ci_yml
  feature_github_sync --> _github_workflows_github_sync_yml
  feature_glossary --> _pre_commit_hooks_yaml
  feature_glossary --> action_yml
  feature_graph_blocks --> _pre_commit_hooks_yaml
  feature_no_code_checks --> _github_workflows_no_code_checks_yml
  feature_overlap --> _github_workflows_ci_yml
  feature_record_graphs --> _github_workflows_inventory_example_yml
  feature_support_matrix --> _github_workflows_ci_yml
  feature_typed_coverage --> _github_workflows_ci_yml
```
<!-- /ubiq:graph -->

## Supported runtimes

What Ubiq supports is data. One record per runtime version lives in
`.ubiq/support/` (`python-3.10.md` through `python-3.14.md`) with a `status`
(`supported`, `deprecated`, or `unsupported`), an end-of-life date, and the
reason. `ubiq check` treats `requires-python` in `pyproject.toml`, the Python
test matrix in the CI workflow, and the table below as views of those
records and reports drift as `E017`: the lowest supported version must equal
`requires-python`, every supported or deprecated version must be in the matrix,
and no unsupported one may be. `W010` flags a `supported` record whose end of life
has passed. Refresh the table with `ubiq maps --write`.

<!-- ubiq:support-table -->
| Runtime | Version | Status | End of life | Reason |
| --- | --- | --- | --- | --- |
| Python | 3.14 | supported | 2030-10-31 | Upstream security support continues until October 2030. CI also tests it on macOS. |
| Python | 3.13 | supported | 2029-10-31 | Upstream security support continues until October 2029. |
| Python | 3.12 | supported | 2028-10-31 | Upstream security support continues until October 2028. CI runs the quality, coverage, and packaging jobs on this version. |
| Python | 3.11 | supported | 2027-10-31 | Upstream security support continues until October 2027. |
| Python | 3.10 | deprecated | 2026-10-31 | Python 3.10 reached upstream end of life in October 2026. Ubiq keeps it working and will drop it in a later minor release; a feature that needs a newer interpreter declares its own minimum. |
<!-- /ubiq:support-table -->

A feature can need more than the package floor, such as a newer interpreter or a pip extra.
No feature needs that today; when one does, it declares it once, and the
helper in `ubiq.support` turns an unmet declaration into an actionable message
instead of an import failure:

```python
from ubiq.support import require

require(python=">=3.11", extra="jsonpath", module="jsonpath_ng",
        feature="JSONPath selection")
# RuntimeUnmet (an ImportError): JSONPath selection needs Python >=3.11
# (install ubiq[jsonpath]); this is Python 3.10.14. ...
```

Tests of such a feature carry `@pytest.mark.runtime(python=">=3.11", extra="jsonpath",
module="jsonpath_ng")`; `tests/conftest.py` skips them with the same message when the
interpreter or extra is missing. Feature records will declare the same data as
`runtime: {python: ">=3.11"}` and `extra: jsonpath` frontmatter; set
`support.features` to their glob and `ubiq check` verifies each `extra` exists in
`[project.optional-dependencies]` and each specifier parses. The [spec](spec.md#support-matrix)
defines the contract.

## Composable skills

Register shared parts as records so skills include them by link instead of
copying them:

```yaml
glossary:
  - {glob: "skills/*/SKILL.md", term_field: name, ns: skill}
  - {glob: "skills/*/parts/*.md", term_field: name, ns: part}
ref_fields: [uses, routes, references]
edges:
  invoke: {blocked_by: disable-model-invocation}  # W003 for an edge the model can't follow
  route: {fields: [routes]}                       # "not for X; use Y" is not a dependency
  reference: {fields: [references]}               # informational examples and comparisons
  install: ["skills/*/SKILL.md"]                  # W004 for links that break once installed
  external: [../upstream-skills]                  # another repository installed into the same root
  drift: {ns: [skill]}                            # W005 when references and edges disagree
```

A glob with no name field can name its records from the file name instead:
`{glob: "commands/*.md", term_from: stem, ns: command}` makes `commands/web3-audit.md`
the term `web3-audit`. Use `term_from` or `term_field` on a rule, not both.

`uses` declares invoke edges, `routes` declares route edges, and a link to a
`part:` record is an include edge. `references` declares informational relationships
for examples, comparisons, and caller descriptions. These targets must resolve,
but graph walks do not follow them as dependencies. Installers copy or link only skill
directories, so keep a part in `parts/` inside the skill directory that owns its
subject: a `../<skill>/parts/` link then resolves in the source tree and once
installed. A part can list enumerated inputs, such as `inputs: {mode: [new,
existing]}`; each include then names one after the link, as in ``Follow
[checkout](../ship/parts/checkout.md) in `new` mode.`` (E012 otherwise).

`ubiq graph` shows all four kinds, `ubiq overlap` finds text worth extracting,
and `check` reports include cycles (E011). The
[composable knowledge goal](goals/composable-knowledge-goal.md) covers what is still open.

This repository checks its own skills the same way. `apply-ubiq` includes five shared
procedures, invokes two optional skills, and routes to `maintain-ubiq`:

<!-- ubiq:graph target=apply-ubiq -->
```mermaid
flowchart LR
  accTitle: Dependencies of skill:apply ubiq
  accDescr: 9 records joined by 9 include, invoke and route edges.
  diagnostic_fixes["part:diagnostic fixes"]
  domain_review["part:domain review"]
  schema_change_workflow["part:schema change workflow"]
  unlinked_mention_triage["part:unlinked mention triage"]
  validate_repository_changes["part:validate repository changes"]
  apply_ubiq["skill:apply ubiq"]
  domain_modeling["skill:domain modeling"]
  maintain_ubiq["skill:maintain ubiq"]
  validate_change["skill:validate change"]
  validate_repository_changes -->|include| schema_change_workflow
  apply_ubiq -->|include| diagnostic_fixes
  apply_ubiq -->|include| domain_review
  apply_ubiq -->|include| schema_change_workflow
  apply_ubiq -->|include| unlinked_mention_triage
  apply_ubiq -->|include| validate_repository_changes
  apply_ubiq -->|invoke| domain_modeling
  apply_ubiq -->|route| maintain_ubiq
  apply_ubiq -->|invoke| validate_change
```
<!-- /ubiq:graph -->

## Agent configuration repositories

Run `ubiq init --preset agent-config` in an existing repository, then run
`ubiq check`. The preset scans AGENTS.md, CLAUDE.md, Cursor rules, skills and
memory. It follows in-repository Markdown links and relative Markdown imports
such as `@AGENTS.md` or `@docs/conventions.md`. A missing target is an error
at the line that imports it. Code samples and HTML comments are skipped.

For an existing Ubiq configuration, enable `agent_imports: true`, include
the harness entry files in `docs`, and set `references.link.severity` to
`error` to make missing targets fail the check.
