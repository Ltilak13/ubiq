# Rattle crate for the inventory module

This is a throwaway research prototype. It is a Rattle crate, written by hand,
that an emitter could write from the
[inventory record](../markdown-compiler/inventory.md) of the
[Markdown compiler prototype](../markdown-compiler/README.md). It asks one
question before anyone decides to add Rattle as a target: how does a ubiq
module record map to a Rattle crate?

**Nobody compiled, built, or checked anything in this folder.** No `rattle`,
`antt`, or Bazel command ran on it, and the folder is not in a Bazel module. The
syntax comes from Rattle's documentation and examples, and it can be wrong. The
proofs are holes, so a build would stop at the first one even if the syntax were
right. Read the crate as a design sketch, not as a program.

The Rattle sources are at commit
[`3237c14`](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56).
Paths below are relative to that tree.

## Files

| File | Role |
| --- | --- |
| [src/lib.rt](src/lib.rt) | Types, functions with contracts, `#![total]`, and the scenarios as `#[test]` functions |
| [specs/Lib.antt](specs/Lib.antt) | The words that contracts can name as `specs.NAME` |
| [specs/Text.antt](specs/Text.antt) | `same`: equality of two texts as a `Bool` |
| [specs/Words.antt](specs/Words.antt) | The glossary terms of the record that the contracts use, and the stock's invariants |
| [specs/Actions.antt](specs/Actions.antt) | A twin for each action: a pure function that follows the steps of its procedure |
| [proofs/Lib.antt](proofs/Lib.antt) | The default tactic, and the goals that it is likely to leave |
| [proofs/Rules.antt](proofs/Rules.antt) | Six lemmas that rules 4 and 5 need. Each body is a `?` hole. |
| [proofs/Invariants.antt](proofs/Invariants.antt) | The three loop invariants. Each is a `?` hole, with the fact that it has to state. |
| [BUILD.bazel](BUILD.bazel) | A `rattle_library` rule and a `rattle_test` rule |

## Mapping

Each row is one part of `inventory.md`. The rules are numbered in the order of
the record's Rules section.

