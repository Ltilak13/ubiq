"""Check the state that an author-written task list claims for records (W026).

A document marks a task list whose boxes it wants checked:

    <!-- ubiq:check as=tasks field=status done="shipped,accepted" -->
    - [x] [sessions](features/sessions.md)
    - [ ] [login](features/login.md)
    <!-- /ubiq:check -->

Each item names one record, as an item of a checked list does, and its box claims that the record
is done. A record is done when its frontmatter `field` holds one of the `done` values, or, without
`done`, when the field is set. With `done=proved` and no `field`, a record is done when every test
that its `checks:` cites passed in a results file, so only `ubiq check --results FILE` decides
those boxes. A checked box on a record that is not done, and an empty box on one
that is, are reported. With `within=FIELD`, the items name entries of the mapping that the file's
own frontmatter holds under that field, such as a plan's `steps`, and `field` is read from each
entry. `blocks.py` reads the markers through `authored.py`, and nothing here writes a list.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from .authored import Names, Resolve, Structure, list_items, texts
from .base import Diagnostic
from .blocks import Block
from .proof import cited, outcome
from .records import Glossary

if TYPE_CHECKING:
    from .index import Index

_MARKS = r"(?:[-*+]|\d{1,9}[.)])"
_ITEM = re.compile(rf"^{_MARKS}[ \t]+(\S.*)$")
_BOX = re.compile(r"^\[([ xX])\][ \t]+(\S.*)$")


PROVED = "proved"


def _validate(attrs: dict[str, str]) -> str:
    if PROVED in _done(attrs):
        if _done(attrs) != [PROVED]:
            return "done=proved takes no other value"
        return "done=proved reads the cited tests, so it takes no field=" if "field" in attrs else ""
    if "field" not in attrs:
        return "missing attribute field="
    return "done takes at least one value" if "done" in attrs and not _done(attrs) else ""


def _done(attrs: dict[str, str]) -> list[str]:
    return [value for value in (part.strip() for part in attrs.get("done", "").split(",")) if value]


TASKS = Structure("tasks", "W026", "checked task list", _validate)


class _Tasks(Names):
    def __init__(self, path: Path, resolve: Resolve, glossary: Glossary, lenient: bool,
                 results: Mapping[tuple[str, str], str] | None = None):
        super().__init__(path, resolve, glossary, lenient)
        self.results = results

    def check(self, block: Block) -> Iterator[tuple[str, int]]:
        """The message and line of each box in `block` that the records do not support."""
        items = list_items(block, _ITEM)
        if items is None:
            yield "expected one task list between the markers", block.line
            return
        within, done = block.attrs.get("within"), _done(block.attrs)
        proving = done == [PROVED]
        field = "checks" if proving else block.attrs["field"]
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
            if proving:
                yield from self._proved(number, line, name, raw, box[1] != " ")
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


    def _proved(self, number: int, line: int, name: str, raw: object, checked: bool) -> Iterator[tuple[str, int]]:
        """A box of a `done=proved` list against the outcome of the tests that `name` cites. Without
        results nothing decides the box."""
        if self.results is None:
            return
        ids = cited({"checks": raw})
        passed = outcome(self.results, ids) == "passed"
        if checked and not passed:
            why = "cites no tests" if not ids else "has a cited test that did not pass in the results"
            yield f"item {number}: checked, but {name} {why}", line
        elif passed and not checked:
            yield f"item {number}: not checked, but every test that {name} cites passed", line


def check(docs: list[Path], resolve: Resolve, glossary: Glossary, index: Index,
          lenient: bool = False, results: Mapping[tuple[str, str], str] | None = None) -> list[Diagnostic]:
    """W026 for each marked task list in `docs` that cannot be read, and for each box that the
    records do not support; the documents are read through `index`. `results` decides the boxes
    of a `done=proved` list; without it they are not checked."""
    diagnostics = []
    for path, block in TASKS.find(docs, index):
        found = ([(block.problem, block.line)] if block.problem
                 else _Tasks(path, resolve, glossary, lenient, results).check(block))
        diagnostics += [Diagnostic(TASKS.code, f"{TASKS.label}: {message}", path, line) for message, line in found]
    return diagnostics
