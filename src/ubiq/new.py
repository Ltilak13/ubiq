"""`ubiq new PATH`: write a stub record from the schema bound to PATH.

The `schemas` bindings already say which schema governs a path, so the stub's
required fields come from there and no kind has to be named or registered.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

import yaml

from .config import Config, SchemaSpec
from .index import Index
from .schemas import bound_schema

_PLACEHOLDER = "TODO"
_EMPTY: dict[str, Any] = {"integer": 0, "number": 0, "boolean": False, "array": [], "object": {}, "null": None}


class NewError(ValueError):
    """The stub cannot be written: no single binding selects the path, or it exists."""


def binding_for(cfg: Config, path: Path) -> SchemaSpec:
    """The one `schemas` entry whose file patterns select `path`."""
    found = [spec for spec in cfg.schemas if any(glob.matches(path) for glob in spec.files)]
    if len(found) != 1:
        names = ", ".join(spec.schema for spec in found) or "none"
        raise NewError(f"expected one schema binding for {path.name}, found {len(found)} ({names})")
    return found[0]


def _value(name: str, schema: Any, resolver, stem: str) -> Any:
    """A starting value for one required field: a declared one, else a visible placeholder."""
    while isinstance(schema, dict) and "$ref" in schema and not {"const", "default", "enum"} & schema.keys():
        schema = {**resolver.lookup(schema["$ref"]).contents,
                  **{key: value for key, value in schema.items() if key != "$ref"}}
    if not isinstance(schema, dict):
        return _PLACEHOLDER
    for key in ("const", "default"):
        if key in schema:
            return schema[key]
    if schema.get("enum"):
        return schema["enum"][0]
    kind = schema.get("type")
    kind = kind[0] if isinstance(kind, list) and kind else kind
    if kind in _EMPTY:
        return copy.deepcopy(_EMPTY[kind])  # a shared list would be written as a YAML alias
    # A record is usually named after its file; a numeric order prefix is not part of the name.
    return re.sub(r"^\d+-", "", stem) if name in ("name", "term") else _PLACEHOLDER


def stub(index: Index, path: Path) -> tuple[str, list[str]]:
    """The stub text for `path` and what the schema still rejects in it; the schema is read
    through `index`."""
    cfg = index.config
    spec = binding_for(cfg, path)
    schema, resolver, validator = bound_schema(cfg.root, spec.schema, index)
    properties = schema.get("properties", {})
    # `skills/demo/SKILL.md` is named by its directory, not by the fixed file name.
    stem = path.parent.name if path.stem.isupper() else path.stem
    data = {name: _value(name, properties.get(name), resolver, stem) for name in schema.get("required", [])}
    todo = sorted(f"{'.'.join(map(str, error.absolute_path)) or '(record)'}: {error.message}"
                  for error in validator.iter_errors(data))
    if spec.format == "frontmatter":
        text = f"---\n{yaml.safe_dump(data, sort_keys=False)}---\n\n# {stem}\n"
    elif path.suffix == ".json":
        text = json.dumps(data, indent=2) + "\n"
    else:
        text = yaml.safe_dump(data, sort_keys=False)
    return text, todo


def write(index: Index, path: Path) -> list[str]:
    """Create the stub. An existing file is never overwritten."""
    text, todo = stub(index, path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8") as handle:
            handle.write(text)
    except FileExistsError:
        raise NewError(f"{path.name} already exists") from None
    return todo
