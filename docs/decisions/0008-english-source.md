---
name: english-source
question: 137
closes: false
status: proposed
decided: 2026-12-04
by: Proposed from the 2026-12-03 design review
options: [frontmatter is the source of a module record, the English is the only edited source and the frontmatter is derived from it]
outcome:
  - For a module record, the English is the only source that people and agents edit.
  - Ubiq writes the module's frontmatter from the English as a derived section. A pre-commit hook writes it, and CI checks that it is current.
  - A schema binding still checks the derived frontmatter, as it checks frontmatter today.
  - This amends the module-record part of the fact homes policy. It does not change the policy for other records, and the policy's table and derived-file rules are otherwise unchanged.
---

# Make the English the source for module records

The [fact homes policy](../policies/fact-homes.md) puts values and contracts in
frontmatter that people edit. The compiler design reverses this for a module
record, so that the English is the one place to change a module. The reasoning
is in the [markdown compiler research](../research/markdown-compiler.md#the-record)
and its [departures table](../research/markdown-compiler.md#where-this-departs-from-recorded-decisions).

## What stays

Schema bindings still check the frontmatter. Records that are not modules keep
the fact homes policy as written.

## Not decided here

This record does not decide the grammar that reads the English, the procedures
and rules in it (the `function-forms` and `total-procedures` steps), or how
the derived section is laid out. It is a proposal: the maintainer accepts it at
merge.
