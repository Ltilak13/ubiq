# Markdown compiler prototype

One Markdown record compiles, with no model, into a Gherkin feature, a JSON
Schema bundle, symbol records, a Python model, and a Lean 4 file. The design
and its limits are in [Markdown as source code](../../markdown-compiler.md).

This is a throwaway prototype. Its grammar covers only the sentence patterns
that [inventory.md](inventory.md) uses. It is not part of the ubiq package.

## Files

| File | Role |
| --- | --- |
| [inventory.md](inventory.md) | The source: one module record |
| [english_source.py](english_source.py) | Writes the frontmatter of the record from its English (decision 0008), and once, the English from a hand-written frontmatter (`--adopt`) |
| [compile.py](compile.py) | The prototype compiler |
| [generated/inventory.feature](generated/inventory.feature) | Generated scenarios for a Gherkin runner |
| [generated/inventory.schema.json](generated/inventory.schema.json) | Generated types as JSON Schema 2020-12 |
| [generated/inventory.symbols.json](generated/inventory.symbols.json) | Generated function contracts, in the shape of ubiq symbol records |
| [generated/inventory_model.py](generated/inventory_model.py) | Generated Python model of the procedures |
| [generated/Inventory.lean](generated/Inventory.lean) | Generated Lean 4: types, procedures, rules as theorems, and scenarios as checks |
| [logic_parity.py](logic_parity.py) | Reads the sentences of the parity table of decision 0045, for plan [logic-parity](../../../plans/logic-parity.md) |
| [proofs/](proofs/) | Hand-written Lean proofs. `compile.py` puts each one under the theorem that its rule generates. |
| [interpreter.py](interpreter.py) | A reference interpreter of the IR, and a differential test of Python emitters against it (proposed in decision 0046) |

Do not edit the files in `generated/` or the frontmatter of the record.
`compile.py --write` writes them.

## Edit the English

The English of the record is its only source, as
[decision 0008](../../../decisions/0008-english-source.md) says. The heading gives the module's
name, the first paragraph its summary, and the Definitions section its state, types, errors,
functions, and values. [english_source.py](english_source.py) reads them and writes the
frontmatter, with a comment that names the script. `compile.py` still reads the frontmatter.

```sh
python english_source.py inventory.md --write   # write the frontmatter from the English
python english_source.py inventory.md --check   # fail with C015 when the frontmatter is stale
```

`compile.py` runs the same step first: `--write` rewrites a stale frontmatter, and every other
mode fails on one with C015. A sentence that the script cannot read gets a code that the compiler
already has: C003 for a sentence or table that matches no pattern, C009 for a name that is not
declared, C012 for a missing part, and C016 for a phrase whose slots differ from what the
function takes.

The frontmatter is derived, so a hand edit of it is lost. `--check` fails with C015 and says to
edit the English, and the hook's `--write` replaces the edit with the derived frontmatter, with
no prompt. To adopt a record that has hand-written frontmatter, run the one-shot writer once:

```sh
python english_source.py record.md --adopt   # write the English from the frontmatter
```

`--adopt` writes the heading, the first paragraph, and the Definitions section, and marks the
frontmatter as derived. It refuses a record that has opted in, and the hook never runs it. After
it, the English is the source. The English that it writes for `inventory.md` is the English of
the record, and reads back to the same frontmatter.

A pre-commit hook in [.pre-commit-config.yaml](../../../../.pre-commit-config.yaml) writes the
frontmatter, and the schema binding of [module.yaml](../../../../.ubiq/schemas/module.yaml) in
[ubiq.yaml](../../../../ubiq.yaml) checks it, as it checks other frontmatter.
[test_english_source_prototype.py](../../../../tests/test_english_source_prototype.py) checks that
the frontmatter is current, so CI fails on a stale one. It also checks that the derived
frontmatter equals the hand-written frontmatter that it replaced.

## Run it

Use Python 3.10 or later with `pyyaml`, `jsonschema`, and `gherkin-official`.
From this directory:

```sh
python compile.py inventory.md --check --run
```

The command reports diagnostics, checks that the frontmatter and `generated/` are current, runs the
scenarios on the generated Python model, and checks the rules for every
sequence of up to three actions. The arguments come from the literals in the
record. Use `--depth` to change the length.

