# Code generation prototype

A throwaway generator with two cases, written with the standard library only:

- [.ubiq/schemas/decision.yaml](../../../../.ubiq/schemas/decision.yaml) becomes a
  Python dataclass, with its `$ref`s to
  [primitives.yaml](../../../../.ubiq/schemas/primitives.yaml) resolved.
- [commands/decisions.json](commands/decisions.json), a minimal command record
  for `ubiq decisions`, becomes an argparse subcommand function.

The findings are in [Code generation from records](../../code-generation-prototype.md).
It builds on the [Markdown compiler](../markdown-compiler/README.md), which
generates from a record too, with pyyaml and jsonschema.

## Files

| File | Role |
| --- | --- |
| [generate.py](generate.py) | The generator. Reads the inputs and writes or checks `generated/`. |
| [commands/decisions.json](commands/decisions.json) | A command record, written by hand because the repository has none |
| [generated/decision_record.py](generated/decision_record.py) | Generated dataclass |
| [generated/decisions_command.py](generated/decisions_command.py) | Generated argparse function |

Do not edit `generated/`. Change the input, then run the generator.

## Run it

From the repository root:

```sh
python docs/research/prototypes/codegen-prototype/generate.py           # write generated/
python docs/research/prototypes/codegen-prototype/generate.py --check   # exit 1 if generated/ is stale
```

`--check` prints one line per problem:

```text
stale: generated/decisions_command.py: text differs from the generator output (hand edit or generator change)
stale: generated/decision_record.py: its sources changed since it was generated
orphan: generated/decisions_command.py: no input produces it any more
missing: generated/decision_record.py
```

It regenerates in memory and compares the full text. A changed source, a
hand edit, and a change to `generate.py` all fail it. The header also records
the SHA-256 of the sources, so a stale file shows which inputs changed.

## Break it

Each command works on a copy, so the checked-in files do not change:

```sh
S=$(mktemp -d)
cp -r .ubiq examples "$S"/ && cd "$S"
python docs/research/prototypes/codegen-prototype/generate.py --check       # 0: up to date
echo '# hand edit' >> docs/research/prototypes/codegen-prototype/generated/decisions_command.py
python docs/research/prototypes/codegen-prototype/generate.py --check       # 1: text differs
```

## What it does not do

- It supports only the keywords that `decision.yaml` and `primitives.yaml`
  use: object properties, `required`, `$ref`, `enum`, `string`, `integer`,
  `boolean`, and `array` with `items`. It refuses `oneOf`, `anyOf`, `allOf`,
  and similar keywords, and it refuses any command argument key it does not know.
- It writes dataclasses only. TypedDict output was not tried.
- A dataclass does not check values. The generated type states constraints such
  as `pattern` and `minimum` as comments, not as checks.
- It is not wired into CI or `ubiq check`.
