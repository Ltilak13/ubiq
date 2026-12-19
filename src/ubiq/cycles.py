"""Constraints among records from `x-ubiq-ref`: `acyclic` (E014) and `symmetric` (E009).

A schema property annotated `{"ns": ..., "edge": ..., "acyclic": true}` at the top
of a record (for example a feature's `requires`) makes the edges of that kind among
the records of `ns` a graph that must have no cycle. One annotated `"symmetric": true`
(a feature's `conflicts_with`) must be declared on both records: when `a` names `b`,
`b` names `a`. The checks read the bound frontmatter files, so they need no glossary
beyond resolving names. A nested annotation (a goal criterion's `requires`) has a
source that is not a record of `ns`, so it cannot close a loop or answer an edge.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from . import xref
from .base import Diagnostic
from .kinds import IN_NAMESPACE
from .records import Glossary, normalize
from .scan import Ref
from .schemas import schema_files

if TYPE_CHECKING:
    from .index import Index


def _top_level(annotation: xref.Annotation) -> bool:
    return len(annotation.steps) == 1 and annotation.steps[0][0] == "key"


class _Graphs:
    """Each (ns, edge) graph among top-level records, keyed by normalized record name."""

    def __init__(self, index: Index, glossary: Glossary,
                 select: Callable[[xref.Annotation], bool]) -> None:
        self.edges: dict[tuple[str, str], dict[str, list[str]]] = {}
        self.where: dict[tuple[str, str], dict[str, tuple[Path, int, str]]] = {}
        self.shown: dict[str, str] = {}
        policy = replace(index.config.policies["field"], resolvers=IN_NAMESPACE)
        for file in schema_files(index, lambda a: select(a) and _top_level(a)):
            name = file.data.get("name")
            if not isinstance(name, str) or not name.strip():
                continue
            node = normalize(name)
            self.shown.setdefault(node, name.strip())
            for annotation in file.annotations:
                key = (annotation.ref.ns, annotation.ref.edge)
                field = annotation.steps[0][1]
                line = xref.line_of(file.text, (field,))
                targets = self.edges.setdefault(key, {}).setdefault(node, [])
                for _, raw in xref.values(file.data, annotation.steps):
                    value = raw.strip().strip("'\"")
                    if not value or xref.pr_entry(value) is not None:
                        continue
                    ref = Ref(policy, raw, normalize(value), annotation.ref.ns, file.path, line, target=value)
                    resolved = ref.resolve(glossary)
                    if len(resolved) == 1:
                        targets.append(resolved[0].term)
                    elif not resolved:
                        targets.append(ref.name)
                self.where.setdefault(key, {}).setdefault(node, (file.path, line, field))


def check_cycles(index: Index, glossary: Glossary) -> list[Diagnostic]:
    """E014 for each cycle among records through an `acyclic` edge."""
    graphs = _Graphs(index, glossary, lambda a: a.ref.acyclic)
    diagnostics = []
    for (ns, edge), edges in sorted(graphs.edges.items()):
        for loop in xref.find_cycles(edges):
            path, line, _ = graphs.where[(ns, edge)][loop[0]]
            names = " -> ".join(graphs.shown.get(n, n) for n in loop)
            diagnostics.append(Diagnostic("E014", f"{edge} cycle: {names}", path, line))
    return diagnostics


def check_symmetric(index: Index, glossary: Glossary) -> list[Diagnostic]:
    """E009 for each `symmetric` edge that its target record does not declare back.

    A target that is no record here is E006's to report, so it needs no answer.
    """
    graphs = _Graphs(index, glossary, lambda a: a.ref.symmetric)
    diagnostics = []
    for key, edges in sorted(graphs.edges.items()):
        for node in sorted(edges):
            path, line, field = graphs.where[key][node]
            for target in sorted(set(edges[node])):
                if target == node or target not in edges or node in edges[target]:
                    continue
                name, other = graphs.shown.get(node, node), graphs.shown.get(target, target)
                diagnostics.append(Diagnostic(
                    "E009", f"{field}: {name} names {other}, but {other} does not name {name}; "
                    f"declare {key[1]} on both records", path, line))
    return diagnostics


def check_criterion_cycles(index: Index) -> list[Diagnostic]:
    """E014 for each loop of goal criteria that point at one another through `assessed_in`.

    A criterion names the criterion that assesses it, so a chain of them ends at one that
    owns its evidence. A loop has no end and proves nothing. The report names each criterion
    as `goal/AC` with its file and line, sits at the first one, and follows no loop further.
    """
    edges: dict[str, list[str]] = {}
    where: dict[str, tuple[Path, int]] = {}
    for file in schema_files(index, lambda a: a.ref.edge == "assessed_in"):
        name, criteria = file.data.get("name"), file.data.get("criteria")
        if not isinstance(name, str) or not isinstance(criteria, dict):
            continue
        for ac, criterion in criteria.items():
            target = criterion.get("assessed_in") if isinstance(criterion, dict) else None
            if isinstance(target, dict) and isinstance(target.get("goal"), str) \
                    and isinstance(target.get("criterion"), str):
                node = f"{name}/{ac}"
                edges[node] = [f"{target['goal']}/{target['criterion']}"]
                where[node] = (file.path, xref.line_of(file.text, ("criteria", ac, "assessed_in")))
    found = []
    for loop in xref.find_cycles(edges):
        names = " -> ".join(f"{n} ({where[n][0].name}:{where[n][1]})" if n in where else n for n in loop)
        found.append(Diagnostic("E014", f"assessed_in cycle: {names}", *where[loop[0]]))
    return found
