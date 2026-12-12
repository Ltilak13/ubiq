"""The `x-ubiq-ref` schema annotation: a relationship declared once, in the schema.

A property annotated `{"x-ubiq-ref": {"ns": "feature", "edge": "requires"}}` holds a
record name (or a list of them) that must resolve to a record in `ns` (E006). The
resolved link is a composition edge named `edge`, so `ubiq graph --kind requires`
selects it. cycles.py enforces `acyclic` (E014) and `symmetric` (E009), and schemas.py
enforces `single` (E009).

This module reads schemas and walks instance data. It does not touch the glossary.
"""
from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from referencing.jsonschema import DRAFT202012

from .config import EDGE_KINDS

KEY = "x-ubiq-ref"
FIELDS = ("ns", "edge", "acyclic", "single", "within", "inverse", "symmetric")
EDGE_RE = re.compile(r"[a-z][a-z0-9_]*(?:-[a-z0-9_]+)*")

# One step from a schema position to a value: an object key, any key that matches
# a `patternProperties` pattern, or each item of an array.
Step = tuple[str, str]  # ("key" | "pattern" | "items", name or pattern)


@dataclass(frozen=True)
class XRef:
    ns: str
    edge: str
    acyclic: bool = False
    single: bool = False
    within: str = ""  # a top-level mapping in the same file whose keys are the valid values
    inverse: str = ""  # how the target names the relationship, e.g. "required by"
    symmetric: bool = False  # the target must name the source back (cycles.py)


@dataclass(frozen=True)
class Annotation:
    steps: tuple[Step, ...]  # where the annotated property sits in the instance
    ref: XRef


def parse(value: Any) -> XRef:
    """Read one annotation, or raise ValueError (TypeError for a wrong type) naming what is wrong."""
    if not isinstance(value, dict):
        raise TypeError(f"{KEY}: expected an object with ns and edge")
    unknown = sorted(set(value) - set(FIELDS))
    if unknown:
        raise ValueError(f"{KEY}: unknown field {', '.join(unknown)}; expected {', '.join(FIELDS)}")
    for name in ("ns", "edge"):
        if not isinstance(value.get(name), str) or not value[name].strip():
            raise ValueError(f"{KEY}.{name}: expected a non-empty string")
    if not EDGE_RE.fullmatch(value["edge"]):
        raise ValueError(f"{KEY}.edge: {value['edge']!r} must be lowercase words joined by - or _")
    if value["edge"] in EDGE_KINDS:
        raise ValueError(f"{KEY}.edge: {value['edge']!r} is a built-in edge kind")
    for name in ("acyclic", "single", "symmetric"):
        if not isinstance(value.get(name, False), bool):
            raise TypeError(f"{KEY}.{name}: expected true or false")
    within = value.get("within", "")
    if not isinstance(within, str) or (within and not within.strip()):
        raise TypeError(f"{KEY}.within: expected the name of a top-level property")
    inverse = value.get("inverse", "")
    if not isinstance(inverse, str) or (inverse and not inverse.strip()):
        raise TypeError(f"{KEY}.inverse: expected the phrase the target uses, such as 'required by'")
    return XRef(value["ns"].strip(), value["edge"], value.get("acyclic", False),
                value.get("single", False), within.strip(), inverse.strip(),
                value.get("symmetric", False))


def pointer(root: Any, ref: str) -> Any:
    node = root
    for part in ref[1:].split("/")[1:] if ref != "#" else []:
        node = node[part.replace("~1", "/").replace("~0", "~")]
    return node


def positions(schema: Any, root: Any = None, *, resolver=None) -> Iterator[tuple[tuple[Step, ...], dict]]:
    """Schema objects and their instance paths, following references and applicators."""
    document = schema if root is None else root

    def walk(node: Any, steps: tuple[Step, ...], active: frozenset, scope):
        if not isinstance(node, dict):
            return
        for key in ("$ref", "$dynamicRef") if scope is not None else ("$ref",):
            ref = node.get(key)
            if isinstance(ref, str) and ref.startswith("#"):
                if scope is not None:
                    link = scope.lookup(ref)
                    if id(link.contents) not in active:
                        yield from walk(link.contents, steps, active | {id(link.contents)}, link.resolver)
                elif ref not in active:
                    try:
                        target = pointer(document, ref)
                    except (KeyError, IndexError, TypeError):
                        continue  # an unresolvable $ref is E008 from the validator
                    yield from walk(target, steps, active | {ref}, None)
        yield steps, node

        def child(sub, path):
            child_scope = scope.in_subresource(DRAFT202012.create_resource(sub)) if scope is not None else None
            yield from walk(sub, path, active, child_scope)

        for keyword in ("allOf", "anyOf", "oneOf"):
            subs = node.get(keyword)
            for sub in subs if isinstance(subs, list) else []:
                yield from child(sub, steps)
        for keyword in ("if", "then", "else"):
            if keyword in node:
                yield from child(node[keyword], steps)
        for name, sub in (node.get("properties") or {}).items():
            yield from child(sub, (*steps, ("key", name)))
        for pattern, sub in (node.get("patternProperties") or {}).items():
            yield from child(sub, (*steps, ("pattern", pattern)))
        if isinstance(node.get("items"), dict):
            yield from child(node["items"], (*steps, ("items", "")))

    yield from walk(schema, (), frozenset(), resolver)


def collect(schema: Any, root: Any = None) -> list[Annotation]:
    """Every reference annotation and its instance path, including referenced schemas."""
    found: dict[tuple[tuple[Step, ...], XRef], Annotation] = {}
    for steps, node in positions(schema, root):
        if KEY in node:
            ref = parse(node[KEY])
            found.setdefault((steps, ref), Annotation(steps, ref))
    return list(found.values())


