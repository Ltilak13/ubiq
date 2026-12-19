---
name: skill-requirements
question: 151
status: proposed
closes: false
accept_on_merge: true
built: false
decided: 2026-12-15
by: Claude Code proposed it for Ltilak13, for step skill-requirements-decision of plan no-code-dogfood, in a Claude Code session on 2026-12-15
options: [keep the preconditions as prose in each skill, declare requires and provides in each skill's overlay and check the declaration, declare requires and provides in the overlay and check that every route reaches the provider, declare them in SKILL.md frontmatter, state each requirement in a shared part that skills include]
outcome:
  - A skill overlay may declare `requires`, a list of precondition terms, and `provides`, a list of precondition terms. A precondition is a glossary term in a new namespace, and its record states the condition once. `SKILL.md` frontmatter keeps only the keys that agent harnesses read ([decision 0015](0015-skill-procedures.md)).
  - A term has at most one provider. A second record that provides it is an error, as a name that two records define is E001 today.
  - "`ubiq check` follows the `uses` edges from each skill that requires a term toward its callers. For a skill A that `uses` B, where B requires T, it reports an error at A unless A provides T, A requires T itself, or the route from A to B passes through the provider of T. A `routes` edge neither supplies nor carries a requirement."
  - A requirement that no record provides is an error at the requiring skill, and a `provides` that nothing requires is a warning.
  - The check proves that the route includes the provider. It does not prove that the agent ran the provider. That stays with the provider step's `Done:` check, which is judgment ([decision 0015](0015-skill-procedures.md#procedures-and-steps)).
  - Each precondition that skills repeat today moves into one term, and each skill that repeats it declares `requires` and links the term instead of rewording it.
---

# Skill preconditions as declared requirements

This record proposes one change and states what it does not do. The owner decides it by
merging its pull request ([propose and accept a decision](README.md#propose-and-accept-a-decision)).
`question` is #151, the issue of [decision 0015](0015-skill-procedures.md), because no
issue of its own exists yet. `closes` is false, because that issue tracks other work.

## The problem

A skill that cannot run without a state says so in prose, and each skill words it
differently. [compose-ubiq](../../skills/compose-ubiq/SKILL.md) already names the case:
"a precondition that six skills repeat in different words". ubiq finds the repeated text
(`ubiq overlap`), but it can not tell that two sentences state the same condition, and it
can not tell that a skill calls another without the state that the callee needs.

The skills in `Ltilak13/ai` repeat these preconditions. Each line below is a requirement
that a skill states in its own words.

| Precondition | Where it is stated |
| --- | --- |
| The worktree is clean and the branch is attached | `push-branch` ("Require a clean worktree and an attached branch"; "Recheck the clean worktree, branch identity, and expected `HEAD` SHA before pushing"), `publish-pr` ("Require a clean task worktree and task-only commits without AI coauthor trailers"), `resolve-stack` ("Require clean affected worktrees before starting a new operation"), `_shared/pr-checkout` ("require a clean worktree before pushing"), `commit-slices` ("when the target window ends at `HEAD` and the worktree is clean; otherwise stop") |
| Validation evidence is current | `push-branch` ("Require those gates to pass before pushing"; "Stop if any required caller gate no longer covers this state"), `publish-pr` ("Use validate-change when current validation evidence is absent or stale"; "current gate evidence"), `triage-pr-comments` ("Follow push-branch with ... current gate evidence") |
| The branch is committed before it is pushed | `push-slices` (runs `commit-slices`, then `push-branch`), `idea-to-pr` (commit, then "delegates the branch push to push-branch"), `triage-pr-comments` (`commit-slices`, then `push-branch`) |
| The `gh stack` extension is installed and authenticated | `resolve-stack` ("Check `gh stack --help` and authentication. If the extension is absent, report ... as the prerequisite") |
| The task checkout is the PR's head | `triage-pr-comments` and `publish-pr`, each through `_shared/pr-checkout` |

This repository repeats two of its own. [AGENTS.md](../../AGENTS.md) says to run
[dev-env.sh](../../scripts/dev-env.sh) once in each checkout before any tool in
`.venv/bin`, and [picking free work](../plans/README.md#picking-free-work) says to set
`GITHUB_TOKEN` before `ubiq next`. Each is a precondition with one provider: the script,
and the person who sets the variable.

The third row shows the Effect-style case. `push-branch` needs a committed branch. Only
`commit-slices` makes one, and `push-slices` is correct only because it calls the two in
that order. A caller that skips the first call looks the same to ubiq as one that makes it.

## The idea

A TypeScript function that must run inside a transaction can take an `InTransaction`
service in its type. Only the `transaction` helper provides it, and the program does not
compile until every requirement is provided. Three parts carry over:

- The requirement is a declared name, not a sentence.
- One place provides it.
- A tool walks the call graph and reports a call that reaches the requirement without the
  provider.

ubiq already has the graph: `uses` is an invoke edge, `routes` is a route edge, and a walk
follows invoke and include edges only ([composition edges](../spec.md#composition-edges)).
It also has the rule for one owner of a name, E001. What it lacks is a name for a
precondition and a check that reads the walk against it.

## Options

- **Keep the preconditions as prose.** Nothing changes. Each skill keeps its own wording,
  `ubiq overlap` finds near copies, and nothing finds a caller that leaves a step out.
- **Declare, and check the declaration only.** A skill declares `requires`, and one
  record declares `provides`. `ubiq check` reports a requirement with no provider and a
  term with two. It does not read `uses`. The skills say the same thing in one term, and a
  reader can follow the link to the provider. A caller that skips the provider still
  passes.
- **Declare, and check the walk.** The same declaration, plus the walk in the outcome.
  The check runs at the calling skill, the place that has to change. This is the proposal.
- **Put the keys in `SKILL.md` frontmatter.** The skill file would show its own
  requirements. It breaks decision 0015's rule that `SKILL.md` keeps only the keys that
  harnesses read, and an installer would copy keys that no harness reads into every
  harness.
- **State each precondition in a shared part.** The existing include edge already does
  this for text: [compose-ubiq](../../skills/compose-ubiq/SKILL.md) step 2 extracts a part
  for "a precondition that six skills repeat". It removes the repeated wording, and it does
  not say which skill makes the condition true, so no check can follow it. It is the
  prose half of this proposal, and the term in the outcome is its shared part.

The third option is the proposal, and the second is the fallback if the walk is too
costly to build first. The second option is a strict subset: its step lands first without
losing anything.

## Where the keys live

In the overlay, beside `uses` and `routes`. Decision 0015 puts a skill's extra metadata
there, and `overlay.yaml` already lists `uses` and `routes`, so the schema change adds
two properties of the same shape. The change follows the
[schema change workflow](../schema-workflow.md): the overlay schema, the spec's
[composition edges](../spec.md#composition-edges) table, and a test for each diagnostic.

A precondition term needs a home. It is a glossary record in a new namespace, for
example `precondition`, so it has a name, a definition, and a link target. Two choices are
left for the pull request that builds this, and neither changes the outcome:

- Whether `provides` names a term or the record that provides it also carries the term as
  its own. A script such as `dev-env.sh` has an overlay record and can provide.
- Whether the field is `requires`. Plan steps and features already use `requires` as an
  [x-ubiq-ref](../../glossary/x-ubiq-ref.md) edge with a cycle check (E014), and a skill's
  `requires` would mean something else. A different name, such as `needs`, avoids the
  collision. The outcome names the idea, not the field.

## The check

Take the invoke edges of the skills (overlay `uses`, and include links). For each skill
S that requires T:

1. T must have exactly one provider P. Otherwise it is an error at S: no provider, or two.
2. For each caller C of S, walk the callers and the route of the call. The route from C to
   S is satisfied when C provides T, when C requires T itself (C passes the burden up to
   its own callers), or when a skill on the route provides T before S runs.

The third clause needs the order of the calls, and `uses` is a set. A skill that calls
`commit-slices` and then `push-branch` lists both in `uses`, and the list has no order.
There are two ways to read it, and the pull request that builds this picks one:

- Order does not count. C is satisfied when P is anywhere among C's invoke edges. A caller
  that calls both in the wrong order passes.
- Order counts. C lists `uses` in call order, and P must come before S. This makes the list
  an ordered one, which is a larger change to the overlay.

The proposal takes the first reading. It catches the missing call, which is the common
error, and leaves the wrong order to the step's `Done:` check.

The diagnostic names the calling skill, the requirement, and the callee that needs it:
`push-slices uses push-branch, which requires committed-branch, and no skill on that route
provides it`. It is an error, because a route without its provider is wrong the way an
unresolved link is.

## What the check does not prove

The check proves that a route includes the provider. It does not prove that the agent ran
it, that it passed, or that its result still holds when the callee runs. `push-branch`'s
"Recheck the clean worktree" stays, for that reason: the state can change between the
provider and the use. Whether a step did its work remains the judgment of its `Done:`
check ([decision 0015](0015-skill-procedures.md#procedures-and-steps)), and no test in ubiq
decides it. A skill that wants a runtime guard keeps writing one.

It also proves nothing about a precondition that no skill provides, such as `GITHUB_TOKEN`
set by the person. That term has a provider that is not a record. The proposal gives it
the term and no `provides`, and the first diagnostic then fires on every skill that
requires it. A term needs a way to say that the person provides it, for example
`provided_by: user`. That is a field of the term's record, and it is the one open design
point of this proposal.

## What this does not change

- `uses` and `routes` mean what they mean today, and a skill with no `requires` is checked
  as before.
- A walk still follows invoke and include edges only. The new check reads the same graph.
- No skill gains or loses a step. The change is in what each skill declares and what
  `ubiq check` reports.

## Not decided here

- The field names and the namespace.
- Order of calls, as above.
- The `provided_by` field, or another way to say that the person provides a term.
- Which of the five preconditions in the table move first. The table lists the
  candidates, and a later pull request picks a few and runs `ubiq overlap` before and
  after, as [compose-ubiq](../../skills/compose-ubiq/SKILL.md) step 4 does.
- A plan to build it. The owner's acceptance comes first, and the steps follow.
