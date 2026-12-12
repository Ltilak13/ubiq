"""Opt-in JSON Schema validation, separate from lexical vocabulary parsing."""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from referencing import Registry
from referencing.exceptions import Unresolvable
from referencing.jsonschema import DRAFT202012

from . import xref
from .check import Diagnostic
from .config import SchemaSpec
from .globs import GlobError
from .integrity import Finding, assess_integrity, validate_spec
from .kinds import by_id, by_name
from .records import FRONTMATTER_RE, normalize
from .scan import SKIP_FIELD_VALUES, Ref

if TYPE_CHECKING:
    from jsonschema.protocols import Validator

    from .index import Index

DIALECT = "https://json-schema.org/draft/2020-12/schema"


# libyaml parses several times faster; the pure-Python loader is the fallback.
if TYPE_CHECKING:
    _BaseLoader = yaml.SafeLoader
else:
    _BaseLoader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class _TypedLoader(_BaseLoader):
    """JSON scalar types in YAML; legacy spellings such as `on` stay strings."""


_TypedLoader.yaml_implicit_resolvers = {
    first: [(tag, regex) for tag, regex in resolvers
            if tag not in {"tag:yaml.org,2002:bool", "tag:yaml.org,2002:int",
                           "tag:yaml.org,2002:float", "tag:yaml.org,2002:timestamp"}]
    for first, resolvers in _BaseLoader.yaml_implicit_resolvers.items()
}
_TypedLoader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|false)$"), list("tf"))
_TypedLoader.add_implicit_resolver("tag:yaml.org,2002:int", re.compile(r"^-?(?:0|[1-9][0-9]*)$"), list("-0123456789"))
_TypedLoader.add_implicit_resolver(
    "tag:yaml.org,2002:float",
    re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+(?:[eE][+-]?[0-9]+)?|[eE][+-]?[0-9]+)$"),
    list("-0123456789"))


def _mapping(loader, node):
    pairs = [(loader.construct_object(k), loader.construct_object(v)) for k, v in node.value]
    return _unique_mapping(pairs)


def _unique_mapping(pairs):
    result = {}
    for key, value in pairs:
        if not isinstance(key, str):
            raise TypeError("object keys must be strings")
        if key in result:
            raise ValueError(f"duplicate object key: {key}")
        result[key] = value
    return result


_TypedLoader.add_constructor("tag:yaml.org,2002:map", _mapping)


def _json_value(value, active=None):
    """Reject YAML-only objects and cycles before a validator can recurse."""
    active = set() if active is None else active
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float:
        json.dumps(value, allow_nan=False)
        return
    if not isinstance(value, (dict, list)):
        raise TypeError(f"not a JSON value: {type(value).__name__}")
    if id(value) in active:
        raise ValueError("cyclic data is not supported")
    active.add(id(value))
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError("object keys must be strings")
            _json_value(item, active)
    else:
        for item in value:
            _json_value(item, active)
    active.remove(id(value))


class LoadError(ValueError):
    """A data file that `load_data` cannot read or parse as JSON-compatible data."""


_LOAD_FAILURES = (OSError, ValueError, TypeError, yaml.YAMLError, RecursionError)


def load_data(path: Path, *, frontmatter: bool = False):
    """Read strict JSON-compatible YAML/JSON, or a Markdown frontmatter mapping.

    Every failure, from reading the file to checking its values, raises `LoadError`.
    """
    return _load(path, frontmatter)[0]


def _load(path: Path, frontmatter: bool) -> tuple[Any, str]:
    """What `load_data` returns, and the text it parsed: the frontmatter block in frontmatter mode."""
    try:
        return _parse(path.read_text(encoding="utf-8"), frontmatter, _is_json(path, frontmatter))
    except _LOAD_FAILURES as exc:
        raise LoadError(str(exc)) from exc


def _read(index: Index, path: Path, *, frontmatter: bool) -> tuple[Any, str]:
    """`_load` through `index`: the value is frozen and shared with every reader of the index."""
    entry = index.entry(path)
    result = entry.frontmatter if frontmatter else entry.data
    if isinstance(result, LoadError):
        raise LoadError(str(result))  # a fresh one: the cached error must not gather tracebacks
    return result


