---
term: cloud stacks
ns: part
---

# Stacks in cloud sessions

Manage stacked pull requests from a Claude Code cloud session through the stack REST
API with `gh api`. GraphQL is blocked there, so `gh stack link`, `submit`, and `view`
fail with 403; `gh stack unstack <stack-number>` uses REST and works.

## Stack policy

This repository keeps one linear stack of pull requests: `main <- first <- second <- top`.

- Open each new pull request on top of the open stack: its base is the head branch of the
  top pull request. Start a new stack only for an unrelated change that must merge first.
- Only the top pull request runs CI ([stack-top.yml](../../.github/workflows/stack-top.yml)).
  It contains every layer, so its result is the proof for the stack. When you repair a stack,
  check the top layer only.
- The stack order is the merge order. Merge from the bottom, with merge commits: a squash or
  rebase merge rewrites a layer, and the layers above it then conflict.
- The sync's `stack` check accepts a required record's pull request anywhere below in the
  stack ([stack check](../github-sync.md#stack-check)).
- A decision that the work waits on is the bottom layer, and the `decision-gate` check holds
  every layer above it red until the owner merges it
  ([propose and accept a decision](../decisions/README.md#propose-and-accept-a-decision)).

### Merge a stack

The owner merges. An agent never merges a pull request ([AGENTS.md](../../AGENTS.md)); these
steps are the owner's.

1. Read the stack, bottom to top: `gh api 'repos/{owner}/{repo}/stacks?pull_request=<n>'`.
2. Require passed checks on the top pull request's head:
   `gh api 'repos/{owner}/{repo}/commits/<sha>/check-runs?per_page=100'`.
3. Merge each pull request at its head, from the bottom:
   `gh api -X PUT repos/{owner}/{repo}/pulls/<n>/merge -f merge_method=merge -f sha=<head-sha>`.
4. After each merge, change the next pull request's base to `main` if it is not
   ([retarget a stacked pull request](#retarget-a-stacked-pull-request)). A base left on a
   landed branch is `base-landed` drift.
5. Stop at the first refused merge or conflict, and report what merged and what remains.

## Install gh stack

`gh extension install github/gh-stack` cannot reach the releases API. Build it from source
(Go 1.26 arrives through the toolchain download):

```sh
git clone --depth 1 https://github.com/github/gh-stack
cd gh-stack
GOTOOLCHAIN=auto go build -o gh-stack .
gh extension install .
```

## Stack REST API

```sh
gh api 'repos/{owner}/{repo}/stacks?per_page=100'           # list stacks
gh api 'repos/{owner}/{repo}/stacks?pull_request=<n>'       # the stack holding PR n
gh api repos/{owner}/{repo}/stacks --input - <<<'{"pull_requests":[<bottom>,<...>,<top>]}'
gh api repos/{owner}/{repo}/stacks/<number>/add --input - <<<'{"pull_requests":[<n>,<...>]}'  # append to the top
gh api -X POST repos/{owner}/{repo}/stacks/<number>/unstack # dissolve the stack
```

Create a stack only after each pull request targets the branch of the one below it.

## Retarget a stacked pull request

GitHub locks the base of a pull request inside a stack (`PATCH pulls/<n>` with `base`
returns 422). Change bases in this order:

1. Unstack: `POST stacks/<number>/unstack`.
2. Retarget each base: `gh api -X PATCH repos/{owner}/{repo}/pulls/<n> -f base=<branch>`.
3. Create the stack again, bottom to top.

## Push rewritten layers

Push every layer in one atomic push, each leased to the SHA you rebased from, so a
concurrent change aborts the whole push:

```sh
git push --atomic \
  --force-with-lease=refs/heads/<layer-1>:<old-sha-1> \
  --force-with-lease=refs/heads/<layer-2>:<old-sha-2> \
  origin <layer-1> <layer-2>
```

A merged pull request's head branch is deleted on GitHub, so a lease against it fails.
Push that branch without a lease to recreate it.
