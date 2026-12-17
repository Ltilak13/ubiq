"""The `<!-- ubiq:check -->` marker that every author-written structure shares.

A document opts a structure in to checking with one marker word. The `as` attribute says which
structure the marker encloses, and a marker without it encloses a table:

    <!-- ubiq:check as=ordered edge=requires -->
    1. [sessions](features/sessions.md)
    2. [login](features/login.md)
    <!-- /ubiq:check -->

`ATTRIBUTES` lists each structure's attributes in one place, so a structure that joins the scheme
adds an entry here and a module that checks it. A `Structure` finds the blocks of one kind, reads
their attributes, and reports a block it cannot read; the module of each structure compares the
readable ones with the records. A `Names` resolves what an item or a cell calls a record. Ubiq
never rewrites an authored structure, and markers inside fenced code are examples.
"""

from __future__ import annotations

import re
from collections import defaultdict, deque
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

from .blocks import Block, Marker
from .graph import Edge
from .markdown import MD_LINK_RE, local_path
from .records import Glossary, InvalidRecord, Term, shared_fields

if TYPE_CHECKING:
    from .index import Index

# The attributes of each structure besides `as`, which every marker may carry.
ATTRIBUTES: dict[str, tuple[str, ...]] = {
    "table": ("record", "source", "fields", "edges", "complete", "key"),
    "ordered": ("edge", "within", "of", "complete"),
    "tasks": ("field", "done", "within"),
    "outline": ("sections", "files", "level"),
}
FLAGS = ("complete",)  # attributes whose only value is `true`
_EMPHASIS = re.compile(r"^(\*\*|__|`+|\*|_)(.+)\1$")
_NAMED = re.compile(r"`+([^`]+)`+|\*\*([^*]+)\*\*|__([^_]+)__")
Resolve = Callable[[str], Term]

_MARKER = Marker("check", "", "", ("as", *dict.fromkeys(k for keys in ATTRIBUTES.values() for k in keys)),
                 flags=FLAGS)


def _read(text: str) -> Iterator[tuple[str, Block]]:
    """Each marker outside fenced code with the structure it names. A marker that names none, or
    whose attributes could not be read before `as`, is a table's, as before `as` existed."""
    for block in _MARKER.parse(text):
        kind = block.attrs.get("as", "table")
        if kind not in ATTRIBUTES:
            block.problem = block.problem or f"unknown structure as={kind} (use {', '.join(f'as={k}' for k in ATTRIBUTES)})"
            kind = "table"
        elif not block.problem and (stray := next((k for k in block.attrs if k not in ("as", *ATTRIBUTES[kind])), None)):
            block.problem = f"attribute {stray!r} does not apply to as={kind} (it takes {', '.join(ATTRIBUTES[kind])})"
        yield kind, block


@dataclass(frozen=True)
class Structure:
    name: str                       # the value of `as=`
    code: str                       # the warning `check` reports
    label: str                      # names the structure in that warning
    validate: Callable[[dict[str, str]], str] | None = None  # a problem in the attributes, or ""

    def parse(self, text: str) -> list[Block]:
        """The markers of this structure outside fenced code, in document order."""
        found = []
        for kind, block in _read(text):
            if kind == self.name:
                if self.validate and not block.problem:
                    block.problem = self.validate(block.attrs)
                found.append(block)
        return found

    def find(self, docs: Iterable[Path], index: Index) -> Iterator[tuple[Path, Block]]:
        """Each block of this structure in the Markdown files among `docs`, read through `index`."""
        for path in docs:
            if path.suffix.lower() not in (".md", ".markdown"):
                continue
            text = index.entry(path).text
            if not isinstance(text, Exception) and "ubiq:check" in text:
                for block in self.parse(text):
                    yield path, block


def plain(text: str) -> str:
    """Text without the code or emphasis marks around it."""
    text = " ".join(text.split())
    while (wrapped := _EMPHASIS.match(text)):
        text = wrapped[2].strip()
    return text


def texts(value: object) -> list[str] | None:
    """A frontmatter value as the texts a cell or an item compares: one for a scalar, one for each
    list item. None for a mapping, or a list that holds one."""
    def text(item: object) -> str | None:
        if isinstance(item, bool):
            return str(item).lower()
        return None if isinstance(item, dict | list) else " ".join(str(item).split())
    items = [text(item) for item in (value if isinstance(value, list) else [value]) if item is not None]
    return None if None in items else [item for item in items if item]


def named(text: str) -> str:
    """What an item calls its record: its first link, code or bold text, whichever comes first, or
    else its whole line."""
    link = next((m for m in MD_LINK_RE.finditer(text) if m["destination"] is not None and not m["image"]), None)
    mark = _NAMED.search(text)
    if link and (not mark or link.start() < mark.start()):
        return link[0]
    return plain(mark[0]) if mark else plain(text)


