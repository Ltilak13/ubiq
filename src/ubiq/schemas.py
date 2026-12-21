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
from .base import (
    FRONTMATTER_RE,
    Diagnostic,
    LoadError,
    display_path,
    load_typed_yaml,
    unique_mapping,
)
from .config import SchemaSpec
from .globs import GlobError
from .integrity import Finding, assess_integrity, validate_spec
from .kinds import IN_NAMESPACE
from .records import normalize
from .scan import SKIP_FIELD_VALUES, Ref

if TYPE_CHECKING:
    from jsonschema.protocols import Validator

    from .index import Index

DIALECT = "https://json-schema.org/draft/2020-12/schema"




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


_LOAD_FAILURES = (OSError, ValueError, TypeError, yaml.YAMLError, RecursionError)


def load_data(path: Path, *, frontmatter: bool = False):
    """Read strict JSON-compatible YAML/JSON, or a Markdown frontmatter mapping.

    Every failure, from reading the file to checking its values, raises `LoadError`. A command
    reads through its index instead (`Entry.data`, `Entry.frontmatter`); this is for scripts.
    """
    try:
        return _parse(path.read_text(encoding="utf-8"), frontmatter, _is_json(path, frontmatter))[0]
    except _LOAD_FAILURES as exc:
        raise LoadError(str(exc)) from exc


def _read(index: Index, path: Path, *, frontmatter: bool) -> tuple[Any, str]:
    """`load_data` through `index`, with the text it parsed: the value is frozen and shared with every reader of the index."""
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
    value = (json.loads(text, object_pairs_hook=unique_mapping) if is_json
             else load_typed_yaml(text))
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


def _schema_data(path: Path, check: bool = False, *, index: Index):
    """`load_data(path)`, read through `index`, so it is parsed once per index and frozen.

    With `check`, the value is also checked against the Draft 2020-12 metaschema, once per
    index (raises `SchemaError`).
    """
    path = Path(path).resolve()
    value = _read(index, path, frontmatter=False)[0]
    if check and path not in index.checked:
        try:
            Draft202012Validator.check_schema(value)
        except SchemaError as exc:  # its location is relative to this file, not the bound schema
            raise SchemaError(f"{path}: {exc}") from exc
        index.checked.add(path)
    return value


BUNDLED = "ubiq-file:"  # prefix of the $defs keys under which load_schema inlines files


def load_schema(path: Path, *, check: bool = False, index: Index):
    """A schema with each relative-file `$ref` inlined, so every reference is same-document.

    `"$ref": "tracking.yaml#/properties/pr"` names a schema file next to this one. Its
    contents are copied to `$defs["ubiq-file:.ubiq/schemas/tracking.yaml"]` (the key is
    the file's repository path) and the reference is
    rewritten to point there; the copied file's own references are rewritten the same way.
    Only files inside the root of `index` can be referenced, and a reference with a scheme (`https:`)
    stays as written, which the validator rejects (E008). With `check`, each file is
    checked against the metaschema, so the bundle conforms to it too. Files are read
    through `index`; the bundle is always a new value the caller may change.
    """
    root = index.config.root.resolve()
    schema = _schema_data(path, check, index=index)
    files: dict[str, Any] = {}

    def key_of(base: Path, target: str) -> str:
        resolved = (base.parent / target).resolve()
        if not resolved.is_relative_to(root) or not resolved.is_file():
            raise ValueError(f"$ref: {target!r} names no schema file inside the repository")
        name = resolved.relative_to(root).as_posix()
        if name not in files:
            files[name] = None  # reserve the key first, so a reference cycle ends
            files[name] = rewrite(_schema_data(resolved, check, index=index), resolved, f"/$defs/{_escape(BUNDLED + name)}")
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


def bound_schema(location: str, index: Index):
    """The selected schema, its reference resolver and validator for a configured location.

    Through `index`, the result is computed once per index and shared."""
    return index.schema(location).bound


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
        return freeze(load_schema(self.index.config.root / filename, check=True, index=self.index))

    @cached_property
    def bound(self):
        """`bound_schema`'s result: the selected schema, its resolver, and its validator."""
        return _bind(self.document, self.location)

    @cached_property
    def annotations(self) -> tuple[xref.Annotation, ...]:
        """The `x-ubiq-ref` annotations of the schema (or fragment)."""
        return _collect(self.document, self.location)

    @cached_property
    def constants(self) -> dict[tuple[xref.Step, ...], str]:
        """The `x-ubiq-constant` reason of each field that declares one; ValueError for a bad one."""
        return _constant_reasons(self.bound[0], self.document)


CONSTANT = "x-ubiq-constant"  # a field's reason for having one value in every record (W018 skips it)


