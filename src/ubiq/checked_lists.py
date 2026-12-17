"""Check the order that an author-written ordered list claims for records (W025).

A document marks a numbered list whose order it wants checked:

    <!-- ubiq:check as=ordered edge=requires of=login complete=true -->
    1. [sessions](features/sessions.md): the store comes first.
    2. [login](features/login.md)
    <!-- /ubiq:check -->

Each item names one record, by its first link or else its first code or bold text or else its
whole line, and the rest of the line is prose. An item must not come before a record that a path
of `edge` edges leads to from it, so a record follows what it requires. With `of=NAME`, the set
`NAME` and every record that its `edge` paths reach is stated, and `complete=true` requires the
list to name all of them. Records outside that set may appear.

With `within=FIELD`, the items name entries of the mapping that the file's own frontmatter holds
under that field, such as a plan's `steps`, and each entry's `edge` list holds what it requires.
`blocks.py` reads the markers through `authored.py`, and nothing here writes a list.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from .authored import Names, Resolve, Structure, edge_targets, list_items, reachable
from .base import Diagnostic
from .blocks import Block
from .graph import Edge
from .records import Glossary

if TYPE_CHECKING:
    from .index import Index

_ITEM = re.compile(r"^\d{1,9}[.)][ \t]+(\S.*)$")
_BULLET = re.compile(r"^[-*+][ \t]")


def _validate(attrs: dict[str, str]) -> str:
    if "edge" not in attrs:
        return "missing attribute edge="
    if "complete" in attrs and "of" not in attrs and "within" not in attrs:
        return "complete needs of=NAME to say which records the list must name"
    return ""


LIST = Structure("ordered", "W025", "checked list", _validate)


class _List(Names):
    def __init__(self, path: Path, resolve: Resolve, glossary: Glossary, lenient: bool,
                 targets: dict[tuple[str, str], set[str]]):
        super().__init__(path, resolve, glossary, lenient)
        self.targets = targets

    def check(self, block: Block) -> Iterator[tuple[str, int]]:
        """The message and line of each claim in `block` that the records do not support."""
        items = list_items(block, _ITEM, _BULLET)
        if items is None:
            yield "expected one ordered list between the markers", block.line
            return
        kind, within, root = block.attrs["edge"], block.attrs.get("within"), block.attrs.get("of")
        targets, entries = self.targets, None
        if within:
            mapping = self.entries(within)
            if mapping is None:
                yield f"within={within}: {self.path.name} has no mapping {within} in its frontmatter", block.line
                return
            entries = set(mapping)
            targets = {(key, kind): {str(name) for name in (value.get(kind) if isinstance(value, dict) else None) or []}
                       for key, value in mapping.items()}
        listed: list[tuple[int, str, int]] = []  # item number, what it names, its line
        for number, (line, text) in enumerate(items, 1):
            try:
                name = self.item(text, entries)
            except LookupError as exc:
                yield f"item {number}: {exc}", line
                continue
            if (again := next((n for n, other, _ in listed if other == name), None)):
                yield f"item {number}: names {name} again (item {again})", line
                continue
            listed.append((number, name, line))
        for position, (number, name, line) in enumerate(listed):
            later = {other for _, other, _ in listed[position + 1:]}
            for target in sorted(reachable(targets, name, kind) & later):
                yield f"item {number}: {name} has a {kind} path to {target}, which comes later", line
        if "complete" in block.attrs:
            try:
                start = None if root is None else (
                    self.resolve(root).qualified if entries is None else self.item(root, entries))
            except LookupError as exc:
                yield f"of={root}: {exc}", block.line
                return
            wanted = ({start} | reachable(targets, start, kind)) if start else set(entries or ())
            for name in sorted(wanted - {name for _, name, _ in listed}):
                yield f"missing {name}: the list is complete for {root or within}, which {kind} reaches", block.line


def check(docs: list[Path], resolve: Resolve, glossary: Glossary, edges: Sequence[Edge],
          index: Index, lenient: bool = False) -> list[Diagnostic]:
    """W025 for each marked ordered list in `docs` that cannot be read, and for each claim that the
    records do not support; the documents are read through `index`."""
    targets = edge_targets(edges)
    diagnostics = []
    for path, block in LIST.find(docs, index):
        found = [(block.problem, block.line)] if block.problem else sorted(
            _List(path, resolve, glossary, lenient, targets).check(block), key=lambda claim: claim[1])
        diagnostics += [Diagnostic(LIST.code, f"{LIST.label}: {message}", path, line) for message, line in found]
    return diagnostics
