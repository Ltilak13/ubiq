"""W035: property names of the bound schemas that look alike and differ (decision 0052).

`field_name_diagnostics` reads the property names of the schemas that `ubiq.yaml` binds, and of the
schema files they reference, and reports each name that breaks a rule. A property carries
`x-ubiq-name: "<why>"` to say why its name stands. `RULES` lists the rules; a rule gets every
property and yields the ones it reports. Add a rule to `RULES` and it is silenced by a reason,
so a reason silences it with no further code.
"""
from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from .base import Diagnostic, LoadError

if TYPE_CHECKING:
    from .index import Index

NAME = "x-ubiq-name"
ANNOTATIONS = frozenset({"description", "title", "default", "examples", "$comment"})
# Keywords whose value holds schemas: by name, in a list, or alone. A `properties` key is a name, so
# an annotation keyword is stripped from a schema and never from a property that is called one.
SCHEMA_MAPS = ("properties", "patternProperties", "$defs", "definitions", "dependentSchemas")
SCHEMA_LISTS = ("allOf", "anyOf", "oneOf", "prefixItems")
SCHEMA_VALUES = ("items", "additionalProperties", "unevaluatedProperties", "unevaluatedItems", "not",
                 "if", "then", "else", "contains", "propertyNames")
NOT_SHAPE = frozenset({"$schema", "$id", "$defs", "definitions"})
PLURALS = ("s", "es")

Path_ = tuple[str | int, ...]  # the keys and list positions from the root of a schema file to a node


def _annotation(key: str) -> bool:
    return key in ANNOTATIONS or key.startswith("x-ubiq")


def _children(node: dict[str, Any]) -> Iterator[tuple[Path_, str | None, dict[str, Any]]]:
    """Each schema directly under `node`: its path from `node`, its property name when it sits under
    `properties`, and the schema."""
    for key, value in node.items():
        if key in SCHEMA_MAPS and isinstance(value, dict):
            for name, sub in value.items():
                if isinstance(sub, dict):
                    yield (key, name), name if key == "properties" else None, sub
        elif key in SCHEMA_LISTS and isinstance(value, list):
            for i, sub in enumerate(value):
                if isinstance(sub, dict):
                    yield (key, i), None, sub
        elif key in SCHEMA_VALUES and isinstance(value, dict):
            yield (key,), None, value


def _lines(text: str) -> dict[Path_, int]:
    """The line of each key and list item of a YAML or JSON document, by path."""
    lines: dict[Path_, int] = {}

    def walk(node: yaml.Node, path: Path_) -> None:
        if isinstance(node, yaml.MappingNode):
            for key, value in node.value:
                at = (*path, key.value)
                lines[at] = key.start_mark.line + 1
                walk(value, at)
        elif isinstance(node, yaml.SequenceNode):
            for i, value in enumerate(node.value):
                at = (*path, i)
                lines[at] = value.start_mark.line + 1
                walk(value, at)

    try:
        root = yaml.compose(text)
    except yaml.YAMLError:
        return lines
    if root is not None:
        walk(root, ())
    return lines


@dataclass(frozen=True)
class Document:
    """One schema file: its data, the line of each key, and the properties it declares."""
    path: Path
    data: Any
    lines: dict[Path_, int]
    # (path, name, schema) of each property; `others` are the schemas at other positions.
    declared: dict[Path_, tuple[str, dict[str, Any]]] = field(default_factory=dict)
    others: dict[Path_, dict[str, Any]] = field(default_factory=dict)

    def line(self, path: Path_) -> int:
        while path and path not in self.lines:
            path = path[:-1]
        return self.lines.get(path, 0)


def _document(path: Path, data: Any, text: str) -> Document:
    declared: dict[Path_, tuple[str, dict[str, Any]]] = {}
    others: dict[Path_, dict[str, Any]] = {}

    def walk(node: dict[str, Any], path_: Path_) -> None:
        for step, name, sub in _children(node):
            at = (*path_, *step)
            if name is not None:
                declared[at] = (name, sub)
            else:
                others[at] = sub
            walk(sub, at)

    if isinstance(data, dict):
        others[()] = data
        walk(data, ())
    return Document(path, data, _lines(text), declared, others)


@dataclass(frozen=True)
class Property:
    """One declared property of a schema file."""
    name: str
    document: Document
    path: Path_
    node: dict[str, Any]
    shape: Callable[[], str] = field(compare=False, repr=False)

    @property
    def key(self) -> tuple[Path, Path_]:
        return self.document.path, self.path

    @property
    def reason(self) -> Any:
        return self.node.get(NAME)

    def has_reason(self) -> bool:
        return NAME in self.node


@dataclass(frozen=True)
class Finding:
    """A report that a rule makes on a property, before a reason silences it."""
    property: Property
    message: str


