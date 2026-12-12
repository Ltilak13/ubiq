"""One pattern language for every path setting.

A pattern is relative to the repository root unless it is absolute. `*`, `?`,
and `[...]` match within one path segment, dotfiles included. `**` matches zero
or more directories. Ignore rules use the same language: `**/node_modules/**`
ignores every copy, and `node_modules/**` only the one at the root.
"""

from __future__ import annotations

import fnmatch
import os
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path, PurePath
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .index import Index


class GlobError(OSError):
    """A directory could not be scanned for a configured pattern."""


_MAGIC = frozenset("*?[")


def _match(parts: tuple[str, ...], pattern: tuple[str, ...]) -> bool:
    """Match path segments. `**` consumes zero or more directories."""
    if not pattern:
        return not parts
    if pattern[0] == "**":
        return _match(parts, pattern[1:]) or bool(parts) and _match(parts[1:], pattern)
    return (bool(parts) and fnmatch.fnmatchcase(parts[0], pattern[0])
            and _match(parts[1:], pattern[1:]))


@dataclass(frozen=True)
class Glob:
    """A compiled pattern: a literal base directory plus the segments after it.

    Splitting at the first wildcard keeps the root literal, so a root path that
    contains `[` or `*` never acts as a pattern, and walks start at the base.
    """
    pattern: str  # as written in the configuration
    base: Path
    tail: tuple[str, ...]

    @classmethod
    def parse(cls, pattern: str, root: Path) -> Glob:
        parts = PurePath(os.path.normpath(pattern)).parts
        cut = next((i for i, part in enumerate(parts) if _MAGIC & set(part)), len(parts))
        base = Path(os.path.normpath(os.path.join(root, *parts[:cut])))
        return cls(pattern, base, parts[cut:])

    def _below(self, path: Path) -> tuple[str, ...] | None:
        """Segments of `path` under the base, or None outside it.

        Compares strings: building a `Path` for every test was the cost of a check.
        """
        base = str(self.base)
        text = os.path.abspath(path)
        if text == base:
            return ()
        prefix = base if base.endswith(os.sep) else base + os.sep
        if not text.startswith(prefix):
            return None
        return tuple(text[len(prefix):].split(os.sep))

    def matches(self, path: Path) -> bool:
        parts = self._below(path)
        return parts is not None and _match(parts, self.tail)

    def covers_dir(self, path: Path) -> bool:
        """Whether every path under the directory `path` matches (`dir/**`)."""
        if not self.tail or self.tail[-1] != "**":
            return False
        parts = self._below(path)
        if parts is None:
            return False
        # `node_modules/x` is covered because its ancestor `node_modules` is.
        return any(_match(parts[:k], self.tail[:-1]) for k in range(len(parts) + 1))

    def walk(self, ignore: Iterable[Glob] = (), prune: bool = True, index: Index | None = None) -> Iterator[Path]:
        """Matching paths under the base. With `prune`, ignored directories are
        not entered; `explain` turns it off to report every ignored candidate.
        Through `index`, directories are listed once per index (`Index.walk`)."""
        if not self.tail:
            if self.base.is_file():
                yield self.base
            return
        ignore = tuple(ignore)
        if prune and any(g.covers_dir(self.base) for g in ignore):
            return
        # Without `**`, a match is exactly len(tail) segments deep.
        max_depth = None if "**" in self.tail else len(self.tail) - 1

        def scan_error(error: OSError) -> None:
            # Optional glob roots can be absent, but an incomplete scan must fail.
            if (isinstance(error, (FileNotFoundError, NotADirectoryError))
                    and error.filename == str(self.base)):
                return
            raise GlobError(error.errno, error.strerror, error.filename) from error

        ancestors: list[str] = []
        walk = os.walk if index is None else index.walk
        for dirpath, dirnames, filenames in walk(self.base, followlinks=True, onerror=scan_error):
            depth = len(Path(dirpath).relative_to(self.base).parts)
            del ancestors[depth:]
            real = os.path.realpath(dirpath)
            if real in ancestors:  # Stop cycles without hiding matching sibling aliases.
                dirnames[:] = []
                continue
            ancestors.append(real)
            if max_depth is not None and depth >= max_depth:
                dirnames[:] = []
            elif prune:
                dirnames[:] = [d for d in dirnames
                               if not any(g.covers_dir(Path(dirpath, d)) for g in ignore)]
            for name in filenames:
                path = Path(dirpath, name)
                if self.matches(path):
                    yield path


def first_match(globs: Iterable[Glob], path: Path) -> Glob | None:
    return next((g for g in globs if g.matches(path)), None)