def _is_json(path: Path, frontmatter: bool) -> bool:
    return path.suffix.lower() == ".json" and not frontmatter


def _parse(text: str, frontmatter: bool, is_json: bool) -> tuple[Any, str]:
    if frontmatter:
        match = FRONTMATTER_RE.match(text)
        if match is None:
            raise ValueError("required YAML frontmatter is missing or not closed")
        text = match.group(1)
    value = (json.loads(text, object_pairs_hook=_unique_mapping) if is_json
             else yaml.load(text, Loader=_TypedLoader))
    _json_value(value)
    if frontmatter and not isinstance(value, dict):
        raise ValueError("frontmatter must be a mapping")
    return value, text


def _schema_locations(resource):
    """Collect declared schema positions, excluding annotations and instance values."""
    locations = {id(resource.contents)}
    for child in resource.subresources():
        locations.update(_schema_locations(child))
    return locations


def _check_refs(resource, resolver, locations):
    """Inspect schema positions only; examples/defaults are instance data."""
    value = resource.contents
    if not isinstance(value, dict):
        return
    if "$schema" in value and value["$schema"] != DIALECT:
        raise ValueError(f"only {DIALECT} is supported")
    for key in ("$ref", "$dynamicRef"):
        if key in value:
            if not isinstance(value[key], str) or not value[key].startswith("#"):
                raise ValueError(f"{key}: only same-document fragment references are supported")
            target = resolver.lookup(value[key]).contents
            if id(target) not in locations:
                raise ValueError(f"{key}: target must be a declared schema location")
    for child in resource.subresources():
        _check_refs(child, resolver.in_subresource(child), locations)


def _pointer(parts):
    return "/" + "/".join(str(p).replace("~", "~0").replace("/", "~1") for p in parts)


def _schema_data(path: Path, check: bool = False, index: Index | None = None):
    """`load_data(path)`, read through `index` when given, so it is parsed once per index and frozen.

    With `check`, the value is also checked against the Draft 2020-12 metaschema, once per
    index (raises `SchemaError`). Without an index, the file is read, parsed, and checked again.
    """
    path = Path(path).resolve()
    value = _load(path, False)[0] if index is None else _read(index, path, frontmatter=False)[0]
    if check and (index is None or path not in index.checked):
        try:
            Draft202012Validator.check_schema(value)
        except SchemaError as exc:  # its location is relative to this file, not the bound schema
            raise SchemaError(f"{path}: {exc}") from exc
        if index is not None:
            index.checked.add(path)
    return value


BUNDLED = "ubiq-file:"  # prefix of the $defs keys under which load_schema inlines files


def load_schema(root: Path, path: Path, *, check: bool = False, index: Index | None = None):
    """A schema with each relative-file `$ref` inlined, so every reference is same-document.

    `"$ref": "tracking.yaml#/properties/pr"` names a schema file next to this one. Its
    contents are copied to `$defs["ubiq-file:.ubiq/schemas/tracking.yaml"]` (the key is
    the file's repository path) and the reference is
    rewritten to point there; the copied file's own references are rewritten the same way.
    Only files inside `root` can be referenced, and a reference with a scheme (`https:`)
    stays as written, which the validator rejects (E008). With `check`, each file is
    checked against the metaschema, so the bundle conforms to it too. Files are read
    through `index` when given; the bundle is always a new value the caller may change.
    """
    root = Path(root).resolve()
    schema = _schema_data(path, check, index)
    files: dict[str, Any] = {}

    def key_of(base: Path, target: str) -> str:
        resolved = (base.parent / target).resolve()
        if not resolved.is_relative_to(root) or not resolved.is_file():
            raise ValueError(f"$ref: {target!r} names no schema file inside the repository")
        name = resolved.relative_to(root).as_posix()
        if name not in files:
            files[name] = None  # reserve the key first, so a reference cycle ends
            files[name] = rewrite(_schema_data(resolved, check, index), resolved, f"/$defs/{_escape(BUNDLED + name)}")
        return name

    def rewrite(node: Any, base: Path, prefix: str) -> Any:
        if isinstance(node, list):
            return [rewrite(item, base, prefix) for item in node]
        if not isinstance(node, dict):
            return node
        out = {k: rewrite(v, base, prefix) for k, v in node.items()}
        for key in ("$ref", "$dynamicRef"):
            ref = node.get(key)
            if not isinstance(ref, str) or ":" in ref.split("#", 1)[0]:
                continue
            target, _, fragment = ref.partition("#")
            if target:
                out[key] = f"#/$defs/{_escape(BUNDLED + key_of(base, target))}{fragment}"
            elif prefix:
                out[key] = "#" + prefix + fragment
        return out

    path = Path(path).resolve()
    if not isinstance(schema, dict):
        return copy.deepcopy(schema)
    bundled = rewrite(schema, path, "")
    if files:
        bundled.setdefault("$defs", {}).update({BUNDLED + name: value for name, value in files.items()})
    return bundled