| Part of inventory.md | Rattle construct | Where |
| --- | --- | --- |
| `state: stock` | The actions are methods of `impl Stock` that take `&mut self`. The queries take `&self`. | `src/lib.rt` |
| type `item` | `struct Item { text: String }` | `src/lib.rt` |
| field limit `item`: `minLength: 1` | Ghost field `not_empty: { 0 < length text }`, and a `requires` on `Item::new` | `src/lib.rt` |
| type `count` | `pub type Count = u32` | `src/lib.rt` |
| field limit `count`: `minimum: 0` | An unsigned type. No clause. | `src/lib.rt` |
| type `quantity` | `struct Quantity { units: u32 }` | `src/lib.rt` |
| field limit `quantity`: `minimum: 1` | Ghost field `not_zero: { 0 < units }`, and a `requires` on `Quantity::new` | `src/lib.rt` |
| type `label` | `struct Label { text: String }` | `src/lib.rt` |
| field limit `label`: `minLength: 1` | Ghost field `not_empty`, and a `requires` on `Label::new` | `src/lib.rt` |
| type `status` | `enum Status { Active, Released }` | `src/lib.rt` |
| type `allocation` | `struct Allocation { item: Item, quantity: Quantity }` | `src/lib.rt` |
| type `reservation` | `struct Reservation { allocation: Allocation, label: Label, status: Status }`. Rattle has no inheritance, so `extends: allocation` is a field. | `src/lib.rt` |
| type `stock` | `struct Stock` with two `Vec` fields and three ghost fields | `src/lib.rt` |
| field `available units` (an object from item to count) | `Vec<Entry>`, with `struct Entry { item: Item, units: Count }`, and ghost field `items_unique` for the object's unique keys | `src/lib.rt`, `specs/Words.antt` |
| field `reservations` (an array) | `Vec<Reservation>` | `src/lib.rt` |
| `required` fields | Every struct field is required. Nothing uses `Option`. | `src/lib.rt` |
| Each `means` | A doc comment on the type. Nothing checks it. | `src/lib.rt` |
| error `unknown item` | `Failure::UnknownItem` | `src/lib.rt` |
| error `unknown reservation` | `Failure::UnknownReservation` | `src/lib.rt` |
| error `duplicate reservation` | `Failure::DuplicateReservation` | `src/lib.rt` |
| error `insufficient stock` | `Failure::InsufficientStock` | `src/lib.rt` |
| A function's `errors` list | No clause of its own. The `follows` clause ties the result to the twin, and the twin returns only those errors. | `src/lib.rt`, `specs/Actions.antt` |
| function `supply` | `Stock::supply(&mut self, units: Count, item: Item)`. An `ensures` ties it to the twin `specs.supply`. A `requires` keeps the totals in a `u32`. | `src/lib.rt`, `specs/Actions.antt` |
| function `reserve` | `Stock::reserve(..) -> Result<(), Failure>`, with the clauses `follows`, `keeps`, and `totals` | `src/lib.rt`, `specs/Actions.antt` |
| function `release` | `Stock::release(&mut self, label: &Label) -> Result<(), Failure>`, with the clauses `follows`, `keeps`, `again`, and `totals` | `src/lib.rt`, `specs/Actions.antt` |
| function `available units` | `Stock::available_units(&self, item: &Item) -> Count`, with `ensures { result ≡ specs.units_of .. }` | `src/lib.rt`, `specs/Words.antt` |
| function `total units` | `Stock::total_units(&self, item: &Item) -> Count`, with `ensures { result ≡ specs.total_of .. }` | `src/lib.rt`, `specs/Words.antt` |
| function `reservation count` | `Stock::reservation_count(&self) -> usize`, with `ensures { result ≡ length .. }` | `src/lib.rt` |
| A function's `phrase` | A doc comment. Nothing in Rattle reads it. | `src/lib.rt` |
| A procedure step | A comment and the code that does the step, and one line of the twin with a `-- step N` comment | `src/lib.rt`, `specs/Actions.antt` |
| Phrases such as "the item is in the stock" | The private methods `item_index` and `label_index`, and the spec words `has_item`, `item_index`, `has_label`, and `label_index` | `src/lib.rt`, `specs/Words.antt` |
| instance `opening stock` | `Stock::opening_stock()`, with `ensures { specs.state result ≡ specs.opening }` | `src/lib.rt`, `specs/Actions.antt` |
| rule: The available units of an item are never negative. | The type `u32`. No clause. | `src/lib.rt` |
| rule: The quantity of a reservation is never zero. | The ghost field `not_zero` of `Quantity`: a type invariant | `src/lib.rt` |
| rule: When an action fails, the stock does not change. | `ensures keeps { (error : types.Failure) → result ≡ Err error → self.new ≡ self.old }` on `reserve` and `release` | `src/lib.rt` |
| rule: When you release the same label again, the stock does not change. | `ensures again` on `release`: the twin, applied to the new stock, gives the new stock. Its proof needs the lemma `find-mark`. | `src/lib.rt`, `proofs/Rules.antt` |
| rule: When you reserve or release, the total units of each item do not change. | `ensures totals` on `reserve` and `release`, with `specs.SameTotals`. Its proof needs four lemmas. | `src/lib.rt`, `specs/Words.antt`, `proofs/Rules.antt` |
| Scenario: Reserve and release | `#[test] fn reserve_and_release` | `src/lib.rt` |
| Scenario: Release the same label again | `#[test] fn release_the_same_label_again` | `src/lib.rt` |
| Scenario: Reject a quantity above the available units | `#[test] fn reject_a_quantity_above_the_available_units` | `src/lib.rt` |
| Scenario: Reject an unknown item | `#[test] fn reject_an_unknown_item` | `src/lib.rt` |
| Scenario: Reject a duplicate label | `#[test] fn reject_a_duplicate_label` | `src/lib.rt` |
| Scenario: Reject an unknown reservation | `#[test] fn reject_an_unknown_reservation` | `src/lib.rt` |
| A scenario step | A comment with the step's text, then a call or an `assert!` | `src/lib.rt` |
| `Given the opening stock`, or no instance | `Stock::opening_stock()`, or `Stock::empty()`. The record does not declare `empty`, but the Lean output has `Stock.empty` for the same use. | `src/lib.rt` |
| Section Definitions | Nothing. It is the English that the frontmatter is derived from, and the rows above map the frontmatter. | — |
| Section Rationale | Nothing. It is prose. | — |

