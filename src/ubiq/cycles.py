"""`acyclic` from `x-ubiq-ref`: a cycle among records fails `ubiq check` (E014).

A schema property annotated `{"ns": ..., "edge": ..., "acyclic": true}` at the top
of a record (for example a feature's `requires`) makes the edges of that kind among
the records of `ns` a graph that must have no cycle. The check reads the bound
frontmatter files, so it needs no glossary. A nested annotation (a goal criterion's
`requires`) has a source that is not a record of `ns`, so it cannot close a loop.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from . import xref
from .check import Diagnostic
from .records import Glossary, normalize
from .scan import Ref
from .schemas import _in_namespace, schema_files

if TYPE_CHECKING:
    from .index import Index


def _top_level_acyclic(annotation: xref.Annotation) -> bool:
    return annotation.ref.acyclic and len(annotation.steps) == 1 and annotation.steps[0][0] == "key"


def check_cycles(index: Index, glossary: Glossary) -> list[Diagnostic]:
    """E014 for each cycle among records through an `acyclic` edge."""
    graphs: dict[tuple[str, str], dict[str, list[str]]] = {}
    where: dict[tuple[str, str], dict[str, tuple[Path, int]]] = {}
    shown: dict[str, str] = {}
    policy = replace(index.config.policies["field"], resolve=_in_namespace)
    for file in schema_files(index, _top_level_acyclic):
        name = file.data.get("name")
        if not isinstance(name, str) or not name.strip():
            continue
        node = normalize(name)
        shown.setdefault(node, name.strip())
        for annotation in file.annotations:
            key = (annotation.ref.ns, annotation.ref.edge)
            line = xref.line_of(file.text, annotation.steps[0][1:2])
            targets = graphs.setdefault(key, {}).setdefault(node, [])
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
            where.setdefault(key, {}).setdefault(node, (file.path, line))
    diagnostics = []
    for (ns, edge), edges in sorted(graphs.items()):
        for loop in xref.find_cycles(edges):
            path, line = where[(ns, edge)][loop[0]]
            names = " -> ".join(shown.get(n, n) for n in loop)
            diagnostics.append(Diagnostic("E014", f"{edge} cycle: {names}", path, line))
    return diagnostics