def _escape(name: str) -> str:
    return name.replace("~", "~0").replace("/", "~1")


def validate_schema(schema):
    """Validate a Draft 2020-12 schema and index its local reference targets."""
    Draft202012Validator.check_schema(schema)
    return _index_refs(schema)


def _index_refs(schema):
    """The resolver and local reference targets of a schema that conforms to the metaschema."""
    resource = DRAFT202012.create_resource(schema)
    resolver = Registry().resolver_with_root(resource)
    locations = _schema_locations(resource)
    _check_refs(resource, resolver, locations)
    return resolver, locations


def bound_schema(root: Path, location: str, index: Index | None = None):
    """The selected schema, its reference resolver and validator for a configured location.

    Through `index` (whose root is `root`), the result is computed once per index and shared."""
    if index is not None:
        return index.schema(location).bound
    filename, _, _ = location.partition("#")
    return _bind(load_schema(root, root / filename, check=True), location)


def _bind(schema, location: str):
    _, separator, fragment = location.partition("#")
    resolver, locations = _index_refs(schema)
    validator: Validator = Draft202012Validator(schema, registry=Registry())
    selected = schema
    if separator:
        # Resolve eagerly so missing fragments fail even with an empty target set.
        reference = "#" + fragment
        result = resolver.lookup(reference)
        resolved, resolver = result.contents, result.resolver
        if id(resolved) not in locations:
            raise ValueError("schema fragment must select a declared schema location")
        selected = resolved
        validator = validator.evolve(schema={"$ref": reference})
    return selected, resolver, validator


class Schema:
    """One configured schema location of an index (`Index.schema`).

    Each view is computed on first use and kept, so a check loads, bundles, and binds each
    location once. A view that fails raises, and is computed again on its next use, so each
    caller gets its own exception. The document is frozen: every reader shares it.
    """

    def __init__(self, index: Index, location: str):
        self.index, self.location = index, location

    @cached_property
    def document(self) -> Any:
        """The bundled schema file (`load_schema` with `check`), frozen."""
        from .index import freeze

        filename = self.location.partition("#")[0]
        root = self.index.config.root
        return freeze(load_schema(root, root / filename, check=True, index=self.index))

    @cached_property
    def bound(self):
        """`bound_schema`'s result: the selected schema, its resolver, and its validator."""
        return _bind(self.document, self.location)

    @cached_property
    def annotations(self) -> tuple[xref.Annotation, ...]:
        """The `x-ubiq-ref` annotations of the schema (or fragment)."""
        return _collect(self.document, self.location)


def _collect(document, location: str) -> tuple[xref.Annotation, ...]:
    # The walk in xref assumes the metaschema's shapes (for example, `properties` is a mapping).
    fragment = location.partition("#")[2]
    selected = xref.pointer(document, "#" + fragment) if fragment else document
    return tuple(xref.collect(selected, document))


def _validator(index: Index, location: str):
    selected, _, validator = index.schema(location).bound
    return selected, validator


def _annotations(index: Index, location: str) -> tuple[xref.Annotation, ...]:
    """The `x-ubiq-ref` annotations of the schema (or fragment) at `location`."""
    return index.schema(location).annotations