def _constant_reasons(selected, document) -> dict[tuple[xref.Step, ...], str]:
    """Each field path whose schema object declares `x-ubiq-constant`, with its reason.

    The reason sits on the schema object of an object property and is a non-empty string;
    anything else raises ValueError, which the binding reports as E008.
    """
    reasons: dict[tuple[xref.Step, ...], str] = {}
    for steps, node in xref.positions(selected, document):
        if CONSTANT not in node:
            continue
        where = xref.field_path(steps) or "the root"
        if not steps or steps[-1][0] != "key":
            raise ValueError(f"{CONSTANT} at {where}: expected on the schema of an object property")
        reason = node[CONSTANT]
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError(f"{CONSTANT} at {where}: expected a non-empty string that says why "
                             "the field has one value")
        reasons.setdefault(steps, reason.strip())
    return reasons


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


def _constants(index: Index, location: str) -> dict[tuple[xref.Step, ...], str]:
    """The `x-ubiq-constant` reasons of the schema (or fragment) at `location`."""
    return index.schema(location).constants


def readable_annotations(index: Index, location: str) -> tuple[xref.Annotation, ...]:
    """`_annotations`, or none when the schema cannot be read: `check_schemas` reports that (E008)."""
    try:
        return _annotations(index, location)
    except (OSError, ValueError, TypeError, KeyError, RecursionError, SchemaError):
        return ()


def _selected(index: Index, pattern) -> Iterator[Path]:
    """The files a binding pattern selects that no `ignore` glob of `index.config` matches, walked
    through `index`; a failed scan raises GlobError."""
    ignore = index.config.ignore
    return (path for path in pattern.walk(ignore, index=index) if not any(g.matches(path) for g in ignore))


def spec_paths(index: Index, spec) -> list[Path]:
    """The files that the binding `spec` selects, in path order; a pattern that cannot be scanned adds none."""
    paths: set[Path] = set()
    for pattern in spec.files:
        try:
            paths.update(_selected(index, pattern))
        except GlobError:
            continue
    return sorted(paths)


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
        annotations = tuple(a for a in readable_annotations(index, spec.schema) if where is None or where(a))
        if where is not None and not annotations:
            continue
        for path in spec_paths(index, spec):
            try:
                data, text = _read(index, path, frontmatter=frontmatter)
            except LoadError:
                continue
            yield SchemaFile(spec, path, data, text, annotations)


def read_frontmatter(path: Path, index: Index) -> tuple[dict[str, Any], str]:
    """A Markdown file's frontmatter mapping and block, read as `schema_files` reads them.

    The mapping is read-only and shared with every reader of `index`. Raises `LoadError`.
    """
    return _read(index, path, frontmatter=True)


class RecordError(ValueError):
    """A file that `sync.records` selects that cannot be read as its record kind."""


_TYPE_NAMES: dict[type, str] = {str: "string", list: "list", dict: "mapping"}


@dataclass(frozen=True)
class RecordFile:
    """One readable file of a record kind (`goal`, `plan`, `feature`, `decision`).

    `data` is its frontmatter mapping, read-only and shared with `schema_files` and
    every other reader of the index. `frontmatter` is the block it was parsed from, and
    `text` the whole file, so no reader of a record reads the file again. `relative` is
    its path from the repository root, as records show it.
    """
    kind: str
    path: Path
    relative: str
    data: dict[str, Any]
    frontmatter: str
    text: str

    def line(self, *keys: str) -> int:
        """The file line of the field at `keys` (`xref.line_of`)."""
        return xref.line_of(self.frontmatter, keys)

    @classmethod
    def read(cls, kind: str, path: Path, index: Index) -> RecordFile:
        """Read `path` as a `kind` record of the repository of `index`, through `index`; raises `RecordError`."""
        try:
            data, frontmatter = read_frontmatter(path, index)
            relative = display_path(path, index.config.root.resolve(), resolve=True)
            if Path(relative).is_absolute():
                raise ValueError("outside the repository")
        except ValueError as exc:  # a LoadError, or a path outside the repository
            raise RecordError(f"{path}: not a readable {kind} ({exc})") from exc
        text = index.entry(path).text  # read already: the frontmatter was parsed from it
        assert isinstance(text, str)
        return cls(kind, Path(path), relative, data, frontmatter, text)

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


def record_paths(index: Index, kind: str, *, skip_unreadable: bool = False) -> list[Path]:
    """The files that `sync.records` of `index.config` selects as `kind`, in path order, walked
    through `index`.

    A pattern that cannot be scanned raises `RecordError`, or with `skip_unreadable` adds no files.
    """
    cfg = index.config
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
    for path in record_paths(index, kind, skip_unreadable=skip_unreadable):
        try:
            file = RecordFile.read(kind, path, index)
        except RecordError:
            if skip_unreadable:
                continue
            raise
        yield file


