"""One command's view of a repository's files, each read and parsed once (decision 0017).

`build` makes one `Index` for each repository in the composition and keeps it on the
`Build`, so every rule reads through the index of the build it receives. `check` and the
sync accept a shared `index=`. There is no module-level cache: the next command makes a
new index, so an index never has to notice an edit, and it never sees the writes of its
own command.

`Index.entry` returns the same `Entry` for the same resolved path, and each view of an
entry is computed on first use and kept. A view never raises: a file that cannot be read
or parsed gives its `LoadError` as the result, the same one every time. Parsed values
are shared by every reader, so they are frozen: a change raises `TypeError`, and
`copy.copy` and `copy.deepcopy` give plain copies that the caller can change.
"""

from __future__ import annotations

import ast
import os
from collections.abc import Callable, Iterator
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import records, schemas
from .base import LoadError
from .markdown import Document

if TYPE_CHECKING:
    from .config import Config


def _read_only(self, *_args, **_kwargs):
    raise TypeError("a shared parsed value is read-only; change a copy.deepcopy of it")


class FrozenDict(dict):
    """A `dict` that raises `TypeError` on any change, so validators still see a mapping."""
    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = __ior__ = _read_only

    def __copy__(self):
        return dict(self)

    def __deepcopy__(self, memo):
        return {key: _thaw(value, memo) for key, value in self.items()}


class FrozenList(list):
    """A `list` that raises `TypeError` on any change, so validators still see an array."""
    __setitem__ = __delitem__ = __iadd__ = __imul__ = append = clear = extend = insert = pop = \
        remove = reverse = sort = _read_only

    def __copy__(self):
        return list(self)

    def __deepcopy__(self, memo):
        return [_thaw(value, memo) for value in self]


def _failure(exc: BaseException) -> LoadError:
    """`exc` as the index's one error type; `__cause__` keeps the original for its details."""
    error = LoadError(str(exc))
    error.__cause__ = exc
    return error


def _thaw(value: Any, memo: dict) -> Any:
    return value.__deepcopy__(memo) if isinstance(value, (FrozenDict, FrozenList)) else value


def freeze(value: Any) -> Any:
    """`value` with each mapping and list replaced by a read-only one; scalars are immutable already."""
    if isinstance(value, dict):
        return FrozenDict((key, freeze(item)) for key, item in value.items())
    if isinstance(value, list):
        return FrozenList(freeze(item) for item in value)
    return value


class Entry:
    """One file of the repository; see the module docstring."""

    def __init__(self, path: Path):
        self.path = path  # resolved

    @cached_property
    def raw(self) -> bytes | LoadError:
        """The file's bytes, as stored: what a digest of the file hashes."""
        try:
            return self.path.read_bytes()
        except OSError as exc:
            return _failure(exc)

    @cached_property
    def text(self) -> str | LoadError:
        """The file's contents as UTF-8, with each line ending read as `\n`, as `Path.read_text` reads them."""
        if isinstance(self.raw, LoadError):
            return self.raw
        try:
            return self.raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        except ValueError as exc:
            return _failure(exc)

    def _typed(self, frontmatter: bool) -> tuple[Any, str] | LoadError:
        if isinstance(self.text, LoadError):
            return self.text
        try:
            value, text = schemas._parse(self.text, frontmatter, schemas._is_json(self.path, frontmatter))
        except schemas._LOAD_FAILURES as exc:
            return LoadError(str(exc))
        return freeze(value), text

    @cached_property
    def frontmatter(self) -> tuple[FrozenDict, str] | LoadError:
        """The frontmatter mapping with JSON types (`schemas.load_data(frontmatter=True)`), and its block."""
        return self._typed(True)

    def _vocabulary(self, lenient: bool) -> tuple[FrozenDict, str] | LoadError:
        if isinstance(self.text, LoadError):
            return LoadError(f"cannot read record: {self.text}")
        try:
            meta, body = records.parse_vocabulary(self.text, lenient)
        except records.InvalidRecord as exc:
            return LoadError(str(exc))
        return freeze(meta), body

    @cached_property
    def vocabulary(self) -> tuple[FrozenDict, str] | LoadError:
        """The frontmatter mapping with every scalar as written (`records.parse_frontmatter`),
        and the body after it."""
        return self._vocabulary(False)

    @cached_property
    def lenient_vocabulary(self) -> tuple[FrozenDict, str] | LoadError:
        """`vocabulary`, with the line-based fallback for frontmatter that is not strict YAML."""
        strict = self.vocabulary
        return strict if not isinstance(strict, LoadError) else self._vocabulary(True)

    @cached_property
    def document(self) -> Document | LoadError:
        """The file as a Markdown `Document`. A `Document` is not frozen: no reader may change one."""
        return self.text if isinstance(self.text, LoadError) else Document(self.text)

    @cached_property
    def syntax(self) -> ast.Module | LoadError:
        """The file parsed as Python source. The tree is not frozen: no reader may change it.
        A `SyntaxError` stays as the error's `__cause__`, with its line."""
        if isinstance(self.text, LoadError):
            return self.text
        try:
            return ast.parse(self.text.removeprefix("\ufeff"), filename=str(self.path))
        except (SyntaxError, ValueError, RecursionError) as exc:
            return _failure(exc)

    @cached_property
    def data(self) -> tuple[Any, str] | LoadError:
        """The whole file as JSON-compatible data (`schemas.load_data`), and its text."""
        return self._typed(False)


