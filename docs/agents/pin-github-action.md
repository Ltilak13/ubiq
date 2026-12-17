---
term: pin an action
ns: part
---

# Pin a new GitHub Action

Every `uses:` line in [the workflows](../../.github/workflows) pins an action to a 40-character commit
SHA, with the version as a trailing comment: `uses: org/action@<sha> # v1.2.3`. A tag can move, a
SHA can't.

1. List the tags: `git ls-remote --tags https://github.com/<org>/<action>`. This works in a cloud
   session. `gh api repos/<org>/<action>/...` may not, because `gh api` can be scoped to the
   session's repositories.
2. A tag that points at an annotated tag object shows twice: the tag object, and the commit as
   `<tag>^{}`. Use the SHA of the peeled `^{}` line when there is one.
3. Pick the highest semver tag, ignoring pre-releases unless you need one.
4. Write the 40-character SHA and the version as a trailing comment: `# v1.14.3`.

If you can't resolve a SHA, stop and report it. Don't replace the action with a hand-rolled script
([AGENTS.md](../../AGENTS.md): a rule that forces a workaround is the defect).
