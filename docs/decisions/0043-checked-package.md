---
name: checked-package
question: 460
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-19
by: "An agent proposed it for step checked-package-decision of plan simplification-2"
options: [keep the six modules flat, put the six modules that check author-written structures in one package named ubiq.checked and drop the prefix from their names, move them into the package and keep the file names, decide the layout of every remaining module in one change]
outcome:
  - "`src/ubiq/checked/` is a package. It holds the six modules that check a structure an author wrote under the `<!-- ubiq:check -->` marker: `authored`, `lists`, `outlines`, `tables`, `task_lists`, and `table_keys`."
  - "A module belongs in the package when it reads that marker through `authored`, or is `authored` itself. A test pins the rule from both sides: every module outside the package that imports `authored` fails it, and so does a module in the package that does not."
  - "The package carries the grouping, so a moved module drops its `checked_` prefix: `ubiq.checked_tables` becomes `ubiq.checked.tables`. `authored` and `table_keys` keep their names."
  - "The move follows the rules of decision tracking-package: `git mv` in a pull request that changes import lines and nothing else, no alias for an old import path, and a split of a moved module in a later pull request."
  - "Every other module stays flat. A third package needs its own decision, and that decision states the cost counted here beside its own."
---

# Put the author-written structure checks in a `checked` package

[Decision 0040](0040-tracking-package.md) made the first package in
[src/ubiq](../../src/ubiq) and left two groups open: the modules that check or generate
blocks, and the modules that link records to code. It said that the cost of its move
should decide whether they follow. That move landed in pull request 915. This decision
takes the part of the first group whose membership the imports settle, and counts what
the move costs.

`question` is #460, the issue of plan [simplification-2](../plans/simplification-2.md),
which owns the structure of the source. `closes` is false, because that issue tracks the
plan's other steps.

## Why these six modules

On commit 4f55fd1, `src/ubiq` holds 72 modules in one folder and four in `tracking`. Six
of the 72 have one job: each checks a structure that an author wrote by hand and marked
with `<!-- ubiq:check -->`, against the records.

| Module today | Lines | Its job | Name in the package |
| --- | --- | --- | --- |
| `authored` | 232 | Reads the marker and its attributes, which the other five share | `authored` |
| `checked_lists` | 111 | The order that an ordered list claims for records (W025) | `lists` |
| `checked_outlines` | 98 | The sections that a document says other documents have (W027) | `outlines` |
| `checked_tables` | 179 | The record facts that a table asserts (W023) | `tables` |
| `checked_task_lists` | 137 | The state that a task list claims for records (W026) | `task_lists` |
| `table_keys` | 114 | No two rows of a generated or checked table share a key (W028) | `table_keys` |

The imports draw the boundary without a judgment call:

- `authored` is imported by the other five and by no other module.
- Two modules outside the group import any of the six: `build`, which runs the five
  checks, and `adoption`, which reads their marker names for the scorecard.
- Inside the group the imports point one way. The five import `authored`, and
  `table_keys` also imports `checked_tables`.

So the membership rule is one sentence that a test can state, and decision 0040 named
unclear membership as the reason not to move the larger groups.

## Options

- **Keep the six modules flat.** Nothing moves. The folder keeps four names that carry
  their grouping in a prefix, which decision 0040 counted against a flat split of
  `sync.py`, and the [module map](../module-map.md) keeps six boxes with no way to show
  that they belong together.
- **Move them into `ubiq.checked` and drop the prefix.** Six modules move. A reader who
  opens `src/ubiq/checked` sees every check of an author-written structure and nothing
  else, and a new one, such as a checked definition list, has an obvious home.
- **Move them and keep the file names.** The import path would read
  `ubiq.checked.checked_tables`. It costs the same edits as the option above and keeps
  the prefix that the package replaces.
- **Decide the layout of every remaining module in one change.** The other candidate
  groups are larger, and their membership needs judgment. `blocks` is imported by 19
  modules, and `mermaid` serves both a command and a check. A layout for all of them
  would be argued from names, and this move gives the next decision a number to argue
  from.

The second option is the outcome.

## What the move changes

Counted on commit 4f55fd1:

| What | Count |
| --- | --- |
| Modules that move | 6 |
| Symbol records in sidecars beside them | 0 |
| Citations of a symbol id of the six | 0 |
| Citations of one of the six paths in docs, skills, workflows, and `ubiq.yaml` | 1 |
| Modules in `src/ubiq` outside the group that import one of the six | 2 |
| Test files that import one of the six | 9 |

The tracking move changed 74 symbol records, 49 citations, and 37 test and script files.
This one is smaller because none of the six has a sidecar. The seven checks that list
`src/ubiq/*.py` already walk packages since pull request 915, so this move changes none
of them.

## What this does for a reader

The aim is a source tree that a person or an agent can read from its folder names.
After this move the package list says two things: `tracking` talks to GitHub, and
`checked` holds the checks of what an author wrote by hand. The flat folder goes from 72
modules to 66.

The move is small on purpose. It is a prototype of the rule more than of the layout: if
"a package is a group that one import-based test can pin" holds here, the same test
shape can decide the next group.

## Open points

- [authored_mermaid.py](../../src/ubiq/authored_mermaid.py) checks an author-written
  Mermaid diagram and uses a marker with the same name, written as a Mermaid comment. It
  does not import `authored`, and `view_edits` imports it to carry an edited diagram
  back to frontmatter. By the rule it stays outside. If it should move, the rule needs a
  second clause, and that is a change to this decision.
- The name `checked` is also the first word of `checkable-prose.md` and of plan
  `checked-evidence`, which are about other things. `authored` is the alternative
  package name, and it would make the marker module `ubiq.authored.authored`.
- The package ships `py.typed`. Nothing in this repository shows a caller outside it
  that imports one of the six, as for decision 0040, and the check covered this
  repository only.
- The groups this leaves open are the generated blocks (`blocks`, `decisions`,
  `goal_index`, `plan_index`, `reference_blocks`, `related`, `readmes`), the diagrams
  (`mermaid`, `schema_diagram`, `state_diagram`, `workflow_diagram`, `record_maps`), and
  the change-impact modules (`review`, `feature_impact`, `breakage`, `collisions`,
  `interactions`). Step `generated-block-table` of plan `simplification-2` merges five
  of the first group into one mechanism, so that group is decided after it lands.
