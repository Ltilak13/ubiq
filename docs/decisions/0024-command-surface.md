---
name: command-surface
question: 460
status: accepted
closes: false
decided: 2026-12-14
by: Ltilak13 accepted it by merging pull request 652 and the stack on it on 2026-12-14, and answered the four review points in a Claude Code session the same day
built: true
options: [keep the 27 commands, merge ten commands into the 17 that stay, merge ten commands and also fold discover and explain and impact and compare, move the repository generators to scripts]
outcome:
  - "`ubiq` has 17 top-level commands: `init`, `discover`, `check`, `terms`, `explain`, `new`, `coverage`, `overlap`, `query`, `graph`, `impact`, `compare`, `maps`, `diagram`, `adoption`, `sync`, and `next`."
  - "Ten names go away, and each becomes a mode of a command that stays or a script of this repository: `refs` is `terms --refs TERM`, `candidates` is `terms --candidates`, `related` is `graph TARGET --edge EDGE`, `state-diagram` is `diagram state TARGET`, `schema-diagram` is `diagram schema`, `plan` is `adoption --plan`, `decisions`, `plans`, `support` and `reference` are `maps`, and `doctor` is a script in `scripts/`. `diagram` is the one new name."
  - A replacement takes the options of the command it replaces and prints the same output, so a caller changes the command name and nothing else.
  - A removed name stays for one minor release as a hidden subcommand. `--help` does not list it. It runs nothing, prints the replacement on stderr, and exits 2. The minor release after that removes it. `doctor` is the exception, because only this repository calls it, so it goes without a hidden release.
  - "`discover` and `explain` stay as commands. Each prints a report whose format differs from the output of `init` and `check`, so a flag on those would be a second command under another name."
  - "`impact` and `compare` stay as two commands. CI in adopting repositories calls each one by name, and each answers one question."
  - "`ubiq maps` generates the lists that `decisions`, `plans`, `support` and `reference` generate today. They stay in the command and do not move to `scripts/`, because an adopting repository can have decision, plan and support records too. A repository with none of those records gets the output it gets today."
  - A test states the maximum number of top-level commands, set to 17. A new command changes that number in the same pull request.
  - "`ubiq decide` does not become a command. Plan decision-queue shows its queue through `ubiq next --owner`, so the maximum stays 17."
---

# Fix ubiq's command names at 17

`ubiq --help` lists 27 commands at commit c93757f. Plan
[fewer-commands](../plans/done/fewer-commands.md) removes ten of them, and each of its steps
changes a name that users, docs, skills and CI call. This decision fixes the names that
stay and the rule for a name that goes, so that the six steps that follow it can land in
any order without choosing again. Step `command-surface-decision` of that plan tracks it,
and every other step of the plan waits for it.

`question` is #460, the issue of plan [simplification-2](../plans/simplification-2.md),
which plan `fewer-commands` uses until it has its own. `closes` is false, because that
issue tracks other work.

## Options

- **Keep the 27 commands.** Nothing breaks. Each name stays something a new user reads in
  `--help`, and something the guide, the skills and the tests keep current. Five of them
  serve only this repository.
- **Merge ten commands into the 17 that stay.** The plan's table. Each removed command
  shares its subject with a command that stays: `refs` and `candidates` ask about the
  glossary as `terms` does, `related` lists the edges that `graph` shows, and the four
  generators preview and write a generated block as `maps` does. No behavior goes away.
- **Merge ten, and also fold `discover`, `explain`, `impact` and `compare`.** That leaves
  14 names: `init --preview`, `check --explain`, and one command for the two `--since`
  reports. The hosts would each print two unrelated formats, and the two `--since`
  commands are the ones that CI in an adopting repository calls by name.
- **Move the repository generators to `scripts/`.** `decisions`, `plans`, `support` and
  `reference` would leave the package. An adopting repository that keeps decision, plan
  or support records would lose its generated lists.

The second option is the outcome.

## The 17 commands

| Group in `--help` | Commands |
| --- | --- |
| Check a repository | `init`, `discover`, `check`, `terms`, `explain`, `new`, `coverage`, `overlap` |
| Explore records | `query`, `graph`, `impact`, `compare`, `maps`, `diagram` |
| Adopt ubiq | `adoption` |
| Track work on GitHub | `sync`, `next` |

The group "Maintain ubiq's own repository" has no command left, so `--help` drops it.

## A removed name

| Removed | Replacement |
| --- | --- |
| `refs TERM` | `terms --refs TERM` |
| `candidates` | `terms --candidates` |
| `related TARGET --edge EDGE` | `graph TARGET --edge EDGE` |
| `state-diagram TARGET` | `diagram state TARGET` |
| `schema-diagram` | `diagram schema` |
| `plan` | `adoption --plan` |
| `decisions`, `plans`, `support`, `reference` | `maps` |
| `doctor` | a script in `scripts/` that [dev-env.sh](../../scripts/dev-env.sh) calls |

A removed name stays for one minor release as a hidden subcommand that prints its
replacement and exits 2. It does not run the replacement. A pre-commit hook or a CI job
that still calls the old name then fails with a message that says what to write, and it
does not pass silently for a release and break at the next. Exit 2 is the code ubiq
already uses for a run that could not do its work.

## Answers to the review points

The proposal left four points open, and the owner answered them when accepting it.

- A removed name fails. The hidden subcommand prints the replacement and exits 2, and
  does not run it. A pinned hook then fails with the fix in its output.
- `refs` is `terms --refs TERM`. It does not stay as a command.
- `diagram` is a command, with `diagram state TARGET` and `diagram schema`. The two
  diagrams do not move under `graph`.
- `ubiq decide` does not count, because it does not become a command. Plan
  [decision-queue](../plans/decision-queue.md) shows its queue through `ubiq next --owner`.

The README and the guide name the new commands, and the release they pin, v0.16.1, has
the old ones. The owner accepted that gap until the next release.
