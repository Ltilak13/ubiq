"""Forward and inverse lookup over `x-ubiq-ref` edges, and `<!-- ubiq:related -->` views (W013).

A relationship is declared once, in the source record's frontmatter. The same resolved edge
answers both questions: a feature's `introduced_in: v0.14.0` is a forward lookup from the
feature, and the inverse lookup from the release lists the feature. The inverse adds no
edge, so cycle detection and `ubiq graph` still see one edge.

A document keeps a generated table between markers:

    <!-- ubiq:related target=v0.14.0 edge=introduced_in -->
    | Record | Declared in |
    | --- | --- |
    | login | features/login.md:4 |
    <!-- /ubiq:related -->

`ubiq check` compares the table with `ubiq related` for the same selection and reports W013
where they differ. `blocks.py` reads the markers.
"""

from __future__ import annotations

import shlex
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import TYPE_CHECKING

from .blocks import Block, Marker
from .check import Diagnostic
from .graph import Edge
from .records import Term

if TYPE_CHECKING:
    from .index import Index

VIEW = Marker("related", "W013", "related view", ("target", "edge", "forward"),
              flags=("forward",), required=("target", "edge"))


def lookup(edges: Iterable[Edge], kind: str, record: Term, forward: bool = False) -> list[Edge]:
    """The edges of `kind` into `record` (the inverse), or out of it when `forward`.

    One edge per related record, whatever paths or aliases name it: the first declaration
    (by file and line) is kept as the declaration location.
    """
    found: dict[int, Edge] = {}
    for edge in sorted((e for e in edges if e.kind == kind), key=lambda e: (str(e.file), e.line)):
        if (edge.source if forward else edge.target) is record:
            found.setdefault(id(edge.target if forward else edge.source), edge)
    return sorted(found.values(), key=lambda e: (e.target if forward else e.source).qualified)


def phrase(kind: str, inverses: dict[str, str]) -> str:
    """What the target calls the relationship: the schema's `inverse`, else `inverse of <edge>`."""
    return inverses.get(kind) or f"inverse of {kind}"


def table(found: list[Edge], root: Path, forward: bool = False) -> list[str]:
    """The Markdown table of a lookup: the related record and where the relationship is declared."""
    rows = ["| Record | Declared in |", "| --- | --- |"]
    for edge in found:
        other = edge.target if forward else edge.source
        try:
            where = edge.file.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            where = edge.file.as_posix()
        rows.append(f"| {other.qualified} | {where}:{edge.line} |")
    return rows


def command(attrs: dict[str, str]) -> str:
    """The `ubiq related` invocation that prints a marker's expected table."""
    parts = ["ubiq related", shlex.quote(attrs["target"]), "--edge", shlex.quote(attrs["edge"])]
    return " ".join(parts + (["--forward"] if "forward" in attrs else []))


def check(docs: list[Path], root: Path,
          select: Callable[[str, str, bool], tuple[Term, list[Edge]]],
          inverses: dict[str, str], index: Index | None = None) -> list[Diagnostic]:
    """W013 for each marked view that is unreadable or differs from the records.
    The documents are read through `index`.

    `select(target, edge, forward)` returns the record and its lookup, or raises LookupError.
    A stale view names the view and every declaration that its source relationships make.
    """
    def stale(block: Block) -> tuple[str, int] | None:
        attrs = block.attrs
        forward = "forward" in attrs
        record, found = select(attrs["target"], attrs["edge"], forward)
        expected = table(found, root, forward)
        body = [s.rstrip() for s in block.body]
        while body and not body[0]:
            body.pop(0)
        while body and not body[-1]:
            body.pop()
        if body == expected:
            return None
        label = attrs["edge"] if forward else phrase(attrs["edge"], inverses)
        changed = sorted(set(body[2:]) ^ set(expected[2:])) or expected[2:]
        declared = ", ".join(f"{c[1].strip()} at {c[2].strip()}"
                             for c in (r.split("|") for r in changed) if len(c) > 2) or "none"
        message = (f"view of '{label}' for {record.qualified} differs from its source "
                   f"relationships (changed: {declared}) — replace it with the output of "
                   f"`{command(attrs)}`")
        return message, block.line

    return VIEW.check(docs, stale, index)
