"""`x-ubiq-ref` with `within`: names that resolve inside the same file.

A plan's steps are keys of its `steps` mapping, not records of their own, so a
step's `requires` cannot resolve through the glossary. An annotation
`{"ns": "plan-step", "edge": "requires", "within": "steps"}` instead requires each
value to be a key of the file's top-level `steps` mapping. A miss is E006 at the
line of the field. These links make no composition edge: the steps are not nodes.

A value `<name>/<key>` names an entry of another file bound to the same schema:
the file whose `name` is `<name>`. A shared step is then defined once, in one plan,
and other plans require it by that qualified name.
"""
from __future__ import annotations

from collections.abc import Mapping
from itertools import groupby
from typing import TYPE_CHECKING

from . import xref
from .check import Diagnostic
from .schemas import schema_files

if TYPE_CHECKING:
    from .index import Index


def within_diagnostics(index: Index) -> list[Diagnostic]:
    """E006 for each `within` value that is not a key of its mapping, in every bound frontmatter file."""
    found: list[Diagnostic] = []
    for _, binding in groupby(schema_files(index, lambda a: bool(a.ref.within)), key=lambda file: id(file.spec)):
        files = list(binding)
        for file in files:
            for annotation in file.annotations:
                ref = annotation.ref
                known = _keys(file.data, ref.within)
                qualified = {f"{other.data['name']}/{key}"
                             for other in files
                             if other is not file and isinstance(other.data.get("name"), str)
                             for key in _keys(other.data, ref.within)}
                for keys, value in xref.values(file.data, annotation.steps):
                    if value.strip() not in known | qualified:
                        found.append(Diagnostic(
                            "E006", f"{ref.edge}: '{value}' names no entry of {ref.within} "
                                    f"(expected a {ref.ns})", file.path, xref.line_of(file.text, keys)))
    return found


def _keys(data: object, within: str) -> set[str]:
    """The keys of the top-level mapping `within` in `data`, or none."""
    names = data.get(within) if isinstance(data, Mapping) else None
    return set(names) if isinstance(names, Mapping) else set()


def step_cycle_diagnostics(index: Index) -> list[Diagnostic]:
    """E014 for each `acyclic` loop among the steps of one plan file.

    Each file is its own graph, so equal step names in different plans never join.
    The message names every step on the loop with its line; the diagnostic sits at
    the first step.
    """
    found: list[Diagnostic] = []
    for file in schema_files(index, lambda a: bool(a.ref.within and a.ref.acyclic)):
        for annotation in file.annotations:
            ref = annotation.ref
            members = file.data.get(ref.within)
            if not isinstance(members, Mapping):
                continue
            edges: dict[str, list[str]] = {}
            for keys, value in xref.values(file.data, annotation.steps):
                # keys are (within, step, ...); a value naming no step is E006, not an edge
                if len(keys) > 1 and value.strip() in members:
                    edges.setdefault(keys[1], []).append(value.strip())
            for loop in xref.find_cycles(edges):
                lines = {n: xref.line_of(file.text, (ref.within, n)) for n in loop}
                names = " -> ".join(f"{n} (line {lines[n]})" for n in loop)
                found.append(Diagnostic("E014", f"{ref.edge} cycle: {names}", file.path, lines[loop[0]]))
    return found