def list_items(block: Block, item: re.Pattern[str], other: re.Pattern[str] | None = None) -> list[tuple[int, str]] | None:
    """The line and first-line text (`item`'s first group) of each list item between the markers, or
    None when they hold anything but one list: an indented line or a lazy continuation belongs to its
    item, and a line that `other` matches starts another list."""
    items: list[tuple[int, str]] = []
    blank = False
    for number, line in enumerate(block.body, block.line + 1):
        if not line.strip():
            blank = True
        elif (match := item.match(line)):
            items.append((number, match[1].strip()))
            blank = False
        elif not items or (other and other.match(line)) or (blank and not line.startswith("  ")):
            return None
        else:
            blank = False
    return items or None


def edge_targets(edges: Sequence[Edge]) -> dict[tuple[str, str], set[str]]:
    """The records that each record's edges lead to, by edge kind and by the field that declares it,
    as `ubiq graph --kind` accepts either."""
    targets: dict[tuple[str, str], set[str]] = defaultdict(set)
    for edge in edges:
        for kind in {edge.kind, edge.name or edge.kind}:
            targets[edge.source.qualified, kind].add(edge.target.qualified)
    return targets


def reachable(targets: dict[tuple[str, str], set[str]], start: str, kind: str) -> set[str]:
    """Every record that a path of `kind` edges leads to from `start`, not `start` itself."""
    seen: set[str] = set()
    queue = deque([start])
    while queue:
        for target in targets.get((queue.popleft(), kind), ()):
            if target not in seen:
                seen.add(target)
                queue.append(target)
    return seen


class Names:
    """What a document calls records: a link names the record that its file defines, and a name
    resolves as `ubiq graph` does."""

    def __init__(self, path: Path, resolve: Resolve, glossary: Glossary, lenient: bool = False):
        self.path, self.resolve, self.glossary, self.lenient = path, resolve, glossary, lenient

    def field(self, record: Term, name: str) -> object:
        """The frontmatter value of `name` in `record`'s file, as written."""
        try:
            return shared_fields(record.file, self.glossary.index, self.glossary, self.lenient).get(name)
        except InvalidRecord as exc:
            raise LookupError(f"cannot read {name} of {record.qualified} ({exc})") from exc

    def entries(self, field: str) -> dict[str, object] | None:
        """The mapping that this file's own frontmatter holds under `field`, such as a plan's
        `steps`, or None when it holds none."""
        try:
            mapping = shared_fields(self.path, self.glossary.index, self.glossary, self.lenient).get(field)
        except InvalidRecord:
            return None
        return {str(key): value for key, value in mapping.items()} if isinstance(mapping, dict) else None

    def item(self, text: str, entries: Iterable[str] | None) -> str:
        """What an item names: a record's qualified name, or with `entries` the entry it names."""
        name = named(text)
        if entries is None:
            found = self.records(name)
            if len(found) != 1:
                raise LookupError(f"{name!r} must name one record ({', '.join(t.qualified for t in found) or 'no record'})")
            return found[0].qualified
        link = MD_LINK_RE.match(name)
        name = plain(link["label"]) if link else name
        if name not in entries:
            raise LookupError(f"no entry {name!r} to name")
        return name

    def records(self, cell: str, skip_unrecorded: bool = False) -> list[Term]:
        """The records a cell names: each link by its file, and each other name between commas.
        With `skip_unrecorded`, a link to a file that defines no record names nothing, and the text
        around the links of a cell is prose: only a cell without links is read as names."""
        found = []
        rest = cell
        for link in MD_LINK_RE.finditer(cell):
            if link["destination"] is None:
                continue
            rest = rest.replace(link[0], ",", 1)
            spec = link["destination"]
            file = local_path(self.path, spec)
            fragment = unquote(urlsplit(spec.strip("<>")).fragment)
            terms = self.glossary.at(file.resolve(), fragment) if file else []
            if not terms and skip_unrecorded:
                continue
            if len(terms) != 1:
                names = ", ".join(t.qualified for t in terms) or "no record"
                raise LookupError(f"the link to {spec} must name one record ({names})")
            found.append(terms[0])
        if skip_unrecorded and MD_LINK_RE.search(cell):
            return found
        return found + [self.resolve(name) for name in map(plain, rest.split(",")) if name]

    def source(self, name: str) -> Term:
        """The record that a `source` attribute names: `self` is the record of the table's own file."""
        if name != "self":
            return self.resolve(name)
        terms = self.glossary.at(self.path.resolve())
        if len(terms) != 1:
            raise LookupError(f"source=self needs a file that defines one record, and {self.path.name} "
                              + (f"defines {', '.join(t.qualified for t in terms)}" if terms else "has no record"))
        return terms[0]
