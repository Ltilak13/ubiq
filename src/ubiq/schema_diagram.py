"""A Mermaid class diagram, or Markdown field tables, of the repository's bound schemas.

A document keeps one schema's field table between `<!-- ubiq:schema-table schema=LOCATION -->` markers,
and `ubiq maps --write` rewrites it (W021).
"""

from __future__ import annotations

import functools
import json
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

import yaml
from jsonschema.exceptions import SchemaError
from referencing.exceptions import Unresolvable
from referencing.jsonschema import DRAFT202012

from . import xref
from .base import Diagnostic
from .blocks import Block, Marker, replace
from .config import InvalidConfig
from .schemas import bound_schema

if TYPE_CHECKING:
    from .index import Index


def _name(location: str) -> str:
    path, _, fragment = location.partition("#")
    return fragment.rsplit("/", 1)[-1].replace("~1", "/").replace("~0", "~") or Path(path).stem


def _label(value: str) -> str:
    # Encode diagram delimiters and line breaks, keeping distinct JSON property names distinct.
    return quote(value, safe="") if value else '""'


def _labels(locations: list[str]) -> dict[str, str]:
    counts = Counter(_name(location) for location in locations)
    return {loc: _name(loc) if counts[_name(loc)] == 1 else loc for loc in locations}


@contextmanager
def _reading(location: str) -> Iterator[None]:
    try:
        yield
    except (OSError, UnicodeError, ValueError, TypeError, KeyError, IndexError,
            yaml.YAMLError, SchemaError, Unresolvable, RecursionError) as exc:
        raise InvalidConfig(f"schema {location}: {exc}") from exc


def render(index: Index) -> list[str]:
    """Render each distinct schema binding of `index.config`, its top-level fields and declared
    relationships, reading each schema through `index`."""
    cfg = index.config
    locations = sorted({s.schema for s in cfg.schemas})
    labels = _labels(locations)
    fields: dict[str, set[str]] = defaultdict(set)
    namespaces: dict[str, set[str]] = defaultdict(set)
    relations: set[tuple[str, str, str, str]] = set()
    for spec in cfg.schemas:
        patterns = {glob.pattern for glob in spec.files}
        for rule in cfg.glossary:
            if rule.ns and rule.glob.pattern in patterns:
                namespaces[rule.ns].add(spec.schema)
    for location in locations:
        with _reading(location):
            selected, resolver, _ = bound_schema(cfg.root, location, index)
            for steps, node in xref.positions(selected, resolver=resolver):
                if not steps:
                    fields[location].update(node.get("properties", {}))
                if xref.KEY in node:
                    ref = xref.parse(node[xref.KEY])
                    relations.add((location, ref.edge, ref.ns, ref.within))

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


def _required(node: Any, scope, conditional: bool, seen: frozenset, out: dict[str, bool]) -> None:
    """Map each name in a reachable `required` list to whether it is required unconditionally."""
    if not isinstance(node, dict):
        return
    for key in ("$ref", "$dynamicRef"):
        ref = node.get(key)
        if isinstance(ref, str) and ref.startswith("#"):
            link = scope.lookup(ref)
            if id(link.contents) not in seen:
                _required(link.contents, link.resolver, conditional, seen | {id(link.contents)}, out)
    names = node.get("required")
    for name in names if isinstance(names, list) else []:
        if isinstance(name, str):
            out[name] = out.get(name, False) or not conditional
    # `if` only tests the instance; `then`, `else`, `anyOf` and `oneOf` require on some branches.
    for keyword, branch in (("allOf", conditional), ("anyOf", True), ("oneOf", True),
                            ("then", True), ("else", True)):
        subs = node.get(keyword)
        for sub in subs if isinstance(subs, list) else [subs] if isinstance(subs, dict) else []:
            _required(sub, scope.in_subresource(DRAFT202012.create_resource(sub)), branch, seen, out)


def _code(value: Any) -> str:
    text = value if isinstance(value, str) else json.dumps(value)
    fence = "``" if "`" in text else "`"
    pad = " " if fence == "``" else ""
    return f"{fence}{pad}{text}{pad}{fence}"


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def _types(nodes: list[dict], items: list[dict]) -> str:
    names: list[str] = []
    for node in nodes:
        declared = node.get("type")
        for name in declared if isinstance(declared, list) else [declared] if declared else []:
            if name not in names:
                names.append(name)
    inner = _types(items, []) if items else ""
    return " or ".join(f"array of {inner}" if name == "array" and inner else name for name in names)


def _expected(nodes: list[dict]) -> list[str]:
    values: list[str] = []
    for node in nodes:
        if isinstance(node.get("enum"), list):
            values.append("one of " + ", ".join(_code(v) for v in node["enum"]))
        if "const" in node:
            values.append(_code(node["const"]))
        if isinstance(node.get("pattern"), str):
            values.append("pattern " + _code(node["pattern"]))
    return list(dict.fromkeys(values))