def _readable_annotations(index: Index, location: str) -> tuple[xref.Annotation, ...]:
    """`_annotations`, or none when the schema cannot be read: `check_schemas` reports that (E008)."""
    try:
        return _annotations(index, location)
    except (OSError, ValueError, TypeError, KeyError, RecursionError, SchemaError):
        return ()


def _in_namespace(glossary, ref: Ref):
    """A record id or name that resolves, among the records of the annotation's namespace."""
    return [t for t in by_id(glossary, ref) if t.ns == ref.ns] or by_name(glossary, ref)


def _selected(index: Index, pattern) -> Iterator[Path]:
    """The files a binding pattern selects that no `ignore` glob of `index.config` matches, walked
    through `index`; a failed scan raises GlobError."""
    ignore = index.config.ignore
    return (path for path in pattern.walk(ignore, index=index) if not any(g.matches(path) for g in ignore))


@dataclass(frozen=True)
class SchemaFile:
    """One readable file of a frontmatter binding.

    `data` is the parsed frontmatter mapping, read-only and shared with every other
    reader of the index. `text` is the frontmatter block, which
    `xref.line_of` counts lines in. `annotations` are the binding's `x-ubiq-ref`
    annotations.
    """
    spec: SchemaSpec
    path: Path
    data: dict[str, Any]
    text: str
    annotations: tuple[xref.Annotation, ...]


def schema_files(index: Index, where: Callable[[xref.Annotation], bool] | None = None, *,
                 documents: bool = False) -> Iterator[SchemaFile]:
    """Each readable file that a frontmatter binding of `index.config` selects, binding by binding,
    in path order, read through `index`.

    With `documents`, the files of document bindings (JSON or YAML) come too, and their
    `text` is the whole file.

    With `where`, a file carries only the annotations that `where` accepts, and a
    binding with none of them is skipped unread. A schema that cannot load gives
    its files no annotations; a pattern or file that cannot be read is skipped.
    `check_schemas` reports each of these (E005, E008, E009).
    """
    cfg = index.config
    for spec in cfg.schemas:
        frontmatter = spec.format == "frontmatter"
        if not (frontmatter or documents):
            continue
        annotations = tuple(a for a in _readable_annotations(index, spec.schema) if where is None or where(a))
        if where is not None and not annotations:
            continue
        paths: set[Path] = set()
        for pattern in spec.files:
            try:
                paths.update(_selected(index, pattern))
            except GlobError:
                continue
        for path in sorted(paths):
            try:
                data, text = _read(index, path, frontmatter=frontmatter)
            except LoadError:
                continue
            yield SchemaFile(spec, path, data, text, annotations)


def read_frontmatter(path: Path, index: Index | None = None) -> tuple[dict[str, Any], str]:
    """A Markdown file's frontmatter mapping and block, read as `schema_files` reads them.

    Through `index`, the mapping is read-only and shared with every reader of the index;
    without one, the file is read again and the mapping is the caller's. Raises `LoadError`.
    """
    return _load(path, True) if index is None else _read(index, path, frontmatter=True)


class RecordError(ValueError):
    """A file that `sync.records` selects that cannot be read as its record kind."""


_TYPE_NAMES: dict[type, str] = {str: "string", list: "list", dict: "mapping"}


@dataclass(frozen=True)
class RecordFile:
    """One readable file of a record kind (`goal`, `plan`, `feature`, `decision`).

    `data` is its frontmatter mapping, read-only and shared with `schema_files` and
    every other reader of the index. `relative` is its path from the
    repository root, as records show it.
    """
    kind: str
    path: Path
    relative: str
    data: dict[str, Any]

    @classmethod
    def read(cls, kind: str, path: Path, root: Path, index: Index) -> RecordFile:
        """Read `path` as a `kind` record of the repository at `root`, through `index`; raises `RecordError`."""
        try:
            data, _ = read_frontmatter(path, index)
            relative = Path(path).resolve().relative_to(Path(root).resolve()).as_posix()
        except ValueError as exc:  # a LoadError, or a path outside the repository
            raise RecordError(f"{path}: not a readable {kind} ({exc})") from exc
        return cls(kind, Path(path), relative, data)

    def error(self, reason: str) -> RecordError:
        """The error every record kind raises for this file."""
        return RecordError(f"{self.path}: not a readable {self.kind} ({reason})")

    def require(self, name: str, expected: type | None = None) -> Any:
        """The value of field `name`; raises `RecordError` when it is missing or not of `expected` type."""
        if name not in self.data:
            raise self.error(f"missing field {name!r}")
        value = self.data[name]
        if expected is not None and not isinstance(value, expected):
            raise self.error(f"field {name!r} is not a {_TYPE_NAMES.get(expected, expected.__name__)}")
        return value


