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
| [compile.py](compile.py) | The prototype compiler |
| [generated/inventory.feature](generated/inventory.feature) | Generated scenarios for a Gherkin runner |
| [generated/inventory.schema.json](generated/inventory.schema.json) | Generated types as JSON Schema 2020-12 |
| [generated/inventory.symbols.json](generated/inventory.symbols.json) | Generated function contracts, in the shape of ubiq symbol records |
| [generated/inventory_model.py](generated/inventory_model.py) | Generated Python model of the procedures |
| [generated/Inventory.lean](generated/Inventory.lean) | Generated Lean 4: types, procedures, rules as theorems, and scenarios as checks |
| [proofs/](proofs/) | Hand-written Lean proofs. `compile.py` puts each one under the theorem that its rule generates. |

Do not edit the files in `generated/` or the Definitions section of the record.
`compile.py --write` writes them.

## Run it

Use Python 3.10 or later with `pyyaml`, `jsonschema`, and `gherkin-official`.
From this directory:

```sh
python compile.py inventory.md --check --run
```

The command reports diagnostics, checks that `generated/` is current, runs the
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
sed 's/schema: {type: integer, minimum: 1}/schema: {type: integer, minimum: 0}/' inventory.md > /tmp/m4.md
python compile.py /tmp/m4.md
```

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

## What it does not do

- It runs no scenario against a hand-written service. The
  [inventory example](../../../../examples/inventory/README.md) does that with Cucumber.
- It proves one of three theorems. The two conservation theorems need a rule that the record does not state yet: each label names at most one reservation.
- Its arithmetic differs between targets. Lean's `Nat` subtraction stops at 0, and Python's goes below 0.
- It has no English morphology. Step phrases are literal templates.
