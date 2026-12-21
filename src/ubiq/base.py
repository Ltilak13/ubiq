"""The leaf types and loaders that every other module may import (decision 0017).

This module imports nothing from `ubiq` but `kinds`, which has no imports of its own at load,
so the modules that need a `LoadError`, a `Diagnostic`, the frontmatter pattern, or a YAML
loader import it at load, and no function-level import is needed to break a cycle.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from .kinds import Severity

FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.DOTALL)


class LoadError(ValueError):
    """A data file that `load_data` cannot read or parse as JSON-compatible data."""


class GherkinMissing(ImportError):
    """The Gherkin parser, an optional extra (`ubiq[gherkin]`), is not installed."""


def display_path(path: Path, root: Path, *, resolve: bool = False) -> str:
    """`path` relative to `root` with POSIX separators when it is inside `root`, else `path` as given.

    With `resolve`, `path` is resolved first and `root` is used as given. A link that leads
    outside `root` shows its real location. So does every path under a `root` reached through a
    symlink, because the resolved path is not inside the unresolved `root`.
    """
    if resolve:
        path = path.resolve()
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)


@dataclass
class Diagnostic:
    code: str
    message: str
    file: Path
    line: int = 0
    # ERROR or WARN, the type reference policies use; unset takes the code letter's default.
    severity: Severity | None = None

    def __post_init__(self):
        if self.severity is None:
            self.severity = Severity.ERROR if self.code.startswith("E") else Severity.WARN

    @property
    def is_error(self) -> bool:
        return self.severity is Severity.ERROR

    @property
    def label(self) -> str:
        """The severity as reports name it: `error` or `warning`."""
        return "error" if self.is_error else "warning"

    def render(self) -> str:
        loc = f"{self.file}:{self.line}" if self.line else str(self.file)
        # Configuration can move a code off its letter's default; say so next to it.
        note = f" ({self.label})" if self.is_error != self.code.startswith("E") else ""
        return f"{loc}: {self.code}{note} {self.message}"

    def as_json(self, root: Path) -> dict:
        """The JSON form of a diagnostic in every report; a file inside `root` is relative to it."""
        return {"code": self.code, "message": self.message, "file": display_path(self.file, root),
                "line": self.line, "severity": self.label}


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
    return unique_mapping(pairs)


def unique_mapping(pairs):
    result = {}
    for key, value in pairs:
        if not isinstance(key, str):
            raise TypeError("object keys must be strings")
        if key in result:
            raise ValueError(f"duplicate object key: {key}")
        result[key] = value
    return result


_TypedLoader.add_constructor("tag:yaml.org,2002:map", _mapping)


def load_typed_yaml(text: str):
    """Parse YAML with JSON scalar types, string keys, and no duplicate keys."""
    return yaml.load(text, Loader=_TypedLoader)


class _VocabularyLoader(_BaseLoader):
    """SafeLoader that keeps scalars as written.

    Vocabulary is text: `term: No`, `id: 007`, and `id: 1.10` must not become
    False, 7, and 1.1 (YAML 1.1 implicit typing). Null and merge keys still
    resolve, so an empty field reads as absent.
    """


_KEEP_IMPLICIT = {"tag:yaml.org,2002:null", "tag:yaml.org,2002:merge"}
_VocabularyLoader.yaml_implicit_resolvers = {
    first: [(tag, regexp) for tag, regexp in resolvers if tag in _KEEP_IMPLICIT]
    for first, resolvers in _BaseLoader.yaml_implicit_resolvers.items()
}


MISSING: Any = object()  # `field_at` found no value


def field_at(fields: Mapping[str, Any], fragment: str) -> Any:
    """The value a field link's fragment names in `fields`, or MISSING.

    A top-level field named by the whole fragment wins. Otherwise the fragment is a dotted
    path into nested maps. A key may contain dots, so at each level the longest key that
    is a prefix of the rest, followed by a dot or the end, is taken. A path does not
    index a list. The caller has already let a heading or HTML anchor win.
    """
    if fragment in fields:
        return fields[fragment]
    node: Any = fields
    rest = fragment
    while rest:
        if not isinstance(node, Mapping):
            return MISSING
        keys = [k for k in node if rest == k or rest.startswith(f"{k}.")]
        if not keys:
            return MISSING
        key = max(keys, key=len)
        node, rest = node[key], rest[len(key) + 1:]
    return node


def load_vocabulary_yaml(text: str):
    """Parse record, overlay, reference-field, and catalog YAML without type coercion."""
    return yaml.load(text, Loader=_VocabularyLoader)
