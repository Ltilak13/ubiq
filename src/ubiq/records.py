"""Glossary record parsing.

A glossary record is a markdown file with YAML frontmatter defining exactly one term:

    ---
    term: glossary record
    ns: core            # namespace (default "core")
    aliases: [record]   # optional alternate spellings
    id: UB-1            # optional short ID (requirement-style)
    ---

    The definition lives in the body.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from .base import FRONTMATTER_RE, LoadError, load_vocabulary_yaml

if TYPE_CHECKING:
    from .index import Index

DEFAULT_NS = "core"


class InvalidRecord(ValueError):
    """A glossary record that exists but cannot be parsed (reported as E005)."""


@dataclass
class Term:
    term: str
    ns: str
    file: Path
    aliases: list[str] = field(default_factory=list)
    # Words that prose replaces with this term; Vale rejects them (`ubiq terms --format vale-swap`).
    use_instead: list[str] = field(default_factory=list)
    id: str | None = None
    definition: str = ""
    # Term and aliases as written, before normalize: `grill-me` vs `grill me`.
    spellings: list[str] = field(default_factory=list)
    # Set on another repository's records (edges.external): that repository's
    # namespace, such as `b/c` for dependency `c` of dependency `b`.
    repository: str | None = None

    # Optional tracking priority on the record represented by this graph node.
    priority: str = ""
    # The heading slug of a record that an overlay defines on one section of `file`.
    anchor: str = ""

    @property
    def qualified(self) -> str:
        here = f"{self.ns}:{self.term}"
        return f"{self.repository}/{here}" if self.repository else here

    def names(self) -> list[str]:
        # dedupe: an alias that normalizes to the term itself isn't a second claim
        return list(dict.fromkeys([self.term, *self.aliases]))


def normalize(name: str) -> str:
    """Canonical form for matching: lowercase, collapsed whitespace/hyphens.

    A name with a `/` after its last colon is a path, which keeps its `_` and `-`:
    `script:scripts/run_tests.sh` stays as written, and only its `script` prefix
    is normalized."""
    head, colon, tail = name.strip().lower().rpartition(":")
    if "/" in tail:
        return re.sub(r"[\s_-]+", " ", head).strip() + colon + re.sub(r"\s+", " ", tail).strip()
    return re.sub(r"[\s_-]+", " ", name.lower()).strip()


def _parse_lenient(raw: str) -> dict:
    """Line-based `key: value` fallback for frontmatter dialects that aren't strict
    YAML (bare colons or quotes inside titles, etc.). Handles scalars and [a, b] lists."""
    data: dict = {}
    for line in raw.splitlines():
        m = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", line)
        if not m:
            continue
        k, v = m.group(1), m.group(2).strip()
        if v.startswith("[") and v.endswith("]"):
            data[k] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
        else:
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
                v = v[1:-1]
            data[k] = v
    return data


def parse_vocabulary(text: str, lenient: bool = False) -> tuple[dict, str]:
    """(frontmatter, body) of a record's `text`, with `_VocabularyLoader`. The frontmatter is
    empty when `text` has none. Raises InvalidRecord when it cannot be parsed."""
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {}, text
    try:
        meta = load_vocabulary_yaml(m.group(1)) or {}
    except yaml.YAMLError as e:
        if lenient:
            meta = _parse_lenient(m.group(1))
        else:
            raise InvalidRecord(
                f"invalid YAML frontmatter: {str(e).splitlines()[0]}") from e
    if not isinstance(meta, dict):
        raise InvalidRecord("frontmatter must be a mapping")
    return meta, text[m.end():]


def parse_frontmatter(path: Path, *, index: Index) -> tuple[dict, str]:
    """Return (frontmatter dict, body). Empty dict if the file has no frontmatter.

    The file is read and parsed once per index, as its configuration reads frontmatter
    (`Index.vocabulary`), and the frontmatter is the index's read-only value. Raises
    InvalidRecord when the file cannot be read or its frontmatter parsed."""
    result = index.vocabulary(path)
    if isinstance(result, Exception):
        raise InvalidRecord(str(result))  # a fresh one: the cached error must not gather tracebacks
    return result


def _name(value, field: str) -> str:
    """A term or alias as written. `term: [a, b]` or a blank name is E005."""
    if not isinstance(value, str) or not value.strip():
        raise InvalidRecord(f"{field}: expected a nonempty string")
    return value.strip()


def _optional_name(meta: dict, field: str) -> str | None:
    """`id` or `ns` as written; null reads as absent. `id: [a, b]` is E005."""
    value = meta.get(field)
    return None if value is None else _name(value, field)


def _aliases(meta: dict, label: str = "aliases", key: str = "aliases") -> list[str]:
    aliases = meta.get(key) or []
    if isinstance(aliases, str):
        aliases = [aliases]
    if not isinstance(aliases, list):
        raise InvalidRecord(f"{label} must be a string or list")
    return [_name(a, label) for a in aliases]


def _tracking_priority(meta: Mapping[str, Any], fallback: str = "") -> str:
    value = meta.get("priority")
    if value is None:
        return fallback
    return value if isinstance(value, str) else ""


def parse_record(path: Path, term_fields: tuple[str, ...] = ("term",),
                 default_ns: str | None = None,
                 term_from: str | None = None, *, index: Index) -> Term | None:
    """Parse a glossary record. Returns None if no term field is present.

    `term_fields` lets existing repos keep their schema: e.g. ("name", "title")
    treats `name:` (falling back to `title:`) as the term.
    `term_from="stem"` names the record after its file name instead, so every file
    is a record and `term_fields` is unused.
    `default_ns` is used when the file itself has no `ns:` (glob-level overlay).
    The file is read through `index`.
    """
    meta, body = parse_frontmatter(path, index=index)
    if term_from == "stem":
        term = _name(path.stem, "file name")
    else:
        # A null field reads as absent; any other value must be a nonempty string.
        field_name = next((f for f in term_fields if meta.get(f) is not None), None)
        if field_name is None:
            return None
        term = _name(meta[field_name], field_name)
    aliases = _aliases(meta)
    # An empty `ns:` loads as null, which reads as absent.
    ns = _optional_name(meta, "ns") or default_ns or DEFAULT_NS
    return Term(
        term=normalize(term),
        ns=normalize(ns),
        file=path,
        aliases=[normalize(a) for a in aliases],
        use_instead=_aliases(meta, "use_instead", "use_instead"),
        id=_optional_name(meta, "id"),
        definition=body.strip(),
        spellings=[term, *aliases],
        priority=_tracking_priority(meta),
    )


def overlay_onto(term: Term, meta: dict) -> Term:
    """Merge sidecar frontmatter onto a record. Overlay wins for ns/id; aliases union."""
    extra = _aliases(meta, "overlay aliases")
    aliases = list(dict.fromkeys([*term.aliases, *map(normalize, extra)]))
    ns_ = _optional_name(meta, "ns")
    ns = normalize(ns_) if ns_ else term.ns
    id_ = _optional_name(meta, "id") or term.id
    term_name, spellings = term.term, list(term.spellings)
    if meta.get("term") is not None:
        # An overlay `term:` replaces the record's own spelling, which comes first.
        written = _name(meta["term"], "overlay term")
        term_name = normalize(written)
        spellings = [written, *term.spellings[1:]]
    spellings += extra
    use_instead = list(dict.fromkeys([*term.use_instead, *_aliases(meta, "overlay use_instead", "use_instead")]))
    return Term(term=term_name, ns=ns, file=term.file, aliases=aliases, use_instead=use_instead,
                id=id_, definition=term.definition, spellings=spellings,
                priority=_tracking_priority(meta, term.priority), anchor=term.anchor)


def shared_fields(path: Path, index: Index, glossary: Glossary | None = None) -> Mapping[str, Any]:
    """The frontmatter of the file at `path`, as written.

    Non-null overlay sidecar fields win over the record's own; `aliases` union, as in
    `overlay_onto`. Raises InvalidRecord when the frontmatter cannot be read. Read through
    `index`, the index of the repository that holds `path`. Its values are the index's
    read-only ones; change a `copy.deepcopy` of them."""
    sidecar = (glossary.overlay_sources.get(path.resolve())
               if glossary and glossary.overlay_sources else None)
    meta, _ = parse_frontmatter(path, index=index)
    if sidecar is None:
        return meta
    extra, _ = parse_frontmatter(sidecar, index=index)
    merged = dict(meta)
    for key, value in extra.items():
        if value is not None and key not in ("source", "on"):
            merged[key] = (list(dict.fromkeys([*_aliases(meta), *_aliases(extra)]))
                           if key == "aliases" else value)
    return merged


@dataclass
class Glossary:
    terms: list[Term] = field(default_factory=list)
    # normalized name -> list of Terms that claim it (canonical or alias)
    by_name: dict[str, list[Term]] = field(default_factory=dict)
    by_id: dict[str, list[Term]] = field(default_factory=dict)
    # resolved record path -> Terms defined there. Markdown links resolve by
    # destination, so this keeps lookups O(1) instead of a filesystem call per term.
    by_file: dict[Path, list[Term]] = field(default_factory=dict)
    overlay_sources: dict[Path, Path] = field(default_factory=dict)
    # overlay file -> source file, for overlays whose source names a heading
    section_overlays: dict[Path, Path] = field(default_factory=dict)
    invalid: list[tuple[Path, str]] = field(default_factory=list)  # unparseable records
    namespaces: set[str] = field(default_factory=set)
    external: dict[str, Glossary] = field(default_factory=dict)
    # The index the records were read through; the readers of their fields read through it too.
    index: Index = field(kw_only=True, repr=False, compare=False)

    def add_external(self, name: str, glossary: Glossary) -> None:
        self.external[name] = glossary
        for path, terms in glossary.by_file.items():
            self.by_file.setdefault(path, terms)

    def add(self, t: Term) -> None:
        self.terms.append(t)
        self.namespaces.add(t.ns)
        for name in t.names():
            self.by_name.setdefault(name, []).append(t)
        if t.id:
            self.by_id.setdefault(t.id, []).append(t)
        self.by_file.setdefault(t.file.resolve(), []).append(t)

    def split(self, target: str) -> tuple[str | None, str]:
        """`ns:name` when `ns` is a namespace here; otherwise the colon is part
        of the name, so a term such as `ratio:2` stays linkable. `::` is never a
        separator, so `stitch::x` stays one unqualified name."""
        ns, _, name = target.partition(":")
        if not name or name.startswith(":"):
            return None, target
        if normalize(ns) in self.namespaces:
            return normalize(ns), name
        if "/" in ns and normalize(target) not in self.by_name:
            return ns, name
        return None, target

    def at(self, path: Path, fragment: str = "") -> list[Term]:
        """The records a link to resolved `path#fragment` names: the section record
        on that heading if there is one, else the records of the whole file."""
        terms = self.by_file.get(path, [])
        section = [t for t in terms if t.anchor and t.anchor == fragment.lower()]
        return section or [t for t in terms if not t.anchor]

    def resolve(self, name: str, ns: str | None = None) -> list[Term]:
        """All terms matching `name` (optionally restricted to namespace `ns`)."""
        if ns is None:
            ns, name = self.split(name)
        if ns is not None and "/" in ns and normalize(ns) not in self.namespaces:
            dependency, _, namespace = ns.partition("/")
            other = self.external.get(dependency)
            return other.resolve(name, namespace) if other is not None else []
        candidates = self.by_name.get(normalize(name), [])
        if ns is not None:
            ns = normalize(ns)
            candidates = [t for t in candidates if t.ns == ns]
        return candidates


class ConflictingGlossary(ValueError):
    """One source was selected by incompatible glossary rules."""


def _read_overlays(overlay_paths: list[Path], glossary: Glossary, index: Index,
                   ) -> tuple[dict[Path, tuple[Path, dict]], dict[tuple[Path, str], tuple[Path, dict]]]:
    """The overlays by the file they sit on, and by the heading they sit on, with a finding in
    `glossary.invalid` for each one that cannot be read or that duplicates another."""
    overlays: dict[Path, tuple[Path, dict]] = {}
    sections: dict[tuple[Path, str], tuple[Path, dict]] = {}
    seen_overlays: set[Path] = set()
    duplicate_sources: set[Path] = set()
    duplicate_sections: set[tuple[Path, str]] = set()
    for path in overlay_paths:
        if path.resolve() in seen_overlays:
            continue
        seen_overlays.add(path.resolve())
        try:
            meta, _ = parse_frontmatter(path, index=index)
            source = meta.get("source") or meta.get("on")
            if not isinstance(source, str) or not source.strip():
                raise InvalidRecord("overlay source: expected a nonempty path string")
            source, _, heading = source.partition("#")
            try:
                resolved = (index.config.root / source).resolve()
            except (ValueError, OSError, RuntimeError) as exc:
                raise InvalidRecord(f"invalid overlay source path: {exc}") from exc
            if heading:
                key = (resolved, heading.lower())
                if key in sections:
                    duplicate_sections.add(key)
                    raise InvalidRecord(f"duplicate overlays for {resolved}#{heading}: "
                                        f"{sections[key][0]} and {path}")
                sections[key] = (path, meta)
                continue
            if resolved in overlays:
                duplicate_sources.add(resolved)
                raise InvalidRecord(
                    f"duplicate overlays for {resolved}: {overlays[resolved][0]} and {path}")
            overlays[resolved] = (path, meta)
        except InvalidRecord as exc:
            glossary.invalid.append((path, str(exc)))
    for source in duplicate_sources:
        overlays.pop(source, None)
    for key in duplicate_sections:
        sections.pop(key, None)
    return overlays, sections


def _overlay_term(source: Path, term: Term | None, ns: str, meta: dict, index: Index,
                  ref_fields: tuple[str, ...]) -> Term | None:
    """`term` with the overlay `meta` laid on it; None when the overlay only carries document dependencies."""
    if term is None and meta.get("term") is not None:
        written = _name(meta["term"], "overlay term")
        source_fields = shared_fields(source, index)
        term = Term(normalize(written), ns, source, spellings=[written],
                    priority=_tracking_priority(source_fields))
    if term is None:
        if (any(field in meta for field in ref_fields)
                and not any(field in meta for field in ("term", "ns", "aliases", "use_instead", "id"))):
            # Document dependencies are scanned from the sidecar, without a term.
            return None
        raise InvalidRecord(f"overlay source: '{source}' has no defining term")
    return overlay_onto(term, meta)


def assemble_glossary(sources: list[tuple[Path, tuple[str, ...], str | None, str, str | None]],
                      overlay_paths: list[Path], term_fields: tuple[str, ...],
                      *, ref_fields: tuple[str, ...] = (),
                      index: Index) -> Glossary:
    """Build one glossary from discovered sources and sidecar records, read through `index`."""
    glossary = Glossary(index=index)
    overlays, sections = _read_overlays(overlay_paths, glossary, index)
    glossary.overlay_sources = {source: path for source, (path, _) in overlays.items()}

    selected: dict[Path, tuple[tuple[str, ...], str, str | None, str]] = {}
    for path, fields, ns, rule, term_from in sources:
        source = path.resolve()
        settings = (fields, normalize(ns or DEFAULT_NS), term_from)
        previous = selected.get(source)
        if previous:
            if previous[:3] != settings:
                raise ConflictingGlossary(
                    f"conflicting glossary rules for {source}: {previous[3]} and {rule}")
            continue
        selected[source] = (*settings, rule)

    for source, (path, meta) in overlays.items():
        selected.setdefault(source, (term_fields, normalize(str(meta.get("ns") or DEFAULT_NS)),
                                     None, f"overlay {path}"))

    for source, (fields, ns, term_from, _) in selected.items():
        try:
            if source in overlays and not source.is_file():
                raise InvalidRecord(f"overlay source: '{source}' does not exist")
            term = parse_record(source, fields, default_ns=ns, term_from=term_from, index=index)
            if source in overlays:
                _, meta = overlays[source]
                term = _overlay_term(source, term, ns, meta, index, ref_fields)
            if term:
                glossary.add(term)
        except InvalidRecord as exc:
            location = overlays[source][0] if source in overlays else source
            glossary.invalid.append((location, str(exc)))
    for (source, slug), (path, meta) in sections.items():
        try:
            glossary.add(_section_record(source, slug, meta, index))
            glossary.section_overlays[path] = source
        except InvalidRecord as exc:
            glossary.invalid.append((path, str(exc)))
    return glossary


def _section_record(source: Path, slug: str, meta: dict, index: Index) -> Term:
    """The record an overlay defines on one heading of `source`, named after the
    heading unless the overlay sets `term`. `source` is read through `index`."""
    from .markdown import read  # markdown imports this module  # noqa: PLC0415 - markdown imports this module
    try:
        heading = read(source, index).headings.get(slug)
    except LoadError:
        raise InvalidRecord(f"overlay source: '{source}' does not exist") from None
    if heading is None:
        raise InvalidRecord(f"overlay source: '{source}' has no heading '#{slug}'")
    ns = normalize(str(meta.get("ns") or DEFAULT_NS))
    return overlay_onto(Term(normalize(heading), ns, source, spellings=[heading], anchor=slug), meta)
