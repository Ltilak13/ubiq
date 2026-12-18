---
name: tracking-package
question: 460
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-18
by: Proposed by an agent in a Claude Code session on 2026-12-18, for step tracking-package-decision of plan simplification-2
options: [keep src/ubiq flat and split sync.py into more top-level modules, put the GitHub sync modules in one package named ubiq.tracking, make a package for every cluster of modules in one change, make one package for each goal]
outcome:
  - "`src/ubiq/tracking/` is a package. It holds the four modules that mirror records to GitHub: `sync`, `github`, `landed`, and `ready`."
  - "A module belongs in the package when its job is to turn records into the desired state of issues, to read or write GitHub, or to decide from pull requests which work landed or can start. A module that checks a record field inside `ubiq check` or renders records as a generated block stays outside, so `advances`, `moves`, `decisions`, `plan_index`, and `goal_index` do not move."
  - "`github` is the only module in `src/ubiq` that opens a network connection, and a test pins that."
  - "A module moves with `git mv` in a pull request that changes its imports and nothing else. A split of a moved module is a later pull request."
  - "A sidecar moves with its module, and each symbol id takes the new module path: `symbol:ubiq.sync.NAME` becomes `symbol:ubiq.tracking.sync.NAME`. The old id is not kept as an alias."
  - "The old import paths are not kept. `ubiq.cli:main` is the only entry point, and `ubiq.support`, the one import the guide documents, does not move."
  - "The move's pull request makes the module map and the six tests that list `src/ubiq/*.py` walk packages too, so a module in a package stays under the checks it is under today."
  - "Every other module stays flat. A second package needs its own decision, and it follows the move, sidecar, and import rules above."
---

# Put the GitHub sync modules in a `tracking` package

[src/ubiq](../../src/ubiq) holds 72 modules in one folder at commit a27c627, and
[sync.py](../../src/ubiq/sync.py) is the largest, at 2,311 lines. Step
`split-sync-module` of plan [simplification-2](../plans/simplification-2.md) took the
GitHub adapter and `ubiq next` out of it, into [github.py](../../src/ubiq/github.py)
and [ready.py](../../src/ubiq/ready.py), and both landed as top-level modules. The next
split of `sync.py` needs a place for its pieces. This decision names that place and the
rules for moving a module into it, so that the split after it does not choose again.

`question` is #460, the issue of plan `simplification-2`, which owns the structure of
the source. `closes` is false, because that issue tracks the plan's other steps.

## Options

- **Keep the folder flat and split `sync.py` into more top-level modules.** Nothing
  moves, and no citation changes. `sync.py` has six banners, so the split adds about
  five modules to a folder of 72, with names such as `sync_planner` that carry the
  grouping in a prefix. The [module map](../module-map.md) gets five more boxes and no
  way to show that they belong together.
- **Put the GitHub sync modules in one package.** Four modules move, and the pieces of
  a later split of `sync.py` land beside them. The cost is one pull request that changes
  import lines, citations, and symbol ids, and it is counted below.
- **Make a package for every cluster in one change.** The imports also show a group of
  about 20 modules that check or generate blocks, and a group of about nine that link
  records to code. Moving all of them at once touches most of the 72 modules while 30
  pull requests are open, and the membership of those two groups is less clear than this
  one.
- **Make one package for each goal.** The [goal index](../goals/README.md#organization-and-dependencies)
  says that the goals are product outcomes and not folder hierarchies. Most modules
  serve several goals, so the folders would not match the imports.

The second option is the outcome.

## Why these four modules

| Module | Lines | Its job |
| --- | --- | --- |
| `sync` | 2,311 | Turns records into the desired state of issues, compares it with GitHub, and plans the actions |
| `github` | 695 | The REST adapter, and how GitHub text names issues |
| `landed` | 403 | Decides which merged pull requests did a step's work, and reads step markers and spans |
| `ready` | 154 | `ubiq next`: the steps that can start, and what already covers them |

They are the only part of ubiq that depends on a vendor and on the network. The rest
is a checker that reads files and gives the same answer each time. Keeping the two
apart in the source makes that boundary one that a test can state: `github` is the only
module that imports `urllib.request`.

Inside the group the imports point one way. [landed.py](../../src/ubiq/landed.py)
imports only `base` and `revision`, `github` imports `landed`, `sync` imports both, and
`ready` imports all three. Five flat modules import the group: `cli`, `build`,
`adoption`, `collisions`, and `proof`.

Some modules look related and stay outside:

- [advances.py](../../src/ubiq/advances.py) and [moves.py](../../src/ubiq/moves.py)
  check a plan step's fields inside `ubiq check`. The sync reads their results, and the
  check runs with no GitHub.
- [collisions.py](../../src/ubiq/collisions.py) reads open pull requests through the
  adapter, but its subject is which features and symbols two pull requests share. It
  imports `ubiq.tracking.github` and stays with the impact modules.
- [plan.py](../../src/ubiq/plan.py) is the adoption order of ubiq's features, despite
  its name.

## What the move changes

Counted on commit a27c627:

| What | Count |
| --- | --- |
| Symbol records in the three sidecars (`sync.md`, `github.md`, `ready.md`) | 74 |
| Citations of those symbol ids outside the sidecars, most of them in [feature.yaml](../../.ubiq/schemas/feature.yaml) | 14 |
| Citations of the four paths in docs, skills, workflows, and `ubiq.yaml` | 35 |
| Test and script files that import one of the four modules | 37 |
| Checks that list `src/ubiq/*.py` and so would miss a package | 7 |

The symbol check derives an id from the module's path and looks for the sidecar beside
the module, so the sidecar rule and the id rule in the outcome follow from the check.
They are not a second choice.

The seven checks are [module_map.py](../../scripts/module_map.py) and the tests
`test_dead_code`, `test_diagnostic_table`, `test_leaf_module`, `test_module_jobs`,
`test_module_map`, and `test_sync_action_table`. Each one would pass without looking at
a module in the package. The move's pull request changes them first.

## When to do it

Four open pull requests change the four modules: 889 and 895, which pass the index
alone to more functions, and 792 and 819 in the trials stack.

- The move waits until those pull requests merge, or it lands in one sitting between
  them. Git follows a renamed file through a rebase, so a pull request that is open
  during the move rebases without a hand merge.
- A split has no such tolerance. Git cannot follow one file that becomes five, so each
  split of `sync.py` lands when no open pull request changes the section that it moves.
- Steps `typed-work-records` and `kind-table` of plan `simplification-2` have not
  started. They change the sections that a split would follow, so the split's seams are
  chosen after they land.

This decision schedules no step. The plan gets a step for the move and a step for each
split when the pull requests above have merged.

## Open points

- [proof.py](../../src/ubiq/proof.py) imports `step_marker` from `landed`, so a module
  that `ubiq check` uses would import the package. The move either leaves the marker
  and span helpers in a flat module or accepts that import.
- Each symbol id changes at the move, and the id of a symbol that leaves `sync` changes
  again at its split. With 14 citations outside the sidecars the cost is small, and
  doing the move and the first split in one pull request would lose the rebase
  tolerance.
- The package ships `py.typed`. Nothing in this repository shows a caller outside it
  that imports `ubiq.sync` or `ubiq.github`, but the check covered this repository
  only. If an adopting repository imports them, the move needs one release with the old
  paths.
- The two other groups, the block checks and the code links, are not decided here. The
  move shows what a package costs in this repository, and that number should decide
  whether they follow.
