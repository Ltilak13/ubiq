"""Check the state that an author-written task list claims for records (W026).

A document marks a task list whose boxes it wants checked:

    <!-- ubiq:check as=tasks field=status done="shipped,accepted" -->
    - [x] [sessions](features/sessions.md)
    - [ ] [login](features/login.md)
    <!-- /ubiq:check -->

Each item names one record, as an item of a checked list does, and its box claims that the record
is done. A record is done when its frontmatter `field` holds one of the `done` values, or, without
`done`, when the field is set. A checked box on a record that is not done, and an empty box on one
that is, are reported. With `within=FIELD`, the items name entries of the mapping that the file's
own frontmatter holds under that field, such as a plan's `steps`, and `field` is read from each
entry. `blocks.py` reads the markers through `authored.py`, and nothing here writes a list.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from .authored import Names, Resolve, Structure, list_items, texts
from .base import Diagnostic
from .blocks import Block
from .records import Glossary

if TYPE_CHECKING:
    from .index import Index

_MARKS = r"(?:[-*+]|\d{1,9}[.)])"
_ITEM = re.compile(rf"^{_MARKS}[ \t]+(\S.*)$")
_BOX = re.compile(r"^\[([ xX])\][ \t]+(\S.*)$")


def _validate(attrs: dict[str, str]) -> str:
    if "field" not in attrs:
        return "missing attribute field="
    return "done takes at least one value" if "done" in attrs and not _done(attrs) else ""


def _done(attrs: dict[str, str]) -> list[str]:
    return [value for value in (part.strip() for part in attrs.get("done", "").split(",")) if value]


TASKS = Structure("tasks", "W026", "checked task list", _validate)


class _Tasks(Names):
    def __init__(self, path: Path, resolve: Resolve, glossary: Glossary, lenient: bool):
        super().__init__(path, resolve, glossary, lenient)

    def check(self, block: Block) -> Iterator[tuple[str, int]]:
        """The message and line of each box in `block` that the records do not support."""
        items = list_items(block, _ITEM)
        if items is None:
            yield "expected one task list between the markers", block.line
            return
        field, within, done = block.attrs["field"], block.attrs.get("within"), _done(block.attrs)
        mapping = None
        if within:
            mapping = self.entries(within)
            if mapping is None:
                yield f"within={within}: {self.path.name} has no mapping {within} in its frontmatter", block.line
                return
        for number, (line, text) in enumerate(items, 1):
            if not (box := _BOX.match(text)):
                yield f"item {number}: no checkbox (start the item with [ ] or [x])", line
                continue
            try:
                name = self.item(box[2], None if mapping is None else mapping.keys())
                if mapping is None:
                    raw = self.field(self.records(name)[0], field)
                else:
                    entry = mapping[name]
                    raw = entry.get(field) if isinstance(entry, dict) else None
            except LookupError as exc:
                yield f"item {number}: {exc}", line
                continue
            value = texts(raw)
            if value is None:
                yield f"item {number}: {field} of {name} is not text or a list of text", line
                continue
            finished = any(item in done for item in value) if done else bool(value)
            shown = repr(", ".join(value)) if value else "not set"
            checked = box[1] != " "
            if checked and not finished:
                wanted = f", not {' or '.join(done)}" if done else ""
                yield f"item {number}: checked, but {field} of {name} is {shown}{wanted}", line
            elif finished and not checked:
                yield f"item {number}: not checked, but {field} of {name} is {shown}", line


def check(docs: list[Path], resolve: Resolve, glossary: Glossary, index: Index,
          lenient: bool = False) -> list[Diagnostic]:
    """W026 for each marked task list in `docs` that cannot be read, and for each box that the
    records do not support; the documents are read through `index`."""
    diagnostics = []
    for path, block in TASKS.find(docs, index):
        found = [(block.problem, block.line)] if block.problem else _Tasks(path, resolve, glossary, lenient).check(block)
        diagnostics += [Diagnostic(TASKS.code, f"{TASKS.label}: {message}", path, line) for message, line in found]
    return diagnostics