def record_paths(cfg, kind: str, *, skip_unreadable: bool = False, index: Index | None = None) -> list[Path]:
    """The files that `sync.records` selects as `kind`, in path order, walked through `index` when given.

    A pattern that cannot be scanned raises `RecordError`, or with `skip_unreadable` adds no files.
    """
    if cfg.sync is None:
        return []
    paths: set[Path] = set()
    for record in cfg.sync.records:
        if record.kind != kind:
            continue
        try:
            paths.update(record.glob.walk(cfg.ignore, index=index))
        except GlobError as exc:
            if not skip_unreadable:
                raise RecordError(f"cannot scan {record.glob.pattern} for {kind} records: {exc}") from exc
    return sorted(paths)


def record_files(index: Index, kind: str, *, skip_unreadable: bool = False) -> Iterator[RecordFile]:
    """Each file that `sync.records` of `index.config` selects as `kind`, in path order, read
    through `index` as `schema_files` reads it.

    A file or pattern that cannot be read raises `RecordError`. With `skip_unreadable` it
    is skipped instead, for `ubiq check`, which reports it from its schema binding (E005, E009).
    """
    for path in record_paths(index.config, kind, skip_unreadable=skip_unreadable, index=index):
        try:
            file = RecordFile.read(kind, path, index.config.root, index)
        except RecordError:
            if skip_unreadable:
                continue
            raise
        yield file


def edge_names(index: Index) -> set[str]:
    """The edge and field names that the bound schemas of `index.config` declare with `x-ubiq-ref`."""
    names: set[str] = set()
    for spec in index.config.schemas:
        for annotation in _readable_annotations(index, spec.schema):
            names.add(annotation.ref.edge)
            if annotation.steps and annotation.steps[-1][0] == "key":
                names.add(annotation.steps[-1][1])
    return names


def edge_inverses(index: Index) -> dict[str, str]:
    """The phrase each `x-ubiq-ref` edge's target uses for it (`inverse`), by edge name."""
    names: dict[str, str] = {}
    for spec in index.config.schemas:
        for annotation in _readable_annotations(index, spec.schema):
            if annotation.ref.inverse:
                names.setdefault(annotation.ref.edge, annotation.ref.inverse)
    return names


def xref_refs(index: Index) -> list[Ref]:
    """A field reference for each value of an `x-ubiq-ref` property in a bound file.

    Each resolves to a record in the annotation's namespace (E006 when none does) and
    makes an edge named by the annotation. A top-level field that `ref_fields` already
    resolves keeps its `ref_fields` meaning, so it is not read twice. Files and schemas
    that cannot be read, or do not conform, are reported (E005, E008, E009) elsewhere.
    Names in the same file (`within`) are step_refs.py's to check.
    """
    cfg = index.config
    refs: list[Ref] = []
    policy = replace(cfg.policies["field"], resolve=_in_namespace)
    for file in schema_files(index, lambda a: not a.ref.within, documents=True):
        document = file.spec.format != "frontmatter"
        for annotation in file.annotations:
            at = 0
            for keys, value in xref.values(file.data, annotation.steps):
                value = value.strip().strip("'\"")
                if (not value or value.lower() in SKIP_FIELD_VALUES
                        or (len(keys) == 1 and keys[0] in cfg.ref_fields)):
                    continue
                ref = annotation.ref
                if ref.edge == "requires" and xref.pr_entry(value) is not None:
                    continue  # `pr: <n>` names a pull request, not a record
                field_name = keys[-1] if keys else ref.edge
                if document:
                    # Array items repeat their keys, so find the value itself, in document order.
                    at = xref.value_line(file.text, value, at)
                    line = at + 1
                else:
                    line = xref.line_of(file.text, keys)
                refs.append(Ref(policy, f"{field_name}: {value}", normalize(value), ref.ns,
                                file.path, line, target=value, edge=ref.edge))
    return refs


