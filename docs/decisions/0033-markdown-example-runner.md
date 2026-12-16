---
name: markdown-example-runner
question: 213
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-16
by: proposed in a Claude Code session on 2026-12-16, for step inventory-change-decision of plan no-code-dogfood
built: false
options: [add a command to ubiq, add a mode to ubiq maps and ubiq check, keep a pinned local runner in the example that registers its operations, compile the whole record into the service, interpret the examples and generate nothing]
outcome:
  - "A Markdown record holds its examples in a table with one row for each example. A row names the starting stock, the operations to run in order, the result of the last operation, and the stock that is left. The table is the input of both tools below, and a person or an agent edits only it."
  - "The tools are two local scripts of the inventory example, `scripts/examples.ts` and `scripts/bindings.ts`, pinned by the example's lockfile and run by `npm run check`. The interpreter runs each row against the service. The generator renders the same rows as a Gherkin file. Neither reads the other's output."
  - "`scripts/bindings.ts` is the registry. It maps each operation word of the table to a call of the service. An operation with no binding is reported at its table row, in the form `FILE:LINE`, with the name of the file to extend, and the run exits non-zero and writes nothing."
  - "The generator writes only with `--write`. Without it, a generated file that differs from the table fails the check and the diff is printed. A second run of `--write` makes no edit."
  - "Ubiq core gets no new command, no new module and no new import. The command surface of [decision 0024](0024-command-surface.md) stays at 17, and `docs/module-map.md` does not change."
  - "The generator does not write the service. A rule that owns a region of the service, such as the outcome of a repeated release, is a later step. That step marks the region with generated markers, and this decision's runner then checks the region against the table."
  - The runner moves into ubiq only when a second repository needs it. A later `ubiq export` of the compiled form, as [decision 0011](0011-compiled-form.md) describes it, can then write the rows that the runner reads.
---

# Run the examples of a Markdown record with a pinned local runner

Step `inventory-change-from-markdown` of plan [no-code-dogfood](../plans/no-code-dogfood.md)
tracks issue #213: a maintainer fixes a bug, changes a rule, or adds a feature of the
[inventory application](../../examples/inventory/README.md) by editing Markdown, and a clean
checkout then runs the change with no agent. The step cannot start, because it needs two
tools that do not exist: something that reads the examples out of the Markdown, and
something that runs them against the service. This decision fixes their input, their output,
where they live, and how they stay inside the 17 commands of
[decision 0024](0024-command-surface.md). `question` is #213. `closes` is false, because that
issue also tracks the three demonstrations that follow.

## The gap

