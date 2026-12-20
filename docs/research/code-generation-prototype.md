# Code generation from records

Status: exploration. This document answers the `code-generation-prototype`
step of the [code-records-decisions plan](../plans/done/code-records-decisions.md)
(issue [#142](https://github.com/Ltilak13/ubiq/issues/142), under
[#137](https://github.com/Ltilak13/ubiq/issues/137)). It records no decision,
and it changes no policy. The prototype is the
[code generation example](prototypes/codegen-prototype/README.md).

The [Markdown compiler](markdown-compiler.md) already generates from a record,
with a header, a `--write` mode, and a `--check` mode. This step reuses that
approach and does not repeat its findings, which are about Lean, the grammar,
and arithmetic. The compiler needs pyyaml and jsonschema. This prototype uses
the standard library only, and it reads JSON, not Markdown.

## The question

Build a rough generator for two cases, and answer three questions:

1. Does the generated code read well?
2. How is a stale generated file detected?
3. Should generated files be committed?

The two cases are:

- **Types.** The JSON Schema for a decision record,
  [decision.yaml](../../.ubiq/schemas/decision.yaml), becomes a Python dataclass.
  It refers to [primitives.yaml](../../.ubiq/schemas/primitives.yaml), so the
  generator must resolve cross-file references.
- **A parser.** There is no command record in the repository. The command
  `ubiq decisions` is defined by hand in
  [src/ubiq/cli.py](../../src/ubiq/cli.py#L962-L965). The prototype writes a
  minimal command record for it, generates an argparse function from the record,
  and compares that function with the hand-written parser.

## What was built

| File | Role |
| --- | --- |
| [generate.py](prototypes/codegen-prototype/generate.py) | 282 lines. One script: it reads the inputs, writes `generated/`, or checks it with `--check`. |
| [commands/decisions.json](prototypes/codegen-prototype/commands/decisions.json) | The command record for `ubiq decisions`, 10 lines |
| [generated/decision_record.py](prototypes/codegen-prototype/generated/decision_record.py) | 28 lines. The dataclass. |
| [generated/decisions_command.py](prototypes/codegen-prototype/generated/decisions_command.py) | 21 lines. The parser function. |

Each generated file starts with a header that names its sources and gives
their SHA-256. The output is deterministic: there is no timestamp, and the
fields keep the order of the schema. The generator refuses inputs it does not
support. It raises an error on `oneOf`, `anyOf`, and `allOf`, and on any
command argument key it does not know. It does not guess.

## Commands and results

All commands run from the repository root with Python 3.13.18. The
repository's CI runs on 3.10 to 3.14, but 3.10 was not tried.

Generate, then check:

```text
$ python docs/research/prototypes/codegen-prototype/generate.py
wrote generated/decision_record.py
wrote generated/decisions_command.py
$ python docs/research/prototypes/codegen-prototype/generate.py --check
generate: 2 files up to date
exit 0
```

The schema case produces this (the header is omitted here):

```python
Slug = str  # not checked by the type: pattern "^[a-z0-9]+(-[a-z0-9]+)*$"
NonBlankText = str  # not checked by the type: pattern "\\S"
UniqueTextList = list[NonBlankText]  # not checked by the type: uniqueItems true


@dataclass
class DecisionFrontmatter:
    """A decision record. `question` is the number of the issue ..."""

    # additionalProperties is false in the schema: the type does not reject extra keys.
    name: Slug
    question: int  # not checked by the type: minimum 1
    status: Literal["proposed", "accepted", "superseded"]
    decided: str  # not checked by the type: pattern "^\\d{4}-\\d{2}-\\d{2}$"
    by: NonBlankText
    options: UniqueTextList  # not checked by the type: minItems 1
    outcome: list[NonBlankText]  # not checked by the type: minItems 1
    closes: bool | None = None
    supersedes: Slug | None = None  # not checked by the type: x-ubiq-ref {...}
```

The command case produces this (the header is omitted here):

```python
def add_decisions_command(
    sub: argparse._SubParsersAction[argparse.ArgumentParser],
    handler: Callable[[argparse.Namespace], int],
) -> argparse.ArgumentParser:
    """`ubiq decisions`: print or write the generated list of decision records"""
    parser = sub.add_parser("decisions", help="print or write the generated list of decision records")
    parser.add_argument("--root", default=".")
    parser.add_argument("--write", action="store_true", help="rewrite the block in the decisions README")
    parser.set_defaults(fn=handler)
    return parser
```

Type check, with the strictest mode:

```text
$ python -m mypy --strict docs/research/prototypes/codegen-prototype/generated/
Success: no issues found in 2 source files
```

Lint, for the example folder:

```text
$ ruff check docs/research/prototypes/codegen-prototype
All checks passed!
```

The generated parser compared with the hand-written one. The script built both
parsers in one process, with its own handler functions, and compared the help
text and the parsed namespaces. It is not committed, so it is shown in full:

```python
a = argparse.ArgumentParser(prog="ubiq"); sub = a.add_subparsers(dest="cmd", required=True)
gen.add_decisions_command(sub, f)
b = argparse.ArgumentParser(prog="ubiq"); sub2 = b.add_subparsers(dest="cmd", required=True)
p = sub2.add_parser("decisions", help="print or write the generated list of decision records")
p.add_argument("--root", default="."); p.add_argument("--write", action="store_true", help="rewrite the block in the decisions README"); p.set_defaults(fn=f)
# compare a.format_help() with b.format_help(), and parse each argv in both
```

```text
top help equal: True | subcommand help equal: True
[]                          same ('exit', 2)
['decisions']               same {'cmd': 'decisions', 'root': '.', 'write': False}
['decisions', '--write']    same {'cmd': 'decisions', 'root': '.', 'write': True}
['decisions', '--root', 'x', '--write'] same {'cmd': 'decisions', 'root': 'x', 'write': True}
['decisions', '--bogus']    same ('exit', 2)
```

The installed `ubiq` shows the same usage line for the hand-written parser:

```text
$ ubiq decisions --help
usage: ubiq decisions [-h] [--root ROOT] [--write]
```

Loading the generated dataclass with the real records:

```text
constructed 8 failed 0
invalid accepted at runtime: bogus 0 ' '
```

The first line builds `DecisionFrontmatter` from the frontmatter of all eight
files in `docs/decisions/0*.md`. The second builds one invalid record: a status
that is not in the enum, a question of 0, a blank `by`, and a name that is not
a slug. Python accepts it.

## 1. Does the generated code read well?

**The dataclass reads well.** Field names, types, and order are the schema's. A
reader can see the enum as a `Literal`, and optional fields as `| None = None`.
The constraints that the type cannot state stay next to the field as a comment,
so a reader can see what the type leaves out. `Slug` and `NonBlankText` keep the
names of the `$defs` entries, so `name: Slug` reads like the schema.

The reading has three costs:

- **The aliases are not types.** `Slug = str` is an alias, so a type checker
  accepts any string where a `Slug` is expected. A `NewType` would make each
  alias a distinct type, at the cost of a constructor call. That was not tried.
- **The constraints are not checked.** The invalid record above shows it. The
  dataclass describes the shape of a decision. It does not validate it. A check
  needs the schema itself, with `jsonschema` or with ubiq's own checks. The
  prototype does not do that.
- **Nested objects are refused.** `decision.yaml` has no nested object, so the
  generator raises an error on one. A class per object would be the next step.
  That was not built.

**The parser reads as well as the hand-written one, and it is longer.** It
matches the hand-written parser in help text and parse results, shown above. The
command record has one command and two arguments, so the generated file is 21
lines against 4 lines in `cli.py`, plus an import. Generation may pay off only
with many commands. That was not measured, because this repository has one.
The signature has one wart: `argparse._SubParsersAction` is a private name, and
the generator copies it into the signature. The standard library has no public
name for that type, so the wart stays.

## 2. How is a stale generated file detected?

Three mechanisms, in order of strength:

1. **Full-text comparison in `--check`.** The check regenerates every file in
   memory and compares it with the file on disk. A hand edit, a changed source,
   and a changed `generate.py` all fail the check. This is what decides.
2. **A source hash in the header.** The header carries the SHA-256 of every
   source file that was read. When a file differs and its recorded hash no
   longer matches the current sources, the check says the sources changed.
   Otherwise it says the text differs from the generator output. The hash does
   not cover `generate.py`. The full-text comparison covers that case.
3. **Orphans and missing files.** The check finds a generated file that no input
   produces any more, and a file that should exist but does not.

The demo ran in a scratch copy, so the checked-in files were not changed:

```text
$ python docs/research/prototypes/codegen-prototype/generate.py --check                  # fresh copy
generate: 2 files up to date                                           exit 0
$ echo '# hand edit' >> generated/decisions_command.py                  # hand edit
stale: generated/decisions_command.py: text differs from the generator output (hand edit or generator change)
generate: run `python docs/research/prototypes/codegen-prototype/generate.py` and commit the result   exit 1
$ rm commands/decisions.json; check                                    # input removed
orphan: generated/decisions_command.py: no input produces it any more  exit 1
$ rm generated/decision_record.py; check                               # file removed, input still gone
missing: generated/decision_record.py
orphan: generated/decisions_command.py: no input produces it any more  exit 1
```

The schema case ran the same way. It added one property to a scratch copy of
`decision.yaml`, then checked, then regenerated, then checked again:

```text
stale: generated/decision_record.py: its sources changed since it was generated
generate: run `python docs/research/prototypes/codegen-prototype/generate.py` and commit the result
exit 1
wrote generated/decision_record.py
wrote generated/decisions_command.py
generate: 2 files up to date
exit 0
```

The first `stale` line is the hash doing its job: the sources changed, so the
message names the cause, not only the symptom.

The check needs someone to run it. The prototype does not wire it into CI or
into `ubiq check`, so a stale file is caught only when someone runs the command.

## 3. Should generated files be committed?

**Yes, for this size of generator. This is a judgment from two small outputs.**
Evidence for it:

- **The diff shows the change.** A schema edit shows in review as a one-line
  change to a field, and as a comment change where a constraint moved. A reviewer
  can read the consequence without running the generator.
- **The check is a gate without the generator.** A checkout that has the
  generated files can use them without running `generate.py`. The check needs
  only the stdlib script. A CI job runs `--check` and fails on drift. That is the
  same arrangement that the [Markdown compiler](markdown-compiler.md) uses for its
  `generated/` directory.
- **The generator has no dependencies.** Nothing needs installing to use the
  committed output.

The costs are real but were not measured here:

- The generated files take space in git, and each change to a source adds a
  diff to the generated files as well.
- Two branches that change the same schema would conflict in the generated file
  as well as in the source. The fix is to regenerate after the merge. Whether
  that is simple enough was not tried.

## What was not tried

- **TypedDict output.** Only dataclasses were generated. A TypedDict would keep
  the dict shape that `json.load` returns, and it would show the constraints the
  same way.
- **CI and `ubiq check`.** The `--check` mode is not run in CI and is not a
  `ubiq check` rule.
- **Validation.** The generated classes are not validated against the schemas
  with `jsonschema`, and the invalid record was not run through the schema.
- **Generated code beyond these two inputs.** The generator reads one of the
  seventeen schemas in `.ubiq/schemas/`. It was not run on the others.
- **Other Python versions.** The code was run on 3.13 only. The generated files
  use `from __future__ import annotations`, but 3.10 was not checked.
- **Merge conflicts.** Two branches that change the same generated file were not
  tried.
- **Replacing the hand-written parser.** The parser in `src/ubiq/cli.py` was not
  changed. The step forbids changes to `src/`, and the comparison above is
  enough to show that the two are equal for this command.

The 23 `W012` warnings from `ubiq check` are in `docs/goals/`, and they existed
before this change. `ubiq check` reports none in the example folder.

## Sources

- [Markdown compiler design](markdown-compiler.md) and its [example](prototypes/markdown-compiler/README.md), the approach this step reuses.
- [Code-records-decisions plan](../plans/done/code-records-decisions.md), the step that this document answers.
- [decision.yaml](../../.ubiq/schemas/decision.yaml) and [primitives.yaml](../../.ubiq/schemas/primitives.yaml), the schema inputs.
- [src/ubiq/cli.py](../../src/ubiq/cli.py#L962-L965), the hand-written `decisions` parser.
