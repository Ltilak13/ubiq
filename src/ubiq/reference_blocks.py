"""Reference lists that the code already knows (W021): the subcommands and the feature records.

A document keeps a generated list between markers, as `ubiq maps` and `ubiq decisions` do:

    <!-- ubiq:reference view=commands -->
    | Command | What it does |
    | --- | --- |
    <!-- /ubiq:reference -->

`view=commands` lists every subcommand of `ubiq.cli.parser()` with its help text.
`view=features` links every feature record in `ubiq/features/` with its summary. A new
subcommand or feature record makes `ubiq check` report W021 until `ubiq reference --write`
rewrites the block.
"""
from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Iterable
from pathlib import Path

from .base import Diagnostic
from .blocks import Block, Marker, replace
from .index import Index
from .plan import BUNDLED, load_features
from .writes import Change, finish

VIEWS = ("commands", "features")


def _view(attrs: dict[str, str]) -> str:
    return "" if attrs.get("view") in VIEWS else f"view must be one of {', '.join(VIEWS)}"


REFERENCE = Marker("reference", "W021", "reference block", ("view",), required=("view",), validate=_view)


def _commands() -> list[str]:
    from .cli import parser  # cli imports this module for `ubiq reference`
    actions = [a for a in parser()._actions if isinstance(a, argparse._SubParsersAction)]
    rows = ["| Command | What it does |", "| --- | --- |"]
    rows.extend(f"| `ubiq {choice.dest}` | {choice.help} |" for choice in actions[0]._choices_actions)
    return rows


def _features(document: Path, index: Index) -> list[str]:
    rows = ["| Feature | Summary |", "| --- | --- |"]
    for feature in load_features(index=index):
        target = Path(os.path.relpath(BUNDLED / f"{feature.name}.md", document.parent)).as_posix()
        rows.append(f"| [{feature.name}]({target}) | {feature.summary} |")
    return rows


def generate(view: str, document: Path, index: Index) -> list[str]:
    """The lines a `view` block holds in `document`; the feature records are read through `index`."""
    return _commands() if view == "commands" else _features(document, index)


def check(docs: Iterable[Path], index: Index) -> list[Diagnostic]:
    """W021 for each reference block in `docs` that cannot be read or differs from its view."""
    out: list[Diagnostic] = []
    for path in docs:
        def stale(block: Block, path: Path = path) -> tuple[str, int] | None:
            if block.body == generate(block.attrs["view"], path, index):
                return None
            message = f"reference block view={block.attrs['view']} is out of date; run `ubiq reference --write`"
            return message, block.line
        out.extend(REFERENCE.check([path], stale, index))
    return out


def rewrite(text: str, path: Path, index: Index) -> str:
    """`text`, the file at `path`, with every readable reference block rewritten."""
    for block in reversed(REFERENCE.parse(text)):
        if not block.problem:
            text = replace(text, block, generate(block.attrs["view"], path, index))
    return text


def cmd_reference(args) -> int:
    """`ubiq reference`: the diff `--write` would make to the reference blocks, or `--write` them."""
    from .build import build  # build imports this module for the reference-block check
    root = Path(args.root).resolve()
    built = build(root)
    live = [p for p in built.docs if p not in built.historical and p.is_relative_to(root)]
    changes: list[Change] = []
    for path, _ in REFERENCE.find(live, built.index):
        if path not in {c.path for c in changes}:
            text = path.read_text(encoding="utf-8")
            changes.append(Change(path, text, rewrite(text, path, built.index)))
    sys.stdout.flush()
    return finish(changes, root, args.write)
