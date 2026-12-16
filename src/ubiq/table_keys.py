"""No two rows of a table that ubiq generates or checks share a key (W028).

A table's key is the column, or the columns, that name what a row is about. Ubiq looks a row
up by it, and a reader scans for it, so two rows with one key are two answers to one question:

    <!-- ubiq:reference view=diagnostics -->
    | Code | Name | Severity | Meaning |
    | --- | --- | --- | --- |
    | `W021` | proposed-goal | warning | ... |
    | `W021` | reference-block | warning | ... |
    <!-- /ubiq:reference -->

The key is the first column unless the table declares another. A generated block declares it in
`KEYS`; a checked table declares it with `key=`, a comma-separated list of its headers:

    <!-- ubiq:check record=Runtime key="Runtime,Version" -->

A table outside any marker is not checked: grouped rows and edge lists repeat their first
column by design, and only a marker says which columns are the key. A block that holds no table,
such as a list, has nothing to check. The block's own check reports a block it cannot read.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from .authored import _read as read_checked
from .base import Diagnostic
from .blocks import Block, Marker, Pair
from .checked_tables import _DELIMITER, _cells

if TYPE_CHECKING:
    from .index import Index

CODE = "W028"

# The generated blocks that may hold a table. A block whose key is not its first column names
# its key headers here.
GENERATED: tuple[Marker | Pair, ...] = (
    *(Marker(name, CODE, "", ()) for name in ("map", "reference", "related", "schema-table", "support-table")),
    Pair("ubiq:adoption"), Pair("ubiq:readme"),
)
KEYS: dict[str, tuple[str, ...]] = {
    "support-table": ("Runtime", "Version"),  # one row per supported version of each runtime
}


def declared(attrs: dict[str, str]) -> tuple[str, ...]:
    """The headers that a checked table's `key=` names, or () when it names none."""
    return tuple(filter(None, (part.strip() for part in attrs.get("key", "").split(","))))


def duplicates(block: Block, key: tuple[str, ...] = ()) -> Iterator[tuple[str, int]]:
    """The message and line of each row of the first table in `block` whose key an earlier row
    already has, and of a key header that the table lacks. `key` names the key headers; () means
    the first column."""
    rows = [(line, block.line + 1 + i) for i, line in enumerate(block.body) if line.strip()]
    start = next((i for i in range(len(rows) - 1) if rows[i][0].lstrip().startswith("|")
                  and all(_DELIMITER.fullmatch(cell) for cell in _cells(rows[i + 1][0]))), None)
    if start is None:
        return
    header = _cells(rows[start][0])
    if (missing := next((h for h in key if h not in header), None)):
        yield f"key column {missing!r} is not a column of the table", block.line
        return
    columns = [header.index(h) for h in key] or [0]
    seen: dict[tuple[str, ...], int] = {}
    for line, number in rows[start + 2:]:
        if not line.lstrip().startswith("|"):
            break
        cells = _cells(line)
        value = tuple(cells[c] if c < len(cells) else "" for c in columns)
        if value in seen:
            shown = ", ".join(f"{header[c]}={v}" for c, v in zip(columns, value, strict=True))
            yield f"table row repeats the key {shown} of line {seen[value]}", number
        else:
            seen[value] = number


def table_blocks(text: str) -> Iterator[tuple[Block, tuple[str, ...]]]:
    """Each block in `text` that may hold a table, with its key headers."""
    for kind, block in read_checked(text):
        if kind == "table" and block.end:
            yield block, declared(block.attrs)
    for marker in GENERATED:
        if marker.name in text:
            for block in marker.parse(text):
                if block.end:
                    yield block, KEYS.get(marker.name, ())


def keyed(docs: Iterable[Path], index: Index) -> set[Path]:
    """The files among `docs` that hold a table whose key ubiq checks, read through `index`."""
    return {path for path, text in _texts(docs, index) if next(table_blocks(text), None)}


def _texts(docs: Iterable[Path], index: Index) -> Iterator[tuple[Path, str]]:
    for path in docs:
        if path.suffix.lower() not in (".md", ".markdown"):
            continue
        text = index.entry(path).text
        if not isinstance(text, Exception) and "ubiq" in text:
            yield path, text


def check(docs: Iterable[Path], index: Index) -> list[Diagnostic]:
    """W028 for each row of a marked table that repeats a key, in `docs` read through `index`."""
    diagnostics = []
    for path, text in _texts(docs, index):
        for block, key in table_blocks(text):
            diagnostics += [Diagnostic(CODE, message, path, line) for message, line in duplicates(block, key)]
    return diagnostics
