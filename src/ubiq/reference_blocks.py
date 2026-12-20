"""Reference lists that the code already knows (W021): the subcommands, the feature records, and the diagnostic codes.

A document keeps a generated list between markers, as the record maps and the decision list
do, and `ubiq maps` writes it with them:

    <!-- ubiq:reference view=commands -->
    | Command | Group | What it does |
    | --- | --- | --- |
    <!-- /ubiq:reference -->

`view=commands` lists every subcommand of `ubiq.cli.parser()` with its help text, under its group
and in the order of the command catalog (`ubiq.commands`), as `ubiq --help` prints them.
`view=features` links every feature record in `ubiq/features/` with its summary.
`view=diagnostics` lists every code of `ubiq.codes` with its name, default severity, and meaning.
A new subcommand, feature record, or code makes `ubiq check` report W021 until `ubiq maps --write`
rewrites the block.
"""
from __future__ import annotations

import argparse
import functools
import os
from collections.abc import Callable, Iterable
from pathlib import Path

from .base import Diagnostic
from .blocks import Block, Marker, replace
from .codes import table_rows
from .index import Index
from .plan import BUNDLED, command_groups, load_features

VIEWS = ("commands", "features", "diagnostics")


def _view(attrs: dict[str, str]) -> str:
    return "" if attrs.get("view") in VIEWS else f"view must be one of {', '.join(VIEWS)}"


REFERENCE = Marker("reference", "W021", "reference block", ("view",), required=("view",), validate=_view)


def _commands(index: Index) -> list[str]:
    from .cli import parser  # cli imports this module for `ubiq maps`  # noqa: PLC0415 - cli imports this module for `ubiq maps`
    actions = [a for a in parser()._actions if isinstance(a, argparse._SubParsersAction)]
    helps = {choice.dest: choice.help for choice in actions[0]._choices_actions}
    rows = ["| Command | Group | What it does |", "| --- | --- | --- |"]
    rows.extend(f"| `ubiq {command.name}` | {group.heading} | {helps[command.name]} |"
                for group in command_groups(index) for command in group.commands)
    return rows


def _features(document: Path, index: Index) -> list[str]:
    rows = ["| Feature | Summary |", "| --- | --- |"]
    for feature in load_features(index=index):
        target = Path(os.path.relpath(BUNDLED / f"{feature.name}.md", document.parent)).as_posix()
        rows.append(f"| [{feature.name}]({target}) | {feature.summary} |")
    return rows


def generate(view: str, document: Path, index: Index) -> list[str]:
    """The lines a `view` block holds in `document`; the feature records are read through `index`."""
    if view == "diagnostics":
        return table_rows()
    return _commands(index) if view == "commands" else _features(document, index)


def check(docs: Iterable[Path], index: Index) -> list[Diagnostic]:
    """W021 for each reference block in `docs` that cannot be read or differs from its view."""
    out: list[Diagnostic] = []
    for path in docs:
        def stale(block: Block, path: Path = path) -> tuple[str, int] | None:
            if block.body == generate(block.attrs["view"], path, index):
                return None
            message = f"reference block view={block.attrs['view']} is out of date; run `ubiq maps --write`"
            return message, block.line
        out.extend(REFERENCE.check([path], stale, index))
    return out


def rewrite(text: str, path: Path, index: Index) -> str:
    """`text`, the file at `path`, with every readable reference block rewritten."""
    for block in reversed(REFERENCE.parse(text)):
        if not block.problem:
            text = replace(text, block, generate(block.attrs["view"], path, index))
    return text


def generated(docs: Iterable[Path], index: Index) -> list[tuple[Path, Callable[[str], str]]]:
    """Each document among `docs` that holds a reference block, and how `ubiq maps` rewrites it."""
    paths = dict.fromkeys(path for path, _ in REFERENCE.find(docs, index))
    return [(path, functools.partial(rewrite, path=path, index=index)) for path in paths]
