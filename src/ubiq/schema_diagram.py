"""A Mermaid class diagram of the repository's bound schemas."""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

import yaml
from jsonschema.exceptions import SchemaError
from referencing.exceptions import Unresolvable

from . import xref
from .config import Config, InvalidConfig
from .schemas import bound_schema


def _name(location: str) -> str:
    path, _, fragment = location.partition("#")
    return fragment.rsplit("/", 1)[-1].replace("~1", "/").replace("~0", "~") or Path(path).stem


def _label(value: str) -> str:
    # Encode diagram delimiters and line breaks, keeping distinct JSON property names distinct.
    return quote(value, safe="") if value else '""'


def render(cfg: Config) -> list[str]:
    """Render each distinct schema binding, its top-level fields and declared relationships."""
    locations = sorted({s.schema for s in cfg.schemas})
    counts = Counter(_name(location) for location in locations)
    labels = {loc: _name(loc) if counts[_name(loc)] == 1 else loc for loc in locations}
    fields: dict[str, set[str]] = defaultdict(set)
    namespaces: dict[str, set[str]] = defaultdict(set)
    relations: set[tuple[str, str, str, str]] = set()
    for spec in cfg.schemas:
        patterns = {glob.pattern for glob in spec.files}
        for rule in cfg.glossary:
            if rule.ns and rule.glob.pattern in patterns:
                namespaces[rule.ns].add(spec.schema)
    for location in locations:
        try:
            selected, resolver, _ = bound_schema(cfg.root, location)
            for steps, node in xref.positions(selected, resolver=resolver):
                if not steps:
                    fields[location].update(node.get("properties", {}))
                if xref.KEY in node:
                    ref = xref.parse(node[xref.KEY])
                    relations.add((location, ref.edge, ref.ns, ref.within))
        except (OSError, UnicodeError, ValueError, TypeError, KeyError, IndexError,
                yaml.YAMLError, SchemaError, Unresolvable, RecursionError) as exc:
            raise InvalidConfig(f"schema {location}: {exc}") from exc

    ids = {loc: f"Type{i}" for i, loc in enumerate(locations, 1)}
    lines = ["classDiagram", "  accTitle: Repository schema types",
             f"  accDescr: {len(locations)} bound schema types and {len(relations)} associations."]
    for location in locations:
        ident = ids[location]
        lines.append(f'  class {ident}["{_label(labels[location])}"]')
        for name in sorted(fields[location]):
            lines.append(f"  {ident} : +{_label(name)}")
    targets: dict[str, str] = {}
    explicitly_bound = set().union(*namespaces.values())
    for ns in sorted({ns for _, _, ns, within in relations if not within}):
        candidates = namespaces.get(ns) or {loc for loc in locations if loc not in explicitly_bound and _name(loc) == ns}
        if len(candidates) == 1:
            targets[ns] = ids[next(iter(candidates))]
        else:
            ident = f"Namespace{len(targets) + 1}"
            lines.append(f'  class {ident}["namespace {_label(ns)}"]')
            targets[ns] = ident
    local: dict[tuple[str, str], str] = {}
    for loc, within in sorted({(loc, within) for loc, _, _, within in relations if within}):
        ident = f"Local{len(local) + 1}"
        local[loc, within] = ident
        lines.append(f'  class {ident}["{_label(labels[loc])}.{_label(within)}"]')
    for source, edge, ns, within in sorted(relations):
        target = local[source, within] if within else targets[ns]
        lines.append(f"  {ids[source]} --> {target} : {edge}")
    return lines
