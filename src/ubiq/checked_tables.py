"""Check the record facts asserted by opt-in, author-written Markdown tables (W023).

A document marks a table it wants checked:

    <!-- ubiq:check record=Feature fields="Status=status" edges="Requires=requires" -->
    | Feature | Status | Requires |
    | --- | --- | --- |
    | [login](features/login.md) | shipped | [sessions](features/sessions.md) |
    <!-- /ubiq:check -->

Each row is a claim about the record that its `record` column names. A `fields` column holds
that record's frontmatter value, and an `edges` column names records that an edge of that kind
leads to from it. `complete=true` also requires an edge cell to name every such record.
A column that the marker does not map is free text. `blocks.py` reads the markers, and nothing
here writes a table.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

from .base import Diagnostic
from .blocks import Block, Marker
from .graph import Edge
from .markdown import MD_LINK_RE, local_path
from .records import Glossary, InvalidRecord, Term, shared_fields

if TYPE_CHECKING:
    from .index import Index

_CELL = re.compile(r"(?<!\\)\|")
_DELIMITER = re.compile(r":?-+:?")
_EMPHASIS = re.compile(r"^(\*\*|__|`+|\*|_)(.+)\1$")
Resolve = Callable[[str], Term]


def _mapping(raw: str) -> Iterator[tuple[str, str]]:
    """The `Header=name` pairs of a `fields` or `edges` attribute; ValueError for another item."""
    for item in filter(None, (part.strip() for part in raw.split(","))):
        header, sep, name = (part.strip() for part in item.partition("="))
        if not (header and sep and name):
            raise ValueError(item)
        yield header, name


def _validate(attrs: dict[str, str]) -> str:
    mapped = [attrs["record"]] if "record" in attrs else []
    for key in ("fields", "edges"):
        try:
            mapped += [header for header, _ in _mapping(attrs.get(key, ""))]
        except ValueError as exc:
            return f"{key} takes Column=name pairs separated by commas, not {str(exc)!r}"
    twice = next((header for header in mapped if mapped.count(header) > 1), None)
    return f"column {twice!r} is mapped twice" if twice else ""


TABLE = Marker("check", "W023", "checked table", ("record", "fields", "edges", "complete"),
               flags=("complete",), required=("record",), validate=_validate)


def _cells(line: str) -> list[str]:
    text = line.strip().removeprefix("|")
    text = text[:-1] if text.endswith("|") and not text.endswith("\\|") else text
    return [cell.strip().replace("\\|", "|") for cell in _CELL.split(text)]


def _plain(text: str) -> str:
    """Cell text without the code or emphasis marks around it."""
    text = " ".join(text.split())
    while (wrapped := _EMPHASIS.match(text)):
        text = wrapped[2].strip()
    return text


def _value(value: object) -> list[str] | None:
    """A frontmatter value as the texts a cell holds: one for a scalar, one for each list item."""
    def text(item: object) -> str | None:
        if isinstance(item, bool):
            return str(item).lower()
        return None if isinstance(item, dict | list) else " ".join(str(item).split())
    items = [text(item) for item in (value if isinstance(value, list) else [value]) if item is not None]
    return None if None in items else [item for item in items if item]


class _Table:
    def __init__(self, path: Path, resolve: Resolve, glossary: Glossary, lenient: bool,
                 targets: dict[tuple[str, str], set[str]]):
        self.path, self.resolve, self.glossary, self.lenient = path, resolve, glossary, lenient
        self.targets = targets

    def records(self, cell: str) -> list[Term]:
        """The records a cell names: each link by its file, and each other name between commas."""
        found = []
        rest = cell
        for link in MD_LINK_RE.finditer(cell):
            if link["destination"] is None:
                continue
            rest = rest.replace(link[0], ",", 1)
            spec = link["destination"]
            file = local_path(self.path, spec)
            fragment = unquote(urlsplit(spec.strip("<>")).fragment)
            terms = self.glossary.at(file.resolve(), fragment) if file else []
            if len(terms) != 1:
                names = ", ".join(t.qualified for t in terms) or "no record"
                raise LookupError(f"the link to {spec} must name one record ({names})")
            found.append(terms[0])
        return found + [self.resolve(name) for name in map(_plain, rest.split(",")) if name]

    def check(self, block: Block) -> Iterator[tuple[str, int]]:
        """The message and line of each claim in `block` that the records do not support."""
        attrs = block.attrs
        rows = [(line, block.line + 1 + i) for i, line in enumerate(block.body) if line.strip()]
        if (len(rows) < 2 or not all(line.lstrip().startswith("|") for line, _ in rows)
                or not all(_DELIMITER.fullmatch(cell) for cell in _cells(rows[1][0]))):
            yield "expected one table between the markers", block.line
            return
        header = _cells(rows[0][0])
        columns = {"record": [(attrs["record"], "")], "fields": list(_mapping(attrs.get("fields", ""))),
                   "edges": list(_mapping(attrs.get("edges", "")))}
        if (missing := next((h for pairs in columns.values() for h, _ in pairs if h not in header), None)):
            yield f"the table has no column {missing!r}", block.line
            return
        for line, number in rows[2:]:
            cells = _cells(line)
            if len(cells) != len(header):
                yield f"expected {len(header)} cells in this row, found {len(cells)}", number
                continue
            row = dict(zip(header, cells))
            try:
                named = self.records(row[attrs["record"]])
                if len(named) != 1:
                    raise LookupError(f"the {attrs['record']} cell must name one record")
            except LookupError as exc:
                yield str(exc), number
                continue
            yield from ((message, number) for message in self.row(named[0], row, columns, "complete" in attrs))

    def row(self, record: Term, row: dict[str, str], columns: dict[str, list[tuple[str, str]]],
            complete: bool) -> Iterator[str]:
        for header, name in columns["fields"]:
            try:
                raw = shared_fields(record.file, self.glossary.index, self.glossary, self.lenient).get(name)
            except InvalidRecord as exc:
                yield f"cannot read {name} of {record.qualified} ({exc})"
                continue
            value = _value(raw)
            if value is None:
                yield f"{name} of {record.qualified} is not text or a list of text"
                continue
            cell = _plain(MD_LINK_RE.sub(lambda m: m["label"] if m["destination"] else m[0], row[header]))
            written = [_plain(part) for part in cell.split(",")] if isinstance(raw, list) else [cell]
            written = [part for part in written if part]
            if sorted(written) != sorted(value):
                yield f"{name} of {record.qualified} is {', '.join(value)!r}, not {cell!r}"
        for header, kind in columns["edges"]:
            recorded = self.targets.get((record.qualified, kind), set())
            try:
                shown = {target.qualified for target in self.records(row[header])}
            except LookupError as exc:
                yield str(exc)
                continue
            for target in sorted(shown - recorded):
                yield f"no {kind} edge from {record.qualified} to {target}"
            for target in sorted(recorded - shown) if complete else ():
                yield f"missing {kind} edge from {record.qualified} to {target}"


def check(docs: list[Path], resolve: Resolve, glossary: Glossary, edges: list[Edge],
          index: Index, lenient: bool = False) -> list[Diagnostic]:
    """W023 for each marked table in `docs` that cannot be read, and for each row that
    disagrees with the records; the documents are read through `index`."""
    # A column names an edge kind or the frontmatter field that declares it, as `ubiq graph --kind` does.
    targets: dict[tuple[str, str], set[str]] = defaultdict(set)
    for edge in edges:
        for kind in {edge.kind, edge.name or edge.kind}:
            targets[edge.source.qualified, kind].add(edge.target.qualified)
    diagnostics = []
    for path, block in TABLE.find(docs, index):
        found = [(block.problem, block.line)] if block.problem else _Table(
            path, resolve, glossary, lenient, targets).check(block)
        diagnostics += [Diagnostic(TABLE.code, f"{TABLE.label}: {message}", path, line) for message, line in found]
    return diagnostics