def _link(ref: xref.XRef) -> str:
    target = f"{ref.ns}, within {_code(ref.within)}" if ref.within else ref.ns
    return f"{_code(ref.edge)} to {target}"


def _rows(selected: Any, resolver) -> list[list[str]]:
    by_field: dict[str, list[tuple[tuple, dict]]] = defaultdict(list)
    names: set[str] = set()
    for steps, node in xref.positions(selected, resolver=resolver):
        if not steps:
            names.update(node.get("properties") or {})
        elif steps[0][0] == "key":
            by_field[steps[0][1]].append((steps[1:], node))
    required: dict[str, bool] = {}
    _required(selected, resolver, False, frozenset(), required)
    rows = []
    for name in sorted(names):
        found = by_field[name]
        own = [node for rest, node in found if not rest]
        items = [node for rest, node in found if rest == (("items", ""),)]
        description = next((n["description"] for n in own if isinstance(n.get("description"), str)), "")
        links = list(dict.fromkeys(_link(xref.parse(node[xref.KEY]))
                                   for _, node in found if xref.KEY in node))
        rows.append([_code(name), _types(own, items),
                     "yes" if required.get(name) else "conditional" if name in required else "no",
                     "; ".join(_expected(own) + [f"items: {v}" for v in _expected(items)]),
                     description, "; ".join(links)])
    return rows


_COLUMNS = ["Field", "Type", "Required", "Expected values", "Description", "Links to"]


def _row(cells: list[str]) -> str:
    # An empty cell is one space, the compact table style that markdownlint accepts.
    return "|" + "".join(f" {text} |" if text else " |" for text in map(_cell, cells))


def _table(rows: list[list[str]]) -> list[str]:
    if not rows:
        return ["No top-level fields."]
    return [_row(_COLUMNS), _row(["---"] * len(_COLUMNS)), *map(_row, rows)]


def render_tables(index: Index) -> list[str]:
    """Render one Markdown table of top-level fields per distinct schema binding of `index.config`."""
    cfg = index.config
    locations = sorted({s.schema for s in cfg.schemas})
    labels = _labels(locations)
    tables: dict[str, list[str]] = {}
    for location in locations:
        with _reading(location):
            selected, resolver, _ = bound_schema(cfg.root, location, index)
            tables[location] = _table(_rows(selected, resolver))
    lines: list[str] = []
    for location in locations:
        if lines:
            lines.append("")
        lines += [f"## {labels[location]}", "", f"Schema: {_code(location)}", "", *tables[location]]
    return lines


SCHEMA_TABLE = Marker("schema-table", "W021", "schema table", ("schema",), required=("schema",))


def generate_table(location: str, index: Index) -> list[str]:
    """The lines of the field table of the schema bound at `location`, as `ubiq.yaml` writes it.
    Raises LookupError when no binding names it or it cannot be read."""
    cfg = index.config
    if location not in {s.schema for s in cfg.schemas}:
        raise LookupError(f"no bound schema {location}; use a `schema:` location from ubiq.yaml")
    try:
        with _reading(location):
            selected, resolver, _ = bound_schema(cfg.root, location, index)
            return _table(_rows(selected, resolver))
    except InvalidConfig as exc:
        raise LookupError(str(exc)) from exc


def check_tables(docs: Iterable[Path], index: Index) -> list[Diagnostic]:
    """W021 for each schema table block in `docs` that cannot be read or differs from its schema."""
    def stale(block: Block) -> tuple[str, int] | None:
        location = block.attrs["schema"]
        if block.body == generate_table(location, index):
            return None
        return f"schema table {location} is out of date; run `ubiq maps --write`", block.line

    return SCHEMA_TABLE.check(docs, stale, index)


def rewrite_tables(text: str, index: Index) -> str:
    """`text` with every readable schema table block rewritten. Raises ValueError for a block that
    names no readable bound schema."""
    for block in reversed(SCHEMA_TABLE.parse(text)):
        if block.problem:
            continue
        try:
            lines = generate_table(block.attrs["schema"], index)
        except LookupError as exc:
            raise ValueError(f"schema table at line {block.line}: {exc}") from exc
        text = replace(text, block, lines)
    return text


def generated_tables(docs: Iterable[Path], index: Index) -> list[tuple[Path, Callable[[str], str]]]:
    """Each document among `docs` that holds a schema table block, and how `ubiq maps` rewrites it."""
    paths = dict.fromkeys(path for path, _ in SCHEMA_TABLE.find(docs, index))
    return [(path, functools.partial(rewrite_tables, index=index)) for path in paths]
