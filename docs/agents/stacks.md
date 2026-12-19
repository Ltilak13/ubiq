---
term: cloud stacks
ns: part
---

# Stacks in cloud sessions

Manage stacked pull requests from a Claude Code cloud session through the stack REST
API with `gh api`. GraphQL is blocked there, so `gh stack link`, `submit`, and `view`
fail with 403; `gh stack unstack <stack-number>` uses REST and works.

## Stack policy

Each decision has its own linear stack of pull requests: `main <- decision <- first <- top`.

- Independent stacks may be open together. Open a pull request that builds a decision on
  top of that decision's stack: its base is the head branch of the stack's top pull
  request. Start a new stack for a change that no open stack's decision covers.
- Only the top pull request runs CI ([stack-top.yml](../../.github/workflows/stack-top.yml)).
  It contains every layer, so its result is the proof for the stack. When you repair a stack,
  check the top layer only.
- Within a stack, the stack order is the merge order. Merge from the bottom, with merge
  commits: a squash or rebase merge rewrites a layer, and the layers above it then conflict.
- The sync's `stack` check accepts a required record's pull request anywhere below in the
  stack ([stack check](../github-sync.md#stack-check)).
- A decision that the work waits on is the bottom layer, and the layers above it are its
  prototype. The `decision-gate` check marks every layer above it as a prototype, not accepted,
  and passes; it is not a required check. The owner accepts by merging the decision
  ([propose and accept a decision](../decisions/README.md#propose-and-accept-a-decision)).

### Build a stack

Every push of a pull request's head runs CI on the top of its stack, and the workflows
share one API quota. Build a stack so that CI runs on the top alone:

1. Build every layer locally, each branch on the one below, and run the checks in
   [AGENTS.md](../../AGENTS.md#before-you-finish) on each layer.
2. Push all the branches in one atomic push: `git push --atomic origin <layer-1> ... <top>`.
3. Open the pull requests from the top down. Each lower pull request then already has a
   pull request above it when it opens, so the [stack-top](../../.github/workflows/stack-top.yml)
   rule skips its CI.
4. Add the stack: append the new pull requests to the stack, bottom to top
   ([stack REST API](#stack-rest-api)).
5. Add each layer's tracking commit (`branch`, `base`, `pr`, `checks`), run
   `ubiq maps --write`, and push all the layers again in one atomic push.

### Merge a stack

The owner merges. An agent never merges a pull request ([AGENTS.md](../../AGENTS.md)); these
steps are the owner's.

The owner can merge the whole stack in one action. These steps are the same merge, one
pull request at a time.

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

## Merge main into a stack

Merge `main` into the bottom layer, then each layer into the one above it, and push all the
layers in one atomic push. A merge can join two edits of one `checks:` list into a second
entry for a test file or a flow list. After each merge, run
`python scripts/group_checks.py --write` to regroup them, and commit the result
([cited tests](../github-sync.md#cited-tests)).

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
