"""A Mermaid flowchart of the path catalog: feature, then workflow file, then the records it reads.

A document keeps the diagram between `<!-- ubiq:graph view=workflows -->` markers, and `ubiq check`
reports W009 when it differs from the catalog (`mermaid.check`). Each catalog entry draws an arrow
from every feature in `implements` to its file, and from its file to every record in `reads`.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from . import catalog
from .config import InvalidConfig
from .mermaid import label, single_line

if TYPE_CHECKING:
    from .index import Index

_UNSAFE = re.compile(r"[^A-Za-z0-9_]")


def _names(value, prefix: str = "") -> list[str]:
    return [f"{prefix}{name}" for name in value if isinstance(name, str)] if isinstance(value, list) else []


def _count(n: int, noun: str) -> str:
    return f"{n} {noun}{'' if n == 1 else 's'}"


def render(index: Index) -> list[str]:
    """The `flowchart LR` of the repository's path catalog, read through `index`.

    Only a file with a feature or a record to draw is a node; `accDescr` counts the rest.
    Raises InvalidConfig when no catalog lists files (`term: path`) or it cannot be read.
    """
    specs = [spec for spec in index.config.catalogs if spec.term == "path"]
    if len(specs) != 1:
        raise InvalidConfig(f"the workflows diagram needs exactly one catalog with `term: path`, found {len(specs)}")
    try:
        found = catalog.entries(specs[0], index)
    except catalog.CatalogError as exc:
        raise InvalidConfig(str(exc)) from exc
    arrows: set[tuple[str, str]] = set()
    files: set[str] = set()
    plain = 0
    for entry in found:
        path = entry.get("file")
        if not isinstance(path, str):
            continue
        features = _names(entry.get("implements"), "feature:")
        reads = entry.get("reads")
        records = [name for ns, names in sorted(reads.items()) for name in _names(names, f"{ns}:")] \
            if isinstance(reads, dict) else []
        if not features and not records:
            plain += 1
            continue
        files.add(path)
        arrows.update((feature, path) for feature in features)
        arrows.update((path, record) for record in records)
    names = sorted({name for arrow in arrows for name in arrow})
    ids: dict[str, str] = {}
    for name in names:
        base = _UNSAFE.sub("_", name)
        ids[name] = next(c for c in (base, *(f"{base}_{n}" for n in range(2, len(names) + 2)))
                         if c not in ids.values())
    sources = sorted({a for a, _ in arrows if a not in files})
    reads_ = sorted({b for _, b in arrows if b not in files})
    description = (f"{_count(len(files), 'file')}, {_count(len(sources), 'feature')}, and "
                   f"{_count(len(reads_), 'record')}, joined by {_count(len(arrows), 'arrow')}.")
    if plain:
        description += f" {_count(plain, 'more file')} {'names' if plain == 1 else 'name'} neither."
    lines = ["flowchart LR", "  accTitle: Features, the files that implement them, and the records they read",
             f"  accDescr: {single_line(description)}"]
    lines += [f'  {ids[name]}["{label(name)}"]' for name in names]
    lines += [f"  {ids[a]} --> {ids[b]}" for a, b in sorted(arrows)]
    return lines
