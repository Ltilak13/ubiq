"""JSON/YAML catalogs: an inventory of terms that must resolve, and optionally
cover a set of records (every matching record must appear in the inventory).

E006 — catalog entry with no defining record (with `term: path`, no file)
E007 — a record in `cover` is missing from the catalog (with `term: path`, a file)
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

import yaml

from .base import Diagnostic, load_vocabulary_yaml
from .check import reported
from .config import parse_items
from .files import expand
from .kinds import Policy
from .records import Glossary, normalize
from .scan import Ref

if TYPE_CHECKING:
    from .config import CatalogSpec
    from .index import Index


class CatalogError(ValueError):
    """A catalog file that exists but cannot be read (reported as E005)."""


def _dotted(obj, path: str):
    cur = obj
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def _load(path: Path, index: Index):
    """The catalog at `path`, read through `index`."""
    text = index.entry(path).text
    if isinstance(text, Exception):
        raise CatalogError(f"invalid catalog: {str(text).splitlines()[0]}")
    try:
        if path.suffix in {".yaml", ".yml"}:
            return load_vocabulary_yaml(text)
        return json.loads(text)
    except (json.JSONDecodeError, yaml.YAMLError) as e:
        raise CatalogError(f"invalid catalog: {str(e).splitlines()[0]}") from e


def _term_of(item, mode: str) -> str:
    s = str(item).rstrip("/")
    if mode == "basename":
        return Path(s).name
    return s


def _items(spec: CatalogSpec, index: Index) -> tuple[list, bool]:
    """The selected entries, and whether `items` was a JSONPath (strict strings)."""
    if spec.file is None:
        return [], False
    data = _load(spec.file, index)
    segments = parse_items(spec.items)
    if segments is None:
        items = _dotted(data, spec.items)
        if not isinstance(items, list):
            raise CatalogError(f"catalog '{spec.items}' is not an array")
        return items, False
    nodes = [data]
    for key, wild in segments:
        picked = []
        for node in nodes:
            if not isinstance(node, dict) or key not in node:
                continue
            value = node[key]
            if not wild:
                picked.append(value)
            elif isinstance(value, list):
                picked.extend(value)
            else:
                raise CatalogError(f"catalog '{spec.items}' is not an array")
        nodes = picked
    if not nodes:
        raise CatalogError(f"{spec.items} selected no values")
    return nodes, True


def entries(spec: CatalogSpec, index: Index) -> list[dict]:
    """The objects that `items` selects a value from: `workflows[*].file` gives each element of
    `workflows` that is an object. The catalog is read through `index`."""
    segments = parse_items(spec.items)
    if spec.file is None or not segments or segments[-1][1]:
        raise CatalogError(f"catalog '{spec.items}' does not select a member of each entry")
    nodes = [_load(spec.file, index)]
    for key, wild in segments[:-1]:
        picked: list = []
        for node in nodes:
            value = node.get(key) if isinstance(node, dict) else None
            if not wild:
                picked.append(value)
            elif isinstance(value, list):
                picked.extend(value)
        nodes = picked
    found = [node for node in nodes if isinstance(node, dict)]
    if not found:
        raise CatalogError(f"{spec.items} selected no entries")
    return found


def catalog_refs(spec: CatalogSpec, policy: Policy, index: Index,
                 errors: list[str] | None = None) -> list[Ref]:
    """Each inventory value is a catalog ref that must resolve (E006).
    Entries that cannot name a term are appended to `errors` (E005). The catalog is read
    through `index`."""
    refs: list[Ref] = []
    items, jsonpath = _items(spec, index)
    for i, item in enumerate(items):
        if jsonpath:
            if not isinstance(item, str):
                if errors is not None:
                    errors.append(f"{spec.path} items '{spec.items}': selected value is not a string")
                continue
        # bool is an int: a JSON `true` is not a term.
        elif not isinstance(item, (str, int)) or isinstance(item, bool):
            if errors is not None:
                errors.append(f"{spec.items}[{i}]: expected a string or number")
            continue
        raw = str(item)
        name = _term_of(raw, spec.term)
        refs.append(Ref(policy, raw, normalize(name), None, anchor(spec, index.config.root), i + 1,
                        target=name))
    return refs


def anchor(spec: CatalogSpec, root: Path) -> Path:
    """The file a catalog's diagnostics point at: its inventory, or the configuration."""
    return spec.file or root / "ubiq.yaml"