class Index:
    """The files one command reads from one repository; see the module docstring."""

    def __init__(self, config: Config):
        self.config = config
        self._entries: dict[Path, Entry] = {}
        # `schemas.assess_schemas`, once per index and `retain_scan_errors`.
        self.assessments: dict[bool, list[schemas.Binding]] = {}
        self._schemas: dict[str, schemas.Schema] = {}
        self._listings: dict[str, tuple[tuple[str, ...], tuple[str, ...], frozenset[str]] | OSError] = {}
        self.checked: set[Path] = set()  # schema files that passed the metaschema

    def walk(self, top: str | os.PathLike[str], *, followlinks: bool = False,
             onerror: Callable[[OSError], None] | None = None) -> Iterator[tuple[str, list[str], list[str]]]:
        """`os.walk(top, followlinks=followlinks, onerror=onerror)`, top-down, over directory
        listings read once per index, so every walk of a command shares one walk of the tree.

        As with `os.walk`, the caller may prune the `dirnames` list it is given. A directory that
        cannot be listed is passed to `onerror` as the same `OSError` each time."""
        stack = [os.fspath(top)]
        while stack:
            directory = stack.pop()
            listing = self._listing(directory)
            if isinstance(listing, OSError):
                if onerror is not None:
                    onerror(listing)
                continue
            dirs, files, links = listing
            dirnames = list(dirs)
            yield directory, dirnames, list(files)
            stack.extend(os.path.join(directory, name) for name in reversed(dirnames)
                         if followlinks or name not in links)

    def _listing(self, directory: str):
        """(directory names, other names, symlinked directory names) in `directory`, or its error."""
        if directory not in self._listings:
            try:
                dirs: list[str] = []
                files: list[str] = []
                links: set[str] = set()
                with os.scandir(directory) as entries:
                    for entry in entries:
                        try:
                            is_dir = entry.is_dir()
                        except OSError:
                            is_dir = False
                        (dirs if is_dir else files).append(entry.name)
                        try:
                            if is_dir and entry.is_symlink():
                                links.add(entry.name)
                        except OSError:  # as os.walk: then it is walked into
                            pass
                self._listings[directory] = (tuple(dirs), tuple(files), frozenset(links))
            except OSError as exc:
                self._listings[directory] = exc
        return self._listings[directory]

    def schema(self, location: str) -> schemas.Schema:
        """The one `Schema` for a configured location (`file.json#fragment`): loaded, bundled,
        and metaschema-checked once per index."""
        if location not in self._schemas:
            self._schemas[location] = schemas.Schema(self, location)
        return self._schemas[location]

    def vocabulary(self, path: Path) -> tuple[FrozenDict, str] | LoadError:
        """The vocabulary of `path` as the configuration's `frontmatter` setting reads it:
        `Entry.lenient_vocabulary` when it is `lenient`, else `Entry.vocabulary`."""
        entry = self.entry(path)
        return entry.lenient_vocabulary if self.config.lenient else entry.vocabulary

    def entry(self, path: Path) -> Entry:
        """The one `Entry` for `path`, keyed by its resolved path."""
        resolved = Path(path).resolve()
        if resolved not in self._entries:
            self._entries[resolved] = Entry(resolved)
        return self._entries[resolved]