def values(data: Any, steps: tuple[Step, ...], keys: tuple[str, ...] = ()
           ) -> Iterator[tuple[tuple[str, ...], str]]:
    """Each string at `steps` in `data` with the object keys on the way (for its line).

    A string, or a list of strings, is a value. Anything else is not: the schema
    reports a wrong type (E009), so it makes no reference here.
    """
    if not steps:
        if isinstance(data, str):
            yield keys, data
        elif isinstance(data, list):
            yield from ((keys, item) for item in data if isinstance(item, str))
        return
    (kind, name), rest = steps[0], steps[1:]
    if kind == "items":
        for item in data if isinstance(data, list) else []:
            yield from values(item, rest, keys)
    elif isinstance(data, Mapping):
        for key, item in data.items():
            if (kind == "key" and key == name) or (kind == "pattern" and re.search(name, key)):
                yield from values(item, rest, (*keys, key))


def instances(data: Any, steps: tuple[Step, ...], keys: tuple[str, ...] = ()
              ) -> Iterator[tuple[tuple[str, ...], Any]]:
    """Each value at `steps` in `data`, of any type, with the object keys on the way."""
    if not steps:
        yield keys, data
        return
    (kind, name), rest = steps[0], steps[1:]
    if kind == "items":
        for item in data if isinstance(data, list) else []:
            yield from instances(item, rest, keys)
    elif isinstance(data, Mapping):
        for key, item in data.items():
            if (kind == "key" and key == name) or (kind == "pattern" and re.search(name, key)):
                yield from instances(item, rest, (*keys, key))


def field_path(steps: tuple[Step, ...]) -> str:
    """`steps` as a field path: `steps.*.priority`, with `*` for any key and `[]` for each item."""
    path = ""
    for kind, name in steps:
        path += "[]" if kind == "items" else f"{'.' if path else ''}{name if kind == 'key' else '*'}"
    return path


def line_of(frontmatter: str, keys: tuple[str, ...]) -> int:
    """The file line of the last key in `keys`, searching each key after the one before.

    Frontmatter starts on line 2. A key that cannot be found keeps the line of the
    one before it, so a diagnostic still lands in the record.
    """
    lines = frontmatter.splitlines()
    at = 0
    for key in keys:
        pattern = re.compile(rf"^\s*(?:-\s+)?[\"']?{re.escape(key)}[\"']?\s*:")
        found = next((i for i in range(at, len(lines)) if pattern.match(lines[i])), None)
        if found is not None:
            at = found
    return at + 2


def value_line(text: str, value: str, start: int = 0) -> int:
    """The index of the first line from `start` that holds `value` as a whole token
    (not inside a longer name or path); `start` when no line does."""
    pattern = re.compile(rf"(?<![\w./-]){re.escape(value)}(?![\w./-])")
    lines = text.splitlines()
    return next((i for i in range(start, len(lines)) if pattern.search(lines[i])), start)


def groups(data: Any, steps: tuple[Step, ...], keys: tuple[str, ...] = ()
           ) -> Iterator[tuple[tuple[str, ...], list[str]]]:
    """The values of each annotated property in `data`, one list per property.

    `single` is checked on these lists: `criteria.AC1.part_of` is one group, and
    `criteria.AC2.part_of` is another. Items of an array on the way stay separate
    groups even though their keys match.
    """
    if not steps:
        if isinstance(data, str):
            yield keys, [data]
        elif isinstance(data, list):
            yield keys, [item for item in data if isinstance(item, str)]
        return
    (kind, name), rest = steps[0], steps[1:]
    if kind == "items":
        for item in data if isinstance(data, list) else []:
            yield from groups(item, rest, keys)
    elif isinstance(data, Mapping):
        for key, item in data.items():
            if (kind == "key" and key == name) or (kind == "pattern" and re.search(name, key)):
                yield from groups(item, rest, (*keys, key))


# A `requires` entry that names a pull request, not a record: `pr: 12`.
PR_ENTRY_RE = re.compile(r"pr:\s*(\d+)")


def pr_numbers(value: Any) -> tuple[int, ...]:
    """A `pr` field as pull request numbers: one integer, or a list of them."""
    items = value if isinstance(value, list) else [value]
    return tuple(n for n in items if isinstance(n, int) and not isinstance(n, bool))


def pr_entry(value: str) -> int | None:
    """The pull request number of a `pr: <n>` entry, else None (the entry names a record)."""
    match = PR_ENTRY_RE.fullmatch(value.strip().strip("'\""))
    return int(match.group(1)) if match else None


def find_cycles(edges: Mapping[str, Sequence[str]]) -> list[list[str]]:
    """Each distinct cycle in a directed graph, as `[a, b, a]`, smallest node first.

    `edges` maps a node to the nodes it points at. Nodes are visited in sorted order,
    so the result is stable. A self-edge is the cycle `[a, a]`.
    """
    found: dict[tuple[str, ...], list[str]] = {}
    state: dict[str, int] = {}  # 1 on the current path, 2 finished
    path: list[str] = []

    def visit(node: str) -> None:
        state[node] = 1
        path.append(node)
        for nxt in sorted(set(edges.get(node, ()))):
            if state.get(nxt) == 1:
                loop = path[path.index(nxt):]
                at = loop.index(min(loop))
                ring = loop[at:] + loop[:at]
                found.setdefault(tuple(ring), [*ring, ring[0]])
            elif nxt not in state:
                visit(nxt)
        path.pop()
        state[node] = 2

    for node in sorted(edges):
        if node not in state:
            visit(node)
    return list(found.values())