def _merged(target: Any, beside: Any) -> Any:
    """The shape of a `$ref` target with the keywords beside the `$ref` laid over it, at every depth,
    so a keyword beside a `$ref` that only annotates a property of the target changes nothing."""
    if isinstance(target, dict) and isinstance(beside, dict):
        return {**target, **{key: _merged(target[key], value) if key in target else value
                             for key, value in beside.items()}}
    return beside


class Schemas:
    """The schema files that the configuration binds and the files they reference, read through an index."""

    def __init__(self, index: Index):
        self.index = index
        self.root = index.config.root.resolve()
        self.documents: dict[Path, Document | None] = {}

    def load(self, path: Path) -> Document | None:
        path = path.resolve()
        if path not in self.documents:
            entry = self.index.entry(path).data if path.is_file() else None
            self.documents[path] = None if entry is None or isinstance(entry, LoadError) \
                else _document(path, entry[0], entry[1])
        return self.documents[path]

    def target(self, document: Document, ref: str) -> tuple[Document, Path_, dict[str, Any]] | None:
        """The schema that a `$ref` of `document` names, or None when it names none a file here holds."""
        file, _, fragment = ref.partition("#")
        if ":" in file:
            return None
        other = document if not file else self.load(document.path.parent / file)
        if other is None or not other.path.is_relative_to(self.root):
            return None
        path: list[str | int] = []
        node: Any = other.data
        for part in [p.replace("~1", "/").replace("~0", "~") for p in fragment.split("/")[1:]] if fragment else []:
            step: str | int = int(part) if isinstance(node, list) and part.isdigit() else part
            try:
                node = node[step]
            except (KeyError, IndexError, TypeError):
                return None
            path.append(step)
        return (other, tuple(path), node) if isinstance(node, dict) else None

    def shape(self, document: Document, node: dict[str, Any], active: frozenset = frozenset()) -> Any:
        """`node` with each `$ref` resolved and without annotation keywords, as JSON-compatible data."""
        out: dict[str, Any] = {}
        for key, value in node.items():
            if _annotation(key) or key in NOT_SHAPE or key == "$ref":
                continue
            if key in SCHEMA_MAPS and isinstance(value, dict):
                out[key] = {k: self.shape(document, v, active) if isinstance(v, dict) else v for k, v in value.items()}
            elif key in SCHEMA_LISTS and isinstance(value, list):
                out[key] = [self.shape(document, v, active) if isinstance(v, dict) else v for v in value]
            elif key in SCHEMA_VALUES and isinstance(value, dict):
                out[key] = self.shape(document, value, active)
            else:
                out[key] = value
        ref = node.get("$ref")
        if isinstance(ref, str):
            found = self.target(document, ref)
            if found is None or (found[0].path, found[1]) in active:
                out["$ref"] = ref
            else:
                other, path, target = found
                out = _merged(self.shape(other, target, active | {(other.path, path)}), out)
        return out

    def _json(self, document: Document, node: dict[str, Any]) -> str:
        return json.dumps(self.shape(document, node), sort_keys=True)

    def is_alias(self, document: Document, name: str, node: dict[str, Any]) -> bool:
        """Whether the property is only a `$ref` to a property of the same name: the same property, not a second."""
        if NAME in node or any(not _annotation(key) for key in node if key != "$ref") or not isinstance(node.get("$ref"), str):
            return False
        found = self.target(document, node["$ref"])
        return found is not None and found[0].declared.get(found[1], (None,))[0] == name

    def files(self) -> list[Document]:
        """The schema files of the frontmatter bindings and, by `$ref`, the files they name, in the order found."""
        queue = [self.index.config.root / spec.schema.partition("#")[0] for spec in self.index.config.schemas
                 if spec.format == "frontmatter"]
        found: dict[Path, Document] = {}
        while queue:
            document = self.load(queue.pop(0))
            if document is None or document.path in found:
                continue
            found[document.path] = document
            for node in [*document.others.values(), *(n for _, n in document.declared.values())]:
                ref = node.get("$ref")
                file = ref.partition("#")[0] if isinstance(ref, str) else ""
                if file and ":" not in file:
                    queue.append(document.path.parent / file)
        return list(found.values())

    def properties(self) -> list[Property]:
        found = []
        for document in self.files():
            for path, (name, node) in document.declared.items():
                if not self.is_alias(document, name, node):
                    found.append(Property(name, document, path, node, partial(self._json, document, node)))
        return found


