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
where they differ. Markers inside fenced code blocks are examples, not views to check.
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Callable, Iterable
from pathlib import Path

from .check import Diagnostic
from .graph import Edge
from .records import Term

_OPEN = re.compile(r"^\s*<!--\s*ubiq:related(?P<attrs>(?:\s[^>]*?)?)\s*-->\s*$")
_CLOSE = re.compile(r"^\s*<!--\s*/ubiq:related\s*-->\s*$")
_FENCE = re.compile(r"^\s{0,3}(?P<mark>`{3,}|~{3,})")
_ATTRS = ("target", "edge", "forward")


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


def parse(text: str) -> list[tuple[int, dict[str, str], str, list[str]]]:
    """Each marker outside fenced code: its line, attributes, problem (if any), and body lines."""
    lines = text.splitlines()
    found: list[tuple[int, dict[str, str], str, list[str]]] = []
    fence: str | None = None
    i = 0
    while i < len(lines):
        line = lines[i]
        if fence is not None:
            if (m := _FENCE.match(line)) and m["mark"][0] == fence[0] and len(m["mark"]) >= len(fence):
                fence = None
        elif (m := _FENCE.match(line)):
            fence = m["mark"]
        elif (opening := _OPEN.match(line)):
            attrs, problem = _attrs(opening["attrs"])
            end = next((j for j in range(i + 1, len(lines)) if _CLOSE.match(lines[j])), None)
            stop = next((j for j in range(i + 1, len(lines)) if _OPEN.match(lines[j])), None)
            if end is None or (stop is not None and stop < end):
                found.append((i + 1, attrs, problem or "no closing <!-- /ubiq:related --> marker", []))
            else:
                body = [s.rstrip() for s in lines[i + 1:end]]
                while body and not body[0]:
                    body.pop(0)
                while body and not body[-1]:
                    body.pop()
                found.append((i + 1, attrs, problem, body))
                i = end
        i += 1
    return found


def _attrs(raw: str) -> tuple[dict[str, str], str]:
    attrs: dict[str, str] = {}
    try:
        words = shlex.split(raw)
    except ValueError as exc:
        return attrs, f"unreadable attributes ({exc})"
    for word in words:
        key, sep, value = word.partition("=")
        if not sep or key not in _ATTRS or not value or key in attrs:
            return attrs, f"unknown or repeated attribute {word!r} (use {', '.join(f'{a}=' for a in _ATTRS)})"
        attrs[key] = value
    if attrs.get("forward", "true") != "true":
        return attrs, "forward takes only the value true"
    missing = [k for k in ("target", "edge") if k not in attrs]
    return attrs, f"missing attribute {missing[0]}=" if missing else ""


def check(docs: list[Path], root: Path,
          select: Callable[[str, str, bool], tuple[Term, list[Edge]]],
          inverses: dict[str, str]) -> list[Diagnostic]:
    """W013 for each marked view that is unreadable or differs from the records.

    `select(target, edge, forward)` returns the record and its lookup, or raises LookupError.
    A stale view names the view and every declaration that its source relationships make.
    """
    diags: list[Diagnostic] = []
    for path in docs:
        if path.suffix.lower() not in (".md", ".markdown"):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if "ubiq:related" not in text:
            continue
        for line, attrs, problem, body in parse(text):
            if problem:
                diags.append(Diagnostic("W013", f"related view: {problem}", path, line))
                continue
            forward = "forward" in attrs
            try:
                record, found = select(attrs["target"], attrs["edge"], forward)
            except LookupError as exc:
                diags.append(Diagnostic("W013", f"related view: {exc}", path, line))
                continue
            expected = table(found, root, forward)
            if body != expected:
                label = attrs["edge"] if forward else phrase(attrs["edge"], inverses)
                changed = sorted(set(body[2:]) ^ set(expected[2:])) or expected[2:]
                declared = ", ".join(f"{c[1].strip()} at {c[2].strip()}"
                                     for c in (r.split("|") for r in changed) if len(c) > 2) or "none"
                diags.append(Diagnostic(
                    "W013", f"view of '{label}' for {record.qualified} differs from its source "
                    f"relationships (changed: {declared}) — replace it with the output of "
                    f"`{command(attrs)}`", path, line))
    return diags
