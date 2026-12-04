---
name: record-owned-phrases
question: 137
closes: false
status: accepted
decided: 2026-12-03
by: Lucas decided
options: [keep literal phrases on each function, a record owns the step phrase of each function]
outcome:
  - Each step phrase is the function's notation, so the phrase lives on the function's symbol record.
  - pytest-bdd still runs the generated `.feature` file.
  - Decision 0003 stays as it is. Contracts are JSON Schema, and the Python signature is a view.
  - This amends the deferred outcome of decision 0002. It does not supersede it, so the other outcomes of 0002 still hold, including the duplicate-phrase check.
---

# Let records own step phrases

Decision 0002 deferred record-owned step phrases until literal phrases proved
too weak. The markdown compiler design treats the phrase as the function's
notation, so the record that declares the function also declares the phrase.
The reasoning and the other departures from recorded decisions are in the
[markdown compiler research](../research/markdown-compiler.md#where-this-departs-from-recorded-decisions).

## What stays

Scenarios still run through pytest-bdd, from the `.feature` file that ubiq generates.
[Decision 0003](0003-symbol-records.md) still holds: contracts are JSON Schema,
and Python signatures are views of them.

## Not decided here

The other two decisions from the first step of the compiler design, the boundary
of interpreted procedures and the intermediate format, are not recorded here. This
record adds no phrase storage and no new checks.
