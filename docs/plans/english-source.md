---
name: english-source
status: active
steps:
  english-source-prototype:
    requires: []
  core-english-source:
    requires: [english-source-prototype]
---

# Plan: English source for module records

[Decision 0008](../decisions/0008-english-source.md) makes the English the only edited source
of a module record: ubiq writes the frontmatter from it, a pre-commit hook writes it, CI checks
that it is current, and a schema binding still checks it. The decision does not choose the
grammar, and the compiler in ubiq core waits for the compiled form of
[decision 0011](../decisions/0011-compiled-form.md). So this plan builds the decision first in
the [markdown compiler prototype](../research/prototypes/markdown-compiler/README.md), on its
one record, and then in ubiq core.

## Steps

- `english-source-prototype`: A script in the prototype writes the frontmatter of
  [inventory.md](../research/prototypes/markdown-compiler/inventory.md) from its heading, its
  first paragraph, and its Definitions section, which stops being a generated view. It adds no
  diagnostic code: a sentence it cannot read is C003, C009, C012, or C016, and a stale
  frontmatter is C015. A pre-commit hook writes the frontmatter, a `repo` test fails CI on a
  stale one, and a schema binding in `ubiq.yaml` checks it. The derived frontmatter equals
  the hand-written one that it replaces. The step advances AC8 of the
  [no-code specs goal](../goals/no-code-spec-goal.md): the derived frontmatter names the command
  that writes it, and pre-commit and CI fail when it is stale. AC8 stays partial, because most
  generated sections in this repository still do not name their command.
- `core-english-source`: Ubiq core writes the frontmatter of a module record from the compiled
  form of decision 0011, and `ubiq check` reports a stale one. The step starts when the
  compiled form exists, and it gets `checks:` in the pull request that starts its work.