def edge_names(index: Index) -> set[str]:
    """The edge and field names that the bound schemas of `index.config` declare with `x-ubiq-ref`."""
    names: set[str] = set()
    for spec in index.config.schemas:
        for annotation in readable_annotations(index, spec.schema):
            names.add(annotation.ref.edge)
            if annotation.steps and annotation.steps[-1][0] == "key":
                names.add(annotation.steps[-1][1])
    return names


def _edge_members(index: Index, member: str) -> dict[str, str]:
    """A text member of each `x-ubiq-ref` annotation that sets it, by edge name; the first wins."""
    values: dict[str, str] = {}
    for spec in index.config.schemas:
        for annotation in readable_annotations(index, spec.schema):
            value = getattr(annotation.ref, member)
            if value:
                values.setdefault(annotation.ref.edge, value)
    return values


def edge_inverses(index: Index) -> dict[str, str]:
    """The phrase each `x-ubiq-ref` edge's target uses for it (`inverse`), by edge name."""
    return _edge_members(index, "inverse")


def edge_providers(index: Index) -> dict[str, str]:
    """The edge that provides each `x-ubiq-ref` edge's targets (`provided_by`), by edge name."""
    return _edge_members(index, "provided_by")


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
    policy = replace(cfg.policies["field"], resolvers=IN_NAMESPACE)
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


def _departs(nodes: list[dict], value: str, data: list[Any], steps: tuple[xref.Step, ...]) -> bool:
    """Whether `value` (JSON) departs from a `default` the schema declares, and a record omits the field.

    A record that omits the field takes the default, so the field has two values across the records:
    the one set, and the default where it is absent.
    """
    defaults = [json.dumps(node["default"], sort_keys=True) for node in nodes if "default" in node]
    if not defaults or value in defaults:
        return False
    *parent, (_, name) = steps
    return any(isinstance(holder, dict) and name not in holder
               for record in data for _, holder in xref.instances(record, tuple(parent)))


def _annotation_line(text: object, steps: tuple[xref.Step, ...]) -> int:
    """The line of the first `x-ubiq-constant` at or after the first line that names the field, or 0."""
    lines = text.splitlines() if isinstance(text, str) else []
    name = re.escape(steps[-1][1])
    key = re.compile(rf'(?:^|[\s{{,])(?:"{name}"|{name})\s*:')
    start = next((i for i, row in enumerate(lines) if key.search(row)), 0)
    return next((i + 1 for i, row in enumerate(lines) if i >= start and CONSTANT in row), 0)


def constant_field_diagnostics(index: Index) -> list[Diagnostic]:
    """W018 for a frontmatter schema field that has one value in every record that sets it.

    A field at any depth counts: `status`, `steps.*.priority`, or `advances[].goal`. Each
    bound file is one record, so two steps of one plan that set `priority` are one record.
    A field that fewer than `constant_fields.min_records` records set is exempt (3 by default),
    and so is one whose schema fixes its
    value (`const` or a one-item `enum`): there, setting the field is the information. A boolean
    that holds its schema `default` is an opt-out flag and is exempt too, and so is a value that departs
    from the schema `default` while a record omits the field: that record takes the default.
    Reported once per binding and field, at the first record that sets it. A field whose schema
    gives an `x-ubiq-constant` reason is exempt; when it has two or more values across the records
    that set it, the reason is stale, and W018 reports it in the schema file at the annotation. A
    schema that cannot load is E008 elsewhere.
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
            reasons = _constants(index, spec.schema)
        except (OSError, ValueError, TypeError, KeyError, RecursionError, SchemaError, Unresolvable):
            continue
        for steps, nodes in fields.items():
            if any(map(_fixed, nodes)):
                continue
            seen = [(file, keys, json.dumps(value, sort_keys=True))
                    for file in files[id(spec)] for keys, value in xref.instances(file.data, steps)]
            records = {file.path for file, _, _ in seen}
            values = {value for _, _, value in seen}
            if steps in reasons:
                if len(values) > 1:
                    path = index.config.root / spec.schema.partition("#")[0]
                    found.append(Diagnostic(
                        "W018", f"field {xref.field_path(steps)} of {spec.schema} has {len(values)} values in "
                        f"the {len(records)} records that set it, so its {CONSTANT} reason is stale; remove "
                        "the annotation", path, _annotation_line(index.entry(path).text, steps)))
                continue
            if len(records) < index.config.constant_min_records or len(values) > 1:
                continue
            file, keys, value = seen[0]
            if _default(nodes, value) or _departs(nodes, value, [f.data for f in files[id(spec)]], steps):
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
        text = index.entry(path).text
        lines = text.splitlines() if isinstance(text, str) else []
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


def assess_schemas(index: Index, glossary) -> list[Binding]:
    """Assess the bindings of `index.config` once per index, reading through `index`. A pattern
    that cannot be scanned keeps its error and the targets found before it failed."""
    if index.assessment is not None:
        return index.assessment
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
            _constants(index, spec.schema)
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
    index.assessment = bindings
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