def glob_matches(spec: CatalogSpec, ignore, trace, index: Index) -> tuple[list[Path], list[Diagnostic]]:
    """The files the catalog's globs match, and E005 for each glob that matches none."""
    matched: set[Path] = set()
    diags: list[Diagnostic] = []
    for glob in spec.glob:
        found = expand((glob,), ignore, trace, "catalog", index=index)
        if not found:
            diags.append(Diagnostic("E005", f"catalog glob '{glob.pattern}' matches no file",
                                    anchor(spec, index.config.root)))
        matched.update(found)
    return sorted(matched), diags


def catalog_glob_refs(spec: CatalogSpec, matched: list[Path], root: Path, glossary: Glossary,
                      policy: Policy) -> tuple[list[Ref], list[Diagnostic]]:
    """Each matched file is listed by the records it defines. A file that defines none is E006:
    the glob selects files, so a file with no record has nothing to list."""
    defined: dict[Path, list] = {}
    for term in glossary.terms:
        defined.setdefault(term.file.resolve(), []).append(term)
    where = anchor(spec, root)
    refs: list[Ref] = []
    diags: list[Diagnostic] = []
    for path in matched:
        terms = defined.get(path.resolve())
        if not terms:
            diags += reported(policy, "E006", f"catalog glob match '{_relative(path, root)}' "
                              "defines no record", where)
            continue
        # Named from this repository's own glossary: a dependency's records carry its
        # consumer's prefix in `qualified`, which its own glossary does not resolve.
        local = [f"{term.ns}:{term.term}" for term in terms]
        refs += [Ref(policy, name, normalize(name), None, where, 1, target=name) for name in local]
    return refs, diags


def _relative(path: Path, root: Path) -> str:
    resolved = root.resolve()
    full = path.resolve()
    return full.relative_to(resolved).as_posix() if full.is_relative_to(resolved) else str(path)


def catalog_cover_gaps(refs: list[Ref], file: Path, glossary: Glossary,
                       cover_files: set[Path], policy: Policy) -> list[Diagnostic]:
    """E007: a covered record has no uniquely resolving catalog entry."""
    listed: set[int] = set()
    for ref in refs:
        matches = ref.resolve(glossary)
        if len(matches) == 1:
            listed.add(id(matches[0]))
    cover_res = {p.resolve() for p in cover_files}
    diags: list[Diagnostic] = []
    for t in glossary.terms:
        if t.file.resolve() not in cover_res:
            continue
        if id(t) not in listed:
            diags += reported(policy, "E007",
                              f"'{t.qualified}' not listed in catalog {file.name}", file)
    return diags


def catalog_path_gaps(spec: CatalogSpec, cover_files: set[Path], policy: Policy,
                      errors: list[str], index: Index, matched: Sequence[Path] = ()) -> list[Diagnostic]:
    """`term: path`: each entry names a repository file (E006 at the entry's line when it
    does not exist), and each file matching `cover` must be listed (E007).
    Entries that are not strings are appended to `errors` (E005). The catalog is read
    through `index`."""
    items, _ = _items(spec, index)
    if spec.file is None:
        lines: list[str] = []
    else:
        text = index.entry(spec.file).text
        assert isinstance(text, str)  # `_items` has read it
        lines = text.splitlines()
    root = index.config.root.resolve()
    listed: set[Path] = {p.resolve() for p in matched}
    diags: list[Diagnostic] = []
    at = 0
    for i, item in enumerate(items):
        if not isinstance(item, str):
            errors.append(f"{spec.items}[{i}]: expected a string")
            continue
        # Entries come in document order, so each is searched for after the one before.
        at = next((n for n in range(at, len(lines)) if item in lines[n]), at)
        path = (root / item).resolve()
        if path.is_relative_to(root) and path.is_file():
            listed.add(path)
        else:
            diags += reported(policy, "E006", f"catalog entry '{item}' names no file", anchor(spec, root), at + 1)
    for path in sorted(p.resolve() for p in cover_files):
        if path not in listed:
            diags += reported(policy, "E007", f"'{path.relative_to(root).as_posix()}' not listed "
                              f"in catalog {anchor(spec, root).name}", anchor(spec, root))
    return diags