The example holds its requirement in `requirements/release.md` and its examples in
`features/release.feature`, and ubiq checks the trace that declares the first verified by the second. Change
"Repeated release succeeds" to "Repeated release fails" and the source evidence goes stale.
`npm run evidence` then refreshes the hash, the structural check passes, and the scenario
still expects success. The two files disagree and nothing runs the sentence. The goal
asks for a check that shows the disagreement
([AC10](../goals/no-code-spec-goal.md#editing-software-through-markdown)): run the example
that the approved record holds against the service, with the generated assertions out of
the way, because a generated test can agree with a faulty rewrite.

## Options

- **Add a command to ubiq.** `ubiq run` or `ubiq generate` would read the table and call the
  service. It cannot call a TypeScript service from Python without a process boundary that
  each adopting repository then writes, and it adds an 18th name.
  [Decision 0024](0024-command-surface.md) set 17 and says a new command changes the number in
  the same pull request, with a test that states it. The service's language is the part that
  differs between repositories, and a command in core is the part that does not.
- **Add a mode to `ubiq maps` and `ubiq check`.** The cap holds, and `maps --write` already
  writes a generated block, shows a preview without `--write` and fails `check` when the block is
  stale. But a mode of `maps` writes blocks of Markdown, and this output is a `.feature` file.
  `check` is static, and running the service is not. The mode would still need the process
  boundary of the first option, and it would give `maps` a second job that its decision did not
  settle.
- **Keep a pinned local runner in the example, with a registry of operations.** This is the
  outcome. It is the form that the words of issue #213 ask for: "registered local rules or
  generators", "pinned local tools", and "report the Markdown location and the extension
  required" for a missing binding. The runner and the service share a language and a lockfile,
  so the run needs no boundary. Ubiq core is unchanged, which keeps the 17 commands and the
  [module map](../module-map.md) as they are.
- **Compile the whole record into the service.** The
  [Markdown compiler design](../research/markdown-compiler.md) points this way, and
  decisions [0007](0007-record-owned-phrases.md) to [0013](0013-pronoun-references.md) accept
  its grammar and none is built. It would cover the policy change in full, because the
  service is then output. It is a plan of its own, and it makes this step wait on the
  parser, the phrase registry and a TypeScript backend. The recommended runner does not
  conflict with it: the table here is the "scenarios" section of that design, and the compiler
  can later write the rows that the runner reads.
- **Interpret the examples and generate nothing.** The smallest tool, and it catches the faulty
  rewrite. It leaves the Gherkin file hand-written, so the Markdown and the `.feature` file
  can still disagree, which is the gap of the first section. The generator is a render of
  the same rows, and it is cheap once the parser exists.

## The input

One table, in a Markdown record that `ubiq check` already reads. Each row is one example:

| Example | Stock | Steps | Result | Units left |
| --- | --- | --- | --- | --- |
| Release and repeat the release | widget 5 | reserve r1 widget 3; release r1; release r1 | ok | 5 |
| Reject an unknown reservation | widget 5 | release missing | unknown_reservation | 5 |

`Stock` is an item and its units. `Steps` are operations, separated by `;`, each an
operation word and its arguments. `Result` is `ok` or the error of the last step. `Units
left` is the stock of the item after the last step. The format is small on purpose: it
holds the result and the units of each scenario of `release.feature`, drops its count of
reservations, which a column can add later, and holds a bug-fix row (`release r1;
release r1` leaves five units, not ten) and a policy row (the second release returns
`already_released`) as a changed cell. A second item or a different check than units left
widens the columns, and that is the first thing a later step adds.

## The two tools

**The interpreter** parses the rows, looks up each operation in the registry, runs the steps
against a fresh service and compares the result and the units. It reads the table and the
service, and no generated file. A faulty rewrite that returns `already_released` and restores
the stock again fails the units column, with the generated tests and the evidence hashes
refreshed, because neither is an input. A missing binding stops the run before any step runs.

**The generator** renders each row as a Gherkin scenario in
`features/generated/release-examples.feature`. The file begins with a comment that names the
table it came from. The feature runner does not read that folder yet. Running generated
scenarios is a later step, and the interpreter's result does not depend on it.

Both are one parse of the table, so a row that one reads, the other reads. Each failure is
`FILE:LINE: message`, the form that ubiq's own diagnostics use, so an editor that links
`ubiq check` output links these.

## How it stays inside the cap

No command is added, and no ubiq module is added or changed. `npm run check` of the
example calls the runner, as it calls `tsc`, `eslint` and the trace check today, and the
`inventory-example` workflow already runs `npm run check`. CI needs no new job. In
this repository's own checks, the decision touches `examples/inventory` and the records
only, so `scripts/module_map.py --check`, `tests/test_command_surface.py` and the spec
guarantees are untouched.

## What this does not settle

- **Which output the generator owns.** The prototype generates a Gherkin file. The bug fix
  and the policy change also want a region of the service to follow from a rule. This
  decision keeps that for a later pull request, and it says how: a marked region that the
  runner regenerates and compares, so an edit inside it fails. An example alone does not
  say how to repair arbitrary hand-written code, as the issue states.
- **The new-feature case.** Typed dependencies in frontmatter, a missing dependency and
  conflicting expectations are the work of other plan steps. The runner reads a record that
  those steps already select, and a key check on the table's first column would use
  [decision 0029](0029-table-keys.md), which checks only a table inside a marker. The table has no marker yet.
- **A second repository.** Its service may not be TypeScript. The table, the closed registry
  and the `FILE:LINE` report are the part that carries over. Moving the parser into ubiq,
  as an export that a local runner reads, is the revisit point.

## Open points

- **Where the table lives.** Recommendation: a new file `specs/release-examples.md` of the
  example, outside the globs that ubiq reads as records, so ubiq's source coverage (E010) does
  not ask for a trace entry. Registering it as an acceptance record in the trace is the follow-up
  that lets `ubiq check` read it. Putting the table inside `release.md` would change its
  evidence hash on every edit, which is honest and noisy.
- **One table or one per requirement.** Recommendation: one per requirement record, so a
  change to one rule edits one file.
- **A prototype.** A prototype of this decision proves the recommended option on one
  fixture: the release examples, the interpreter, the generator and the missing-binding
  report, with tests. It is the layer above this pull request.
