---
name: agents
description: How to work in the ubiq repository. Routes each kind of change to the reference that owns it and lists the checks to run before finishing.
uses: [policy:fact homes policy]
routes: [part:adding work, part:cloud stacks, part:pin an action, policy:goal evidence policy, skill:maintain-ubiq]
---

# Working in ubiq

Ubiq is a linker for prose. This repository runs it on itself: goals, plans,
features, decisions, skills, and this file are records that `ubiq check`
validates, and GitHub issues are generated from those records.

This file routes you to the reference that owns each rule. Read that reference
before you change what it covers, and link to it instead of restating it
([fact homes policy](docs/policies/fact-homes.md)).

## Find your reference

<!-- ubiq:check source=self edges="Read first=routes" complete=true -->
| When you | Read first |
| --- | --- |
| Need the reason behind a design, or explain ubiq to someone | [What ubiq makes checkable](docs/checkable-prose.md) |
| Add, schedule, or finish work: a criterion, plan step, feature, or decision | [Adding work](docs/agents/add-work.md) |
| Propose a decision, or stack work on one | [Propose and accept a decision](docs/decisions/README.md#propose-and-accept-a-decision) |
| Pick a plan step to work on | [Picking free work](docs/plans/README.md#picking-free-work) |
| Build the steps of a proposed plan | [Prototype a proposed plan](docs/plans/README.md#prototype-a-proposed-plan) |
| Assess a goal criterion or cite evidence for one | [Goal evidence policy](docs/policies/goal-evidence.md) |
| Edit `docs/spec.md`, `src/ubiq/kinds.py`, or the survey pins | [Spec guarantees rule](.cursor/rules/ubiq-project.mdc) |
| Edit a skill under `skills/` | [Skill links rule](.cursor/rules/skill-links.mdc) and [composable skills](docs/guide.md#composable-skills) |
| Change a frontmatter schema | [Schema change workflow](docs/schema-workflow.md) |
| Fix references, unlinked mentions, or glossary terms | [maintain-ubiq](skills/maintain-ubiq/SKILL.md) |
| Touch GitHub issues, labels, or the sync | [GitHub sync](docs/github-sync.md) |
| Open, stack, or merge pull requests | [Stacks](docs/agents/stacks.md) |
| Add or change an action in a workflow | [Pin a new GitHub Action](docs/agents/pin-github-action.md) |
| Need to know how the code is laid out, or where a new check, block, or command goes | [Architecture](docs/architecture.md) |
| Add, remove, or change an import between modules in `src/ubiq` | [Module map](docs/module-map.md) |
<!-- /ubiq:check -->

## Rules that live here

- Before you call a plan step free, run `ubiq next --results FILE` with
  `GITHUB_TOKEN` set, and search the open and merged pull requests for it. An
  empty `pr` alone doesn't mean nobody did the work
  ([picking free work](docs/plans/README.md#picking-free-work)).
- Never write a GitHub issue by hand. Change the record, and the sync acts on
  `main` ([hook](.codex/hooks/block-issue-writes.py)).
- When a rule or check forces an awkward form, such as a dodge glob, a stale name kept for a
  citation, an allowlist entry, or a hand-rolled replacement for a standard tool, the rule is the
  defect. Fix it in its own commit, or stop and report it; don't write around it.
- Link with relative Markdown links, and link a term to its record the same
  way: ubiq checks a link to a record as a reference. Don't write `[[term]]`
  in this repository; GitHub and Obsidian don't open it.
- Don't change the version or the install pins. The release workflow sets them
  ([check_release_docs.py](scripts/check_release_docs.py)).
- Never merge a pull request. Open it, stack the work that depends on it on top
  ([stacks](docs/agents/stacks.md)), and leave every merge to the owner.
- Give each pull request one change and a Conventional Commits title
  ([check_pr_title.py](scripts/check_pr_title.py)).
- Author commits as the user. When an agent made a commit, end its message with only
  a `Claude-Session:` line, and no `Co-Authored-By` trailer that names an AI or agent, even
  if the harness asks for one. The `commit-msg` hook that
  [dev-env.sh](scripts/dev-env.sh) installs rejects it, and CI runs the same
  [check](scripts/check_commit_authors.py).

## Before you finish

CI is the source of truth ([ci.yml](.github/workflows/ci.yml)). In each new
checkout or worktree, run [dev-env.sh](scripts/dev-env.sh) once. It creates
`.venv` in that worktree and runs [doctor.py](scripts/doctor.py), which fails if
`ubiq` imports from another one; a shared venv tests whichever worktree installed last. Then run the tools from
`.venv/bin`, because an activated venv does not carry over between agent shell
calls. Run [finish_checks.py](scripts/finish_checks.py) to run the commands below in order. It prints
one status line per command and the output of a command that fails, and exits 1 if any failed.
It lints the Markdown files that differ from `origin/main`; pass `--base REF` to compare with
another ref, such as the stack layer below. It runs these commands:

```sh
.venv/bin/ruff check src tests scripts .codex/hooks vulture_whitelist.py && .venv/bin/python -m mypy
.venv/bin/vulture
.venv/bin/python scripts/module_map.py --check
.venv/bin/python scripts/group_checks.py --check
.venv/bin/python -m pytest -n auto --dist worksteal
.venv/bin/ubiq check
.venv/bin/ubiq maps
.venv/bin/pre-commit run markdownlint-cli2 --files <paths>
```

The `quality` job also runs actionlint on the workflows; run it too when you
change one. `pyproject.toml` sets the test path and turns an unregistered
marker into an error, so the bare `pytest` command matches CI, which splits the
suite with `-m 'not repo'` and `-m repo`.

CI runs [cited_checks_fail_on_base.py](scripts/cited_checks_fail_on_base.py) and
[cited_test_edits.py](scripts/cited_test_edits.py) against `HEAD^1`, the pull request's
base. Locally, pass the base branch instead: `origin/main`, or the head branch of the
stack layer below ([stacks](docs/agents/stacks.md)).

Pass the Markdown files you changed as `<paths>`. To lint every Markdown file,
as CI does, use `--all-files` instead of `--files <paths>`. Don't lint with
npx: pre-commit pins the version, installs it once, and serializes parallel
runs.

The Codex and Claude Code edit hooks run the same pinned pre-commit hook on each
Markdown file you change ([hook script](.codex/hooks/markdownlint.sh)). Without
`.venv/bin/pre-commit` they skip linting and say to run `scripts/dev-env.sh`.
