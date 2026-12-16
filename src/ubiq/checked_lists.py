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
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from .authored import Names, Resolve, Structure, edge_targets, plain, reachable
from .base import Diagnostic
from .blocks import Block
from .graph import Edge
from .markdown import MD_LINK_RE
from .records import Glossary, InvalidRecord, shared_fields

if TYPE_CHECKING:
    from .index import Index

_ITEM = re.compile(r"^ {0,3}\d{1,9}[.)][ \t]+(\S.*)$")
_BULLET = re.compile(r"^ {0,3}[-*+][ \t]")
_NAMED = re.compile(r"`+([^`]+)`+|\*\*([^*]+)\*\*|__([^_]+)__")


def _validate(attrs: dict[str, str]) -> str:
    if "edge" not in attrs:
        return "missing attribute edge="
    if "complete" in attrs and "of" not in attrs and "within" not in attrs:
        return "complete needs of=NAME to say which records the list must name"
    return ""


LIST = Structure("ordered", "W025", "checked list", _validate)


def _items(block: Block) -> list[tuple[int, str]] | None:
    """The line and first-line text of each item between the markers, or None when they hold
    anything but one ordered list: an indented line or a lazy continuation belongs to its item."""
    items: list[tuple[int, str]] = []
    blank = False
    for number, line in enumerate(block.body, block.line + 1):
        if not line.strip():
            blank = True
        elif (match := _ITEM.match(line)):
            items.append((number, match[1].strip()))
            blank = False
        elif not items or _BULLET.match(line) or (blank and not line.startswith("  ")):
            return None
        else:
            blank = False
    return items or None


def _span(text: str) -> tuple[int, str]:
    """The place and text that name an item's record: its first link's destination, code or bold
    text, whichever comes first, or its whole line."""
    link = next((m for m in MD_LINK_RE.finditer(text) if m["destination"] is not None and not m["image"]), None)
    named = _NAMED.search(text)
    if link and (not named or link.start() < named.start()):
        return link.start(), link[0]
    if named:
        return named.start(), plain(named[0])
    return 0, plain(text)


class _List(Names):
    def __init__(self, path: Path, resolve: Resolve, glossary: Glossary, lenient: bool,
                 targets: dict[tuple[str, str], set[str]]):
        super().__init__(path, resolve, glossary)
        self.lenient, self.targets = lenient, targets

    def entries(self, field: str, kind: str) -> dict[tuple[str, str], set[str]] | None:
        """The `kind` edges between the entries of the mapping `field` in this file's frontmatter,
        or None when the file has no such mapping."""
        try:
            mapping = shared_fields(self.path, self.glossary.index, self.glossary, self.lenient).get(field)
        except InvalidRecord:
            return None
        if not isinstance(mapping, dict):
            return None
        return {(key, kind): {str(name) for name in (value.get(kind) if isinstance(value, dict) else None) or []}
                for key, value in mapping.items()}

    def name(self, text: str, entries: set[str] | None) -> str:
        """What an item names: a record's qualified name, or with `entries` the entry it names."""
        _, name = _span(text)
        if entries is None:
            found = self.records(name)
            if len(found) != 1:
                raise LookupError(f"{name!r} must name one record ({', '.join(t.qualified for t in found) or 'no record'})")
            return found[0].qualified
        link = MD_LINK_RE.match(name)
        name = plain(link["label"]) if link else name
        if name not in entries:
            raise LookupError(f"no entry {name!r} to name")
        return name

    def check(self, block: Block) -> Iterator[tuple[str, int]]:
        """The message and line of each claim in `block` that the records do not support."""
        items = _items(block)
        if items is None:
            yield "expected one ordered list between the markers", block.line
            return
        kind, within, root = block.attrs["edge"], block.attrs.get("within"), block.attrs.get("of")
        targets, entries = self.targets, None
        if within:
            local = self.entries(within, kind)
            if local is None:
                yield f"within={within}: {self.path.name} has no mapping {within} in its frontmatter", block.line
                return
            targets, entries = local, {key for key, _ in local}
        listed: list[tuple[int, str, int]] = []  # item number, what it names, its line
        for number, (line, text) in enumerate(items, 1):
            try:
                name = self.name(text, entries)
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
                    self.resolve(root).qualified if entries is None else self.name(root, entries))
            except LookupError as exc:
                yield f"of={root}: {exc}", block.line
                return
            wanted = ({start} | reachable(targets, start, kind)) if start else set(entries or ())
            for name in sorted(wanted - {name for _, name, _ in listed}):
                yield f"missing {name}: the list is complete for {root or within}, which {kind} reaches", block.line


def check(docs: list[Path], resolve: Resolve, glossary: Glossary, edges: list[Edge],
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