def single_diagnostics(index: Index) -> list[Diagnostic]:
    """E009 for a `single` property that names more than one record, at the field's line.

    Reads the same files as `xref_refs`; unreadable files and schemas are reported
    elsewhere. Values that are not strings are the schema's to report.
    """
    found: list[Diagnostic] = []
    for file in schema_files(index, lambda a: a.ref.single):
        for annotation in file.annotations:
            for keys, names in xref.groups(file.data, annotation.steps):
                if len(names) > 1:
                    found.append(Diagnostic(
                        "E009", f"{'.'.join(keys)}: {annotation.ref.edge} names {len(names)} "
                        f"records ({', '.join(names)}); at most one is allowed",
                        file.path, xref.line_of(file.text, keys)))
    return found


def _field_positions(index: Index, location: str) -> dict[tuple[xref.Step, ...], list[dict]]:
    """The schema objects at each field (a position that ends in an object key) of `location`."""
    schema = index.schema(location)
    fields: dict[tuple[xref.Step, ...], list[dict]] = {}
    for steps, node in xref.positions(schema.bound[0], schema.document):
        if steps and steps[-1][0] == "key":
            fields.setdefault(steps, []).append(node)
    return fields


def _fixed(node: dict) -> bool:
    """Whether a schema position allows one value only, so a record says something by setting it."""
    return "const" in node or (isinstance(node.get("enum"), list) and len(node["enum"]) == 1)


def _default(nodes: list[dict], value: str) -> bool:
    """Whether `value` (JSON) is the `default` that a schema position declares for a boolean."""
    return any(node.get("type") == "boolean" and "default" in node and json.dumps(node["default"]) == value
               for node in nodes)


def constant_field_diagnostics(index: Index) -> list[Diagnostic]:
    """W018 for a frontmatter schema field that has one value in every record that sets it.

    A field at any depth counts: `status`, `steps.*.priority`, or `advances[].goal`. Each
    bound file is one record, so two steps of one plan that set `priority` are one record.
    A field that fewer than two records set is exempt, and so is one whose schema fixes its
    value (`const` or a one-item `enum`): there, setting the field is the information. A boolean
    that holds its schema `default` is an opt-out flag and is exempt too.
    Reported once per binding and field, at the first record that sets it. A schema that
    cannot load is E008 elsewhere.
    """
    found: list[Diagnostic] = []
    files: dict[int, list[SchemaFile]] = {}
    for file in schema_files(index):
        files.setdefault(id(file.spec), []).append(file)
    for spec in index.config.schemas:
        if spec.format != "frontmatter" or not files.get(id(spec)):
            continue
        try:
            fields = _field_positions(index, spec.schema)
        except (OSError, ValueError, TypeError, KeyError, RecursionError, SchemaError, Unresolvable):
            continue
        for steps, nodes in fields.items():
            if any(map(_fixed, nodes)):
                continue
            seen = [(file, keys, json.dumps(value, sort_keys=True))
                    for file in files[id(spec)] for keys, value in xref.instances(file.data, steps)]
            records = {file.path for file, _, _ in seen}
            if len(records) < 2 or len({value for _, _, value in seen}) > 1:
                continue
            file, keys, value = seen[0]
            if _default(nodes, value):
                continue
            found.append(Diagnostic(
                "W018", f"field {xref.field_path(steps)} is {value} in all {len(records)} records of "
                f"{spec.schema} that set it, so it holds no information", file.path,
                xref.line_of(file.text, keys)))
    return found


PEOPLE = "people"  # the reader of a field that only people read


def _readers(nodes: list[dict]) -> list[Any] | None:
    """The `x-ubiq.readers` that a field's schema objects declare, or None when none declares any."""
    declared = [node["x-ubiq"]["readers"] for node in nodes
                if isinstance(node.get("x-ubiq"), dict) and "readers" in node["x-ubiq"]]
    return [reader for value in declared for reader in (value if isinstance(value, list) else [value])] \
        if declared else None