To check the Lean file, install Lean 4 with [elan](https://github.com/leanprover/elan)
or from the [Lean releases](https://release.lean-lang.org/), and run:

```sh
lean generated/Inventory.lean
```

Lean 4.36.0 accepts the file. It checks the six scenarios with `native_decide`
and proves the release rule with
[proofs/release_again_keeps_stock.tactics](proofs/release_again_keeps_stock.tactics).
It warns `declaration uses 'sorry'` for the two conservation theorems, which have
no proof yet.

## Check logic parity

[logic_parity.py](logic_parity.py) reads the sentences of the parity table that
[plan logic-parity](../../../plans/logic-parity.md) proposes. Its domain has two reservations and two
items, so it has 1024 models. It reads each sentence into an internal typed tree and evaluates
the tree on a model. It shows no logical notation. Its docstring lists the words it reads.

It refuses a sentence whose scope word order does not fix, with a diagnostic. It writes each
sentence as a Gherkin `Rule:` block with an `@invariant` tag. From this directory:

```sh
python logic_parity.py "Every reservation holds an item."
```

[test_logic_parity_prototype.py](../../../../tests/test_logic_parity_prototype.py) compares
each sentence with a Python predicate on every model. It also shows that "every" and "if …,
then" agree, that the order of two quantifiers changes the meaning, and that "and" and "or"
bind in the order of ACE rule I-4.2.

## Break it

Each command edits a copy of the record and compiles the copy.

```sh
# A release that restores stock twice: a scenario and two rules fail.
sed '/If the reservation is released, stop./d' inventory.md > /tmp/m1.md
python compile.py /tmp/m1.md --run

# The same fault with the repeat-release scenario deleted: every scenario
# passes, and the two rules still fail with a counterexample.
awk '/### Scenario: Release the same label again/{s=1} /### Scenario: Reject a quantity/{s=0} !s' /tmp/m1.md > /tmp/m2.md
python compile.py /tmp/m2.md --run

# No stock guard: a warning, a failed scenario, and a stock with -1 units.
sed '/fail with insufficient stock./d' inventory.md > /tmp/m3.md
python compile.py /tmp/m3.md --run

# The first fault in Lean: the release proof and the repeat-release check fail.
mkdir -p /tmp/m1 && cp -r proofs /tmp/m1/ && cp /tmp/m1.md /tmp/m1/inventory.md
python compile.py /tmp/m1/inventory.md --write && lean /tmp/m1/generated/Inventory.lean

# A weaker type: the rule "never zero" no longer holds by type (C014).
sed 's/A quantity is a whole number that is 1 or more./A quantity is a whole number that is 0 or more./' inventory.md > /tmp/m4.md
python compile.py /tmp/m4.md --write
```

## Run the reference interpreter

[interpreter.py](interpreter.py) runs the procedures from the IR that `compile.py` parses. It
uses no generated code. It defines "decrease" once: a result below the minimum of its type
fails with an out-of-type error. The command compares the interpreter with three Python
emitters on every state that up to three actions reach:

```sh
python interpreter.py inventory.md
```

The generated model, an emitter that checks each decrease, and an emitter whose subtraction
stops at 0, as Lean's `Nat` does, all agree with the interpreter, because the stock guard
makes the fault unreachable. Delete the guard, and the differential test catches two of them:

```sh
sed '/fail with insufficient stock./d' inventory.md > /tmp/m3.md
python interpreter.py /tmp/m3.md
```

The generated model goes to −1 units, and the clamped emitter stops at 0. The interpreter
fails with an out-of-type error, and only the emitter that checks each decrease agrees.
[test_reference_interpreter_prototype.py](../../../../tests/test_reference_interpreter_prototype.py)
runs the same comparisons.

## Check loop measures

[measure_check.py](measure_check.py) is the prototype of
[decision 0048](../../../decisions/0048-measure-check.md). It checks the measure of each
"Repeat while" loop by syntax, with no prover. `compile.py` has no loops, so the checker
reads its own small records: the fixtures in
[tests/fixtures/measure-check](../../../../tests/fixtures/measure-check/). Each fixture
breaks one rule of the decision, and
[test_measure_check_prototype.py](../../../../tests/test_measure_check_prototype.py)
asserts its diagnostic. From the repository root:

```sh
python docs/research/prototypes/markdown-compiler/measure_check.py tests/fixtures/measure-check/*.md
```

## What it trusts

[trusted-base.md](trusted-base.md) lists each part that the compiler trusts and does not
check, and what a bug in each part would let through.

[assumptions.py](assumptions.py) lists what one module assumes, as JSON: the contract of each
`bound` function, each procedure that says "This procedure may not end.", and the depth and
values of the bounded check. It imports `compile.py` and does not change it:

```sh
python assumptions.py inventory.md --depth 3
```

The worked example has no adapter and no procedure that may not end. The
[test fixture](../../../../tests/fixtures/assumption-report/inventory.md) adds one of each.

## What it does not do

- It runs no scenario against a hand-written service. The
  [inventory example](../../../../examples/inventory/README.md) does that with Cucumber.
- It proves one of three theorems. The two conservation theorems need a rule that the record does not state yet: each label names at most one reservation.
- Its arithmetic differs between targets. Lean's `Nat` subtraction stops at 0, and Python's goes below 0.
- It has no English morphology. Step phrases are literal templates, and "a list of reservations"
  finds the type by dropping the last "s".
- The English source covers only the sentences of the Definitions section of
  [inventory.md](inventory.md). The [assumption report fixture](../../../../tests/fixtures/assumption-report/inventory.md)
  keeps a frontmatter that people edit, because the script cannot read a `bound` function's
  contract yet.