def _plural_rule(properties: list[Property], where: Callable[[Property], str]) -> Iterator[Finding]:
    """A property named like the plural of another is a list of what the other holds."""
    by_name: dict[str, list[Property]] = defaultdict(list)
    for item in properties:
        by_name[item.name].append(item)
    for plural, items in by_name.items():
        singulars = [s for suffix in PLURALS if plural.endswith(suffix) and (s := plural[:-len(suffix)]) in by_name]
        if not singulars:
            continue
        held = {item.shape() for s in singulars for item in by_name[s]}
        for item in items:
            shape = json.loads(item.shape())
            if shape.get("type") == "array" and isinstance(shape.get("items"), dict) \
                    and json.dumps(shape["items"], sort_keys=True) in held:
                continue
            singular = by_name[singulars[0]][0]
            yield Finding(item, f"property {plural} ({where(item)}) is not a list of what {singulars[0]} "
                                f"({where(singular)}) holds; make it one, or say why in {NAME}")


def _one_or_many_rule(properties: list[Property], where: Callable[[Property], str]) -> Iterator[Finding]:
    """A property that allows a value and also a list of that value: a `oneOf` or `anyOf` of exactly
    two branches, one an array whose `items` have the shape of the other."""
    for item in properties:
        shape = json.loads(item.shape())
        for keyword in ("oneOf", "anyOf"):
            branches = shape.get(keyword)
            if not isinstance(branches, list) or len(branches) != 2:
                continue
            for many, one in (branches, branches[::-1]):
                if isinstance(many, dict) and many.get("type") == "array" and isinstance(many.get("items"), dict) \
                        and json.dumps(many["items"], sort_keys=True) == json.dumps(one, sort_keys=True):
                    yield Finding(item, f"property {item.name} ({where(item)}) takes one value or a list of them, "
                                        f"so each reader handles two forms; allow one form, or say why in {NAME}")
                    break
            else:
                continue
            break


CONDITIONS = frozenset({"if", "then", "else", "not"})


def _narrows(path: Path_) -> bool:
    """Whether the path runs through a condition (`if`, `then`, `else`, `not`). A property there
    narrows a property that the schema declares elsewhere; it does not declare one."""
    steps = iter(path)
    for step in steps:
        if step in SCHEMA_MAPS or step in SCHEMA_LISTS:
            next(steps, None)  # the name of a property or definition, or a list position
        elif step in CONDITIONS:
            return True
    return False


def _one_shape_rule(properties: list[Property], where: Callable[[Property], str]) -> Iterator[Finding]:
    """A property name has one shape. The first property of a name is the one the others are compared
    with; `properties` lists them by schema binding order, then by file, then by position in the file.
    Each later property of that name whose shape differs is reported. A property with a reason is
    left out of the comparison, so the rest are compared among themselves. A property under a
    condition narrows one declared elsewhere, so it is left out too, and so is a property with no
    keyword but annotations, which only annotates one declared elsewhere."""
    by_name: dict[str, list[Property]] = defaultdict(list)
    for item in properties:
        if not item.has_reason() and not _narrows(item.path) and item.shape() != "{}":
            by_name[item.name].append(item)
    for name, items in by_name.items():
        first = items[0]
        for item in items[1:]:
            if item.shape() != first.shape():
                yield Finding(item, f"property {name} ({where(item)}) has a different shape from {name} "
                                    f"({where(first)}, line {first.document.line(first.path)}); "
                                    f"make the shapes equal, or say why in {NAME}")


RULES: tuple[Callable[[list[Property], Callable[[Property], str]], Iterable[Finding]], ...] = (
    _plural_rule, _one_or_many_rule, _one_shape_rule)


def findings(properties: list[Property], where: Callable[[Property], str]) -> list[Finding]:
    """Every report that a rule makes, before a reason silences it. This is the one place
    that decides whether a rule would report a property."""
    return [found for rule in RULES for found in rule(properties, where)]


def _valid(reason: Any) -> bool:
    return isinstance(reason, str) and bool(reason.strip())


def field_name_diagnostics(index: Index) -> list[Diagnostic]:
    """W035 for each property name that a rule reports and that carries no reason, and E008 for a reason that is not a non-empty string.

    A schema file that cannot be read is E008 elsewhere.
    """
    schemas = Schemas(index)
    properties = schemas.properties()

    def where(item: Property) -> str:
        return item.document.path.relative_to(schemas.root).as_posix() \
            if item.document.path.is_relative_to(schemas.root) else str(item.document.path)

    found: list[Diagnostic] = []
    for document in schemas.files():
        for path, node in document.others.items():
            if NAME in node:
                found.append(Diagnostic("E008", f"{NAME} belongs on a property, and this schema is not one",
                                        document.path, document.line((*path, NAME))))
    every = findings(properties, where)  # a rule's reports, before a reason silences them
    for item in properties:
        line = item.document.line((*item.path, NAME))
        if item.has_reason() and not _valid(item.reason):
            found.append(Diagnostic("E008", f"{NAME} of property {item.name}: expected a non-empty string "
                                            "that says why the name stands", item.document.path, line))
    found += [Diagnostic("W035", item.message, item.property.document.path,
                         item.property.document.line(item.property.path))
              for item in every if not item.property.has_reason()]
    return found