def _reader_findings(readers: dict[tuple[xref.Step, ...], list[Any] | None],
                     symbols: Callable[[], set[str]]) -> Iterator[tuple[tuple[xref.Step, ...], str]]:
    """Each field of one schema that names no reader or a wrong one, with what is wrong."""
    for steps, value in readers.items():
        if value is None:
            if not any(readers.get(steps[:i]) for i in range(1, len(steps))):
                yield steps, "names no reader; declare x-ubiq.readers with symbol ids or people"
        elif not value or not all(isinstance(reader, str) for reader in value):
            yield steps, "x-ubiq.readers must be a non-empty list of symbol ids or people"
        else:
            for reader in value:
                if reader != PEOPLE and reader not in symbols():
                    yield steps, f"names reader {reader}, which is neither people nor a symbol record"


def field_reader_diagnostics(index: Index, symbols: Callable[[], set[str]]) -> list[Diagnostic]:
    """E021 for a field of a schema that declares readers when the field has none, or a reader
    that is neither `people` nor the id of a symbol record (`symbols` gives the ids).

    A field declares its readers with `"x-ubiq": {"readers": [...]}`. A schema with no
    readers anywhere is not checked. A nested field takes the readers of the nearest field
    that contains it unless it declares its own, so `review` covers `review.by`. Reported
    at the binding's schema file, on the first line that names the field.
    """
    found: list[Diagnostic] = []
    for location in dict.fromkeys(spec.schema for spec in index.config.schemas):
        try:
            fields = _field_positions(index, location)
        except (OSError, ValueError, TypeError, KeyError, RecursionError, SchemaError, Unresolvable):
            continue  # E008 elsewhere
        readers = {steps: _readers(nodes) for steps, nodes in fields.items()}
        if not any(value is not None for value in readers.values()):
            continue
        path = index.config.root / location.partition("#")[0]
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            lines = []
        for steps, message in _reader_findings(readers, symbols):
            name = re.escape(steps[-1][1])
            key = re.compile(rf'(?:^|[\s{{,])(?:"{name}"|{name})\s*:')
            line = next((i + 1 for i, row in enumerate(lines) if key.search(row)), 0)
            found.append(Diagnostic("E021", f"field {xref.field_path(steps)} of {location} {message}", path, line))
    return found


@dataclass
class Target:
    """One file a binding selects: what loaded, and how it conforms."""
    path: Path
    errors: list[str] = field(default_factory=list)  # E009 messages; empty when conforming
    data: object = None
    loaded: bool = False
    # E010 findings; None when not assessed (no x-ubiq extension, or not conforming).
    integrity: list[Finding] | None = None


@dataclass
class Binding:
    """One `schemas` entry, assessed: the schema, its extension, and its targets."""
    index: int
    spec: SchemaSpec
    error: str | None = None  # the schema or its x-ubiq extension cannot load (E008)
    extension: dict | None = None
    unmatched: list[str] = field(default_factory=list)  # file patterns that matched nothing
    targets: list[Target] = field(default_factory=list)
    scan_errors: list[tuple[str, GlobError]] = field(default_factory=list)


