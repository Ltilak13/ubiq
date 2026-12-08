---
term: cloud stacks
ns: part
---

# Stacks in cloud sessions

Manage stacked pull requests from a Claude Code cloud session through the stack REST
API with `gh api`. GraphQL is blocked there, so `gh stack link`, `submit`, and `view`
fail with 403; `gh stack unstack <stack-number>` uses REST and works.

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
