"""The rule every command that writes files follows (spec: Writing commands).

A command collects the files it would change as `Change`s and hands them to `finish`.
Without `--write`, `finish` prints one unified diff and returns 1 when it is not empty and
0 when it is. With `--write`, it writes each changed file and prints `updated: <path>`.
Either way it first refuses a destination outside the repository, so no write, and no
diff of one, follows a symlink or `..` out of the root.
"""
from __future__ import annotations

import difflib
import sys
from dataclasses import dataclass
from pathlib import Path

from .base import display_path


class OutsideRoot(ValueError):
    """A destination that resolves outside the repository."""


@dataclass(frozen=True)
class Change:
    """One file a command would rewrite: its path, its text now, and the text it would get."""

    path: Path
    old: str
    new: str


def relative(path: Path, root: Path) -> str:
    """`path` as the diff and the messages name it: relative to the root, with `/`."""
    return display_path(path, root.resolve(), resolve=True)


def inside(path: Path, root: Path) -> Path:
    """`path`, resolved, or `OutsideRoot` when it lies outside `root`."""
    resolved = path.resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise OutsideRoot(f"{path} resolves outside the repository ({resolved}); not written")
    return resolved


def diff(changes: list[Change], root: Path) -> str:
    """One unified diff from each file as it is (`a/`) to the file the write would leave (`b/`)."""
    out: list[str] = []
    for change in changes:
        if change.old == change.new:
            continue
        name = relative(change.path, root)
        for line in difflib.unified_diff(change.old.splitlines(keepends=True), change.new.splitlines(keepends=True),
                                         f"a/{name}", f"b/{name}"):
            out.append(line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n")
    return "".join(out)


def finish(changes: list[Change], root: Path, write: bool) -> int:
    """Write the changes or print their diff; the exit status the rule gives either run."""
    for change in changes:
        inside(change.path, root)
    changed = [c for c in changes if c.old != c.new]
    if not write:
        sys.stdout.write(diff(changed, root))
        return int(bool(changed))
    for change in changed:
        change.path.write_text(change.new, encoding="utf-8")
        print(f"updated: {relative(change.path, root)}")
    return 0
