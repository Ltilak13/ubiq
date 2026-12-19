---
name: command-catalog
question: 776
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-17
by: Proposed by an agent in a Claude Code session on 2026-12-17, for step command-catalog-decision of plan fewer-commands
options: [keep COMMAND_GROUPS as a hand-written dict in cli.py, add a commands field to each feature record and derive the groups from it, list the commands in a catalog whose entries name a group and the features they implement]
outcome:
  - "One catalog file, `src/ubiq/commands.json`, lists every top-level command once. It holds an ordered list of groups, each with a `name` and the `heading` that `--help` prints, and one entry per command with its `name`, its `group`, and `implements`: the feature records that the command is the entry point for."
  - "The catalog ships in the package, because `ubiq --help` reads it in every repository. This repository also binds it to a schema under `schemas:` in `ubiq.yaml`, whose `implements` names the `feature` namespace, so `ubiq check` fails at the line of an `implements` name that is no feature, as it does for the workflow catalog."
  - "`--help`, the `view=commands` reference block, and `ubiq adoption --plan` read the groups and the order from the catalog. `COMMAND_GROUPS` goes away."
  - Within a group, commands sort by the adoption position of the earliest feature each one implements, and then by name. The groups themselves keep the order the catalog lists them in.
  - "The groups follow a new user's path: Get started (`init`, `discover`, `explain`, `coverage`, `adoption`), Check (`check`, `compare`, `terms`, `overlap`), Write (`new`, `maps`, `sync`), and Explore (`query`, `graph`, `impact`, `diagram`, `next`)."
  - "A test keeps the catalog's command names equal to the parser's visible subcommands, each in exactly one group. The removed names of decision 0024 stay out of the catalog, and the count that the command-count test of decision 0024 holds is unchanged."
  - "`ubiq adoption --plan` names the commands that implement each feature it lists, so the next feature a repository can use comes with the command to try."
---

# Group and order the commands from one catalog

[Decision 0024](0024-command-surface.md) fixed the 17 command names. It did not
settle how they are presented, and today three places show them in three ways:

- `--help` prints them under the four headings of `COMMAND_GROUPS` in
  [cli.py](../../src/ubiq/cli.py), a hand-written dict that nothing checks
  against the features or the docs.
- The `view=commands` block in the [guide](../guide.md#commands-and-ci) lists them in
  the order the parser adds them, with no groups.
- `ubiq adoption --plan` lists the [features](../features.md) in adoption
  order, but names no command, so a reader cannot tell which command to run for
  the next feature.

The current groups also mislead a new user. "Check a repository" holds eight
commands of three kinds: setup (`init`, `discover`), writing (`new`), and checks.
"Adopt ubiq" holds only `adoption`, a scorecard, while `init` is elsewhere.
"Track work on GitHub" holds `next`, which reads local plan records, and `sync`,
whose plain form writes edited views back to frontmatter. `maps` writes files but
sits under "Explore records".

`question` is #776, the issue of plan [fewer-commands](../plans/fewer-commands.md),
which owns the command surface. `closes` is false, because that issue tracks the
plan's other steps.

## Options

Keeping `COMMAND_GROUPS` by hand costs nothing now, but every new command or
renamed group must be placed in the dict, the guide and the skills by memory, and
nothing ties a group to the features that the feature records already order.

A `commands` field on each feature record follows the pattern of `codes` and
`config`. But most features have no command of their own: about 25 of the 38 are
checks that run inside `ubiq check`. The field would be empty on most records, and
a group, which belongs to a command and not to a feature, would still need a home.

A command catalog reuses what the [workflow catalog](../../.ubiq/catalogs/workflows.json)
already does: each entry names the features it `implements`, and `ubiq check`
resolves the names. The link runs from the command to its features, the
direction in which it is many-to-many. With that link, the order inside a group
comes from the `requires` edges of the feature records, so a newcomer meets the
commands in the order they adopt the features, and no list keeps that order by
hand.

## Open points

- Which features `discover`, `explain` and `new` implement. If no feature record
  fits, the catalog shows the gap, and a feature record closes it.
- Whether every shipped feature must be reachable from at least one command or
  workflow. `check` would then list about 25 features. This decision does not
  require it.
- A `ubiq diagram commands` view of features and commands, next to
  the `diagram workflows` view that pull request
  [787](https://github.com/Ltilak13/ubiq/pull/787) adds. Not part of this decision.
- Adoption tiers for features. A feature's tier is its depth in the `requires` edges:
  0 when it requires nothing, else one more than the deepest feature it requires.
  The [feature list](../features.md) and `ubiq adoption --plan` could show the
  features under tier headings, derived and so never stale, where today the list is
  alphabetical. The tiers stay apart from the command groups, which follow a user's
  path and not a feature's kind. Not part of this decision. A hand-written `group`
  field on feature records waits until the tiers prove too coarse.
- Plan fewer-commands is still `active`. Its open questions could turn `discover`
  and `explain` into modes of `init` and `check`, which would shrink Get started.
  The steps that build this decision wait for the plan's last step, or join the
  plan as steps of their own.
