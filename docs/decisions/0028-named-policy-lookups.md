---
name: named-policy-lookups
question: 113
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-15
by: proposed in a Claude Code session on 2026-12-15, for step policy-lookups-decision of plan no-code-dogfood
built: false
options: [keep the resolver functions and their combinators, name each policy's lookups from a closed set, read the policy table from a record file, let ubiq.yaml name the lookups per project]
outcome:
  - Each reference policy in `src/ubiq/kinds.py` lists the names of its lookups in a `resolvers` tuple, instead of holding a function. The names come from one closed set of five. `file` finds the records of a link's destination, `id` finds a record by its id, `name` finds a record by its term, `bare-id` is `id` for a reference without a namespace, and `id-in-namespace` is `id` among the records of the reference's namespace. A policy tries its names in order, and the first that finds anything wins. An empty tuple resolves nothing.
  - The lookups stay Python. Each is a whole function with a name that reads as a sentence, and the set is closed, so no lookup needs a flag, a condition or any other small language.
  - The `first` and `unqualified` combinators and the lambda for the `link` policy go. The `in_namespace` function of `src/ubiq/schemas.py` becomes the tuple `IN_NAMESPACE`, which the schema check and the cycle check share.
  - The policy table stays a Python literal in `src/ubiq/kinds.py`. It does not move to a record file.
  - The functions `by_file`, `by_id` and `by_name` become private. Outside `kinds.py`, only `schemas.py` imported two of them, to build `in_namespace`, and no test, script, skill or document names them. The set of names is the public surface, as `RESOLVERS` and `Policy.resolvers`.
  - Behavior does not change. Every diagnostic, code and severity stays as it is, and the guarantees of the spec are untouched.
---

# Name each policy's lookups instead of composing functions

A reference policy says how one kind of reference finds its record. Today the policy table
in `src/ubiq/kinds.py` holds a function for that. Most are one of three lookups, and two
combinators compose them: `first(by_name, unqualified(by_id))` for an explicit reference,
`first(by_id, by_name)` for a field, and a lambda that returns nothing for the `link`
policy. The schema check and the cycle check each replace the function of the `field`
policy with `in_namespace`, which `schemas.py` defines.

The [no-code-spec-goal](../goals/no-code-spec-goal.md) wants a change to a policy to be an
edit that a person reads and a check can read, without running code. A table of functions
and combinators is not that: to know what a policy does, a reader follows `first` into a
closure. A table of names is.

## Options

- **Keep the functions.** Nothing changes, and a reader still has to open the combinators.
  The lambda for `link` is an escape hatch that the table does not name.
- **Name each policy's lookups from a closed set.** This is the outcome. A prototype
  replaced the table and left every test green: the suite of 2192 tests passes before and
  after, and so do ruff, mypy, vulture, the module map check, `ubiq check` and
  `ubiq maps`. The table gets shorter and scans as data:

  ```python
  Policy("wiki", "explicit", ("name", "bare-id"), "E002", ...)
  Policy("markdown", "markdown", ("file",), "E002", ...)
  Policy("id", "id", ("id",), "E004", ...)
  Policy("field", "field", ("id", "name"), "E006")
  Policy("link", "link", (), "W007", ...)
  ```

- **Read the policy table from a record file.** See [why the table stays Python](#why-the-table-stays-python).
- **Let `ubiq.yaml` name the lookups per project.** Today a project may change only the
  `severity` and `scans` of a policy. Letting it choose the lookups would let a project
  make a reference resolve against the wrong record or against none, which the spec's
  guarantees do not allow. Nothing asks for it, so this decision does not open it.

## What stays code

The five lookups stay functions. Each does one thing that a name states: finding the
records of a destination file or section, finding by id, finding by term, finding by id
only when the reference has no namespace, and finding by id within the namespace and
leaving the rest to the name lookup. Writing them as data would need a field for "no
namespace" and one for "same namespace", that is, a condition language. The prototype of
the three-field form (`present`, `prefix`, `sort`) for the sync's claims showed where that
ends: a language that a reader must learn, for two lambdas that read better as code. A
closed set of named lookups is not that, because each case is a whole function.

An unknown name would fail with a `KeyError` on first use. The tuple is typed `str`, so
mypy does not catch a misspelling, but every policy is resolved by the tests that cover it.
A check at load time is possible and is not part of this decision.

## Why the table stays Python

Moving the table to a record or to frontmatter would let a schema validate the names as an
enum. It does not pay today, for two reasons.

- **The import cycle.** `src/ubiq/config.py` imports `kinds.py` to read the policies, and
  `config.py` is what loads records. A table kept in a record would be read before the
  loader that reads records exists. Breaking the cycle needs a bootstrap that reads one
  file by hand before the first record, plus a symbol record for each public name the table
  then defines (E010).
- **No reader outside Python.** The `Context` flags, the codes and the severities of the
  table are already data, but only `kinds.py` reads them, and `kind` and `links` need
  Python to interpret in any form. A record file would add a schema, a loader and a
  circular start-up to hold what one literal already holds.

If a project ever may name its own lookups (the last option above), the names should be
validated against a schema enum, and this decision should be revisited then. The names in
the tuple are the form such a record would hold, so the change loses nothing.

## The public names

`by_file`, `by_id` and `by_name` are public today, and nothing documents them. A search of
`src`, `tests`, `scripts`, `docs`, `skills` and the hooks finds one importer outside
`kinds.py`: `schemas.py` imports `by_id` and `by_name` to build `in_namespace`. That
function is replaced by the name `id-in-namespace`, so the import goes. The spec names no
lookup, and `tests/test_kinds.py`, which guards the spec's guarantees, does not call them.
So the three functions become private, with a leading underscore. `RESOLVERS` and
`Policy.resolvers` are the interface, and they are what a later decision would extend.

## What it touches

The change edits `src/ubiq/kinds.py`, which the
[spec guarantees rule](../../.cursor/rules/ubiq-project.mdc) covers. `GUARANTEES` quotes the
spec word for word and the change touches neither, and `tests/test_kinds.py` passes
unchanged. It also edits `src/ubiq/cycles.py`, `src/ubiq/schemas.py`,
`tests/test_module_jobs.py`, which pinned `in_namespace`, and the evidence anchor of
criterion AC3 in the no-code-spec-goal, which cites a literal source line of the table.

## Open points

- **A check at load time.** Validate each name against `RESOLVERS` when the table is built,
  so a misspelling fails at import with a message. Recommendation: do it with the change,
  if it stays a few lines; otherwise leave it.
- **The anchor.** The goal cites `Policy("value", "value", ...)` as a source line. Any
  edit near it breaks the goal's evidence until the anchor is updated. The change updates it.