def assess_schemas(index: Index, glossary, *, retain_scan_errors: bool = False) -> list[Binding]:
    """Assess the bindings of `index.config`, reading through `index`. Opt-in scan recovery
    retains targets discovered before failure."""
    cached = index.assessments.get(retain_scan_errors)
    if cached is not None:
        return cached
    cfg = index.config
    bindings: list[Binding] = []
    for position, spec in enumerate(cfg.schemas):
        binding = Binding(position, spec)
        bindings.append(binding)
        try:
            schema, validator = _validator(index, spec.schema)
            if isinstance(schema, dict) and "x-ubiq" in schema:
                validate_spec(schema["x-ubiq"])
                binding.extension = schema["x-ubiq"]
            _annotations(index, spec.schema)
        except (OSError, ValueError, TypeError, SchemaError, Unresolvable, RecursionError) as exc:
            binding.error = str(exc)
            continue
        paths = set()
        for pattern in spec.files:
            matches = set()
            try:
                for path in _selected(index, pattern):
                    matches.add(path)
            except GlobError as exc:
                if not retain_scan_errors:
                    raise
                binding.scan_errors.append((pattern.pattern, exc))
            else:
                if not matches:
                    binding.unmatched.append(pattern.pattern)
            paths.update(matches)
        for path in sorted(paths):
            target = Target(path)
            binding.targets.append(target)
            try:
                target.data, _ = _read(index, path, frontmatter=spec.format == "frontmatter")
                target.loaded = True
                target.errors = [f"{_pointer(e.absolute_path)}: {e.message}"
                                 for e in validator.iter_errors(target.data)]
                if not target.errors and binding.extension is not None:
                    target.integrity = assess_integrity(target.data, binding.extension,
                                                        cfg.root, glossary)
            except (LoadError, OSError, ValueError, TypeError, Unresolvable, RecursionError) as exc:
                target.errors = [f"schema validation failed: {exc}"]
    index.assessments[retain_scan_errors] = bindings
    return bindings


# Fields a schema diagnostic adds to its `ubiq query` JSON: an E005's pattern, or an
# E010 finding's category, kind, and records.
Details = dict[str, Any]


def binding_diagnostics(cfg, binding: Binding) -> list[tuple[Diagnostic, Details]]:
    """The binding's own diagnostics: E008 when its schema cannot load, otherwise E005
    for each file pattern that cannot be scanned and E009 for each that matched nothing."""
    if binding.error is not None:
        return [(Diagnostic("E008", f"schema {binding.spec.schema}: {binding.error}",
                            cfg.root / "ubiq.yaml"), {})]
    return [*((Diagnostic("E005", f"cannot scan schema pattern {pattern}: {error}",
                          Path(error.filename) if error.filename else cfg.root),
               {"pattern": pattern}) for pattern, error in binding.scan_errors),
            *((Diagnostic("E009", f"schema target pattern matched no files: {pattern}",
                          cfg.root / "ubiq.yaml"), {}) for pattern in binding.unmatched)]


def target_diagnostics(target: Target) -> list[tuple[Diagnostic, Details]]:
    """E009 for each way a selected file fails its schema, and E010 for each integrity finding."""
    return [*((Diagnostic("E009", message, target.path), {}) for message in target.errors),
            *((Diagnostic("E010", f.message, target.path),
               {"category": f.category, "kind": f.kind, "records": list(f.records)})
              for f in target.integrity or [])]


def check_schemas(index: Index, glossary, bindings: list[Binding] | None = None) -> list[Diagnostic]:
    """The diagnostics of each binding and of each file it selects (E005, E008, E009, E010)."""
    diagnostics = []
    for binding in assess_schemas(index, glossary) if bindings is None else bindings:
        found = binding_diagnostics(index.config, binding)
        found += [item for target in binding.targets for item in target_diagnostics(target)]
        diagnostics += [diagnostic for diagnostic, _ in found]
    return diagnostics


def declared_inputs(root: Path, bindings: list[Binding]) -> list[Path]:
    """The schema target files and the sources and evidence snapshots their records declare."""
    paths: set[Path] = set()
    for binding in bindings:
        spec = binding.extension
        if spec is None:
            continue
        for target in binding.targets:
            paths.add(target.path)
            if not target.loaded or not isinstance(target.data, dict):
                continue
            for name in [*spec['collections'], spec['domains'], spec['relationships']]:
                records = target.data.get(name)
                if not isinstance(records, list):
                    continue
                for record in records:
                    if not isinstance(record, dict):
                        continue
                    source = record.get('source') if name in spec['collections'] else None
                    if isinstance(source, str) and source.strip():
                        paths.add(root / source)
                    snapshots = record.get('evidence', [])
                    if isinstance(snapshots, dict):
                        snapshots = [snapshots]
                    if isinstance(snapshots, list):
                        for snapshot in snapshots:
                            path = snapshot.get('path') if isinstance(snapshot, dict) else None
                            if isinstance(path, str) and path.strip():
                                paths.add(root / path)
    # validate_checkout retains these lexical paths and also checks resolved targets.
    return sorted(paths)