The names are the record's names in snake case: `available units` becomes
`available_units`, and a scenario title becomes a test name. The Lean output
uses camel case for the same names.

## Rules: a clause or a lemma

A Rattle contract describes one call. Rules that describe one call, or one
value, became clauses or types directly:

- Rule 1 holds by the type `u32`, as it holds by `Nat` in the Lean output.
- Rule 2 is a ghost field: an invariant that code which makes a `Quantity`
  proves, and code which has one assumes.
- Rule 3 is the `keeps` clause. In the Lean output it holds by construction,
  because `Except` returns no new stock. A Rattle action changes its stock in
  place, so the rule is a goal. Each failure returns before the first write, so
  the goal is likely easy.

Rules 4 and 5 relate two stocks. The pattern of
`rattle/examples/exprc/src/lib.rt` lets a contract name a pure twin of the
function. With a twin, both rules became clauses of one call:

- Rule 4 (idempotence) relates two calls. The `again` clause says that the
  twin of `release`, applied to the new stock, gives the new stock. The proof
  needs the lemma `find-mark`: after a release, the first reservation with the
  label is released. Like the Lean proof, it needs no invariant of the stock.
- Rule 5 (conservation) is the `totals` clause. The proof needs
  `units_of-put-same`, `units_of-put-other`, `reserved_of-append`, and
  `reserved_of-mark`.

**Conservation needs no rule about labels here.** The Lean output's `release`
marks every reservation with the label, so its conservation proof needs the
invariant "each label names at most one reservation", which the record does not
state. This crate marks only the reservation that step 1 found, and the twin's
`mark` marks only the first match. Step 4 of the record says "Mark the
reservation as released", which names the one reservation that step 1 found.
So the need for that rule comes from how the Lean emitter lowers step 4, not
from the record.

Two other invariants are not in the record, and the crate needs them:

- `items_known`: each reservation's item has an entry. `release` looks up the
  item of a reservation, and its `None` arm is `unreachable!()`. Under
  `#![total]`, that arm is a goal, and only this invariant proves it.
- `totals_fit`: the total units of each item fit in a `u32`. The `+` in
  `release` and in `total_units` needs it. See the next section.

The third ghost field, `items_unique`, is the meaning of a JSON object's keys.
No proof here uses it, because `units_of` reads the first entry and `put`
writes the first entry. It still adds a goal to each write. An emitter could
leave it out.

Each write to a field of a value with an invariant is a goal for that
invariant. So the order of steps matters. In the record's order, `release`
increases the available units (step 3) while the reservation is still active,
and the total is too large by the quantity until step 4. The crate does step 4
first. An emitter has to know which orders keep an invariant, or the IR has to
say that a procedure's steps are one atomic change.

## Numbers

- **A clause sees `u32` and `usize` as `ℕ`.** In a clause, `-` stops at 0, as
  Lean's `Nat` subtraction does. In code, each `+` and `-` is a goal that it
  does not overflow or go below 0. In `reserve`, step 3 is the guard that proves
  step 4's `-`. This is the "discharge each decrease with its guard" rule of the
  [compiler design](../../markdown-compiler.md#what-still-needs-work).
- **The record's `count` has no largest value, and a `u32` has one.** The IR's
  `Int` with ranges gives `count` the range 0 or more. A Rattle emitter must
  pick a width, and then the `+` in `release` and `total_units` are goals that
  the range cannot prove. `supply` sets the available units of an item but
  keeps its reservations. So `supply` can make the total of an item larger than
  the largest `u32`, and a later `release` would overflow. The crate adds the
  invariant `totals_fit` and a `requires` on `supply`. The record could instead
  declare a `maximum` for `count`, or an error such as "too many units". Either
  way the record must change, or the emitter adds a rule that the record does
  not state. Neither the Lean nor the Python output meets this problem, because
  `Nat` and Python's `int` have no limit.
- **One record type maps to two machine types.** `reservation count` returns a
  `count`, but `Vec::len` returns a `usize`. A cast to `u32` is a goal that the
  length fits, and nothing proves that. So the method returns a `usize`.
- **The width of `usize` depends on the target.** Without
  `#![targets("x86_64-linux")]`, each goal must also hold for a 32-bit `usize`.
  The crate names the target.
- **Text is a list of bytes.** A clause sees a `String` as `List ℕ`. The spec
  word `same` compares two such lists. The proof of `same_text` needs a lemma
  that `String`'s `eq` member is `same`. The library states `eq` only as a ghost
  member of `PartialEq`.

## What a source map needs

Rattle reports an open goal by its function and its goal's name, and a failed
test by its name. A Rattle executable has function names but no line tables.
So a source map from Rattle back to the record can key on names, not on lines:

- Each item to the record line that declares it: a type to its `types` key, a
  variant of `Failure` to its `errors` key, and a method to its `functions` key.
  The Rattle names are fixed: `impl-Stock-` and the method name.
- Each named clause to its rule. The record's rules have no names, so this
  crate named the clauses by hand (`keeps`, `again`, `totals`). An emitter needs
  a stable name for each rule, such as its position or a slug of its text.
- Each ghost field to its field limit or rule.
- Each procedure step to its code and to its line in the twin. The `-- step N`
  comments do this for a reader. A tool needs a map file, in the shape of the
  Markdown compiler's `inventory.symbols.json`.
- Each test to its scenario heading. Outside an unconfined crate, `assert!`
  prints no message, so a failed scenario reports only the test's name. To say
  which step failed, the map needs each `assert!` in order, or each step needs
  its own test.
- Each lemma in `proofs/` to the rule that needs it.

## Patterns copied from Rattle

Rattle is under the Apache License 2.0. No file here is a copy of a Rattle
file. The crate copies short patterns: the layout of a crate, the form of a
rule in `BUILD.bazel`, the first two lines of a proof file, and the line that
sets the default tactic.

- Crate layout, contract syntax, ghost fields, and the default tactic:
  [GUIDE.md](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/GUIDE.md)
  and
  [REFERENCE.md](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/REFERENCE.md).
- How clauses see values, the import block, the rule set, and the
  invariant file:
  [skills/rattle/SKILL.md](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/skills/rattle/SKILL.md).
- A minimal crate and its proof file:
  [tests/programs/separate/a](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/programs/separate/a).
- `specs/Lib.antt` with `pub mod` and `pub from` lines, and a `BUILD.bazel`
  with `deps`:
  [tests/programs/vec/vec](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/programs/vec/vec).
- Twins that a contract names in place of a function:
  [examples/exprc](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/exprc).
- A struct with ghost fields and a spec record:
  [tests/programs/set/tree](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/programs/set/tree).
- Field access in a clause:
  [tests/programs/showing](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/programs/showing).
- A `keeps` clause for a failed call:
  [library/std/src/string/editing.rt](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/library/std/src/string/editing.rt).
- Tests and `rattle_test`:
  [tests/runner/README.md](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/runner/README.md)
  and
  [tests/runner/stack](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/tests/runner/stack).
- AnTT syntax:
  [antt/docs/primer.md](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/antt/docs/primer.md).

## What is likely wrong

These are the guesses that a first build would test:

- Whether `pub type Count = u32;` is allowed.
- Whether a `Copy` struct can have a ghost field.
- Whether a spec builds a struct as `Item.make bytes`, with no argument for its
  ghost field.
- Whether a clause can read `self.now.available` and `result.text`.
- Whether a clause writes the unit result as `Ok tt` in a `Result ⊤ Failure`.
- Whether a ghost field is a goal after each write, which is the reason for the
  order of steps 3 and 4 in `release`.
- Whether `for reservation in &self.reservations` has a contract that a loop
  invariant can use.
- Whether `unreachable!()` in a `#![total]` crate is a goal that the arm is
  dead.
- Whether the answers need the hidden part of `String`.
- The names of the loops and goals in `proofs/`.

## Sources

- [Markdown as source code](../../markdown-compiler.md), the design that this
  prototype tests for one more target.
- [inventory.md](../markdown-compiler/inventory.md) and its
  [Lean output](../markdown-compiler/generated/Inventory.lean).
