"""File and path helpers that the rules and commands share.

`display_path` names a file relative to the repository root when it is inside it.
`expand` lists the files a set of globs selects, `close_docs` follows the in-repo
links from a set of documents, and `installed` lists the files `edges.install`
places. `fail` reports a command's error the same way everywhere. A `ScanTrace` records why each file was read, for `ubiq explain`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from .globs import Glob, first_match
from .scan import file_link_targets

if TYPE_CHECKING:
    from .config import Config
    from .index import Index


def fail(message: str, as_json: bool = False, code: int = 1) -> int:
    """Report an error and return its exit code: `error: MESSAGE` on stderr, or with JSON
    `{"error": MESSAGE}` on stdout, where the caller reads the result."""
    if as_json:
        print(json.dumps({"error": message}))
    else:
        print(f"error: {message}", file=sys.stderr)
    return code


def display_path(path: Path, root: Path, *, resolve: bool = False) -> str:
    """`path` relative to `root` with POSIX separators when it is inside `root`, else `path` as given.

    With `resolve`, `path` is resolved first and `root` is used as given. A link that leads
    outside `root` shows its real location. So does every path under a `root` reached through a
    symlink, because the resolved path is not inside the unresolved `root`.
    """
    if resolve:
        path = path.resolve()
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)


class ScanTrace:
    """Discovery evidence collected only when requested by explain."""

    def __init__(self, root: Path):
        self.root = root
        self.files: dict[str, dict] = {}
        self.unmatched: list[dict] = []

    def record(self, path: Path, role: str, *, pattern: str | None = None,
               source: Path | None = None, ignored_by: str | None = None):
        name = display_path(path.resolve(), self.root)
        item = self.files.setdefault(name, {
            "file": name, "included": False, "historical": False,
            "exists": path.is_file(), "scanned": False, "reasons": []})
        reason = {"kind": role}
        if pattern is not None:
            reason["pattern"] = pattern
        if source is not None:
            reason["from"] = display_path(source.resolve(), self.root)
        if ignored_by is not None:
            reason["ignored_by"] = ignored_by
        else:
            item["included"] = True
            item["historical"] |= role == "historical"
        if reason not in item["reasons"]:
            item["reasons"].append(reason)

    def result(self) -> dict:
        files = sorted(self.files.values(), key=lambda item: item["file"])
        for item in files:
            item["reasons"].sort(key=lambda reason: json.dumps(reason, sort_keys=True))
        return {"files": files, "unmatched": sorted(
            self.unmatched, key=lambda item: (item["kind"], item["pattern"]))}


def _ignored(path: Path, ignore: tuple[Glob, ...]) -> str | None:
    rule = first_match(ignore, path)
    return rule.pattern if rule else None


def expand(globs: tuple[Glob, ...], ignore: tuple[Glob, ...],
           trace: ScanTrace | None = None, role: str = "docs", index: Index | None = None) -> list[Path]:
    """The files `globs` match that `ignore` does not, recorded in `trace` when given, listing
    directories through `index` when given."""
    out: set[Path] = set()
    for glob in globs:
        matched = False
        # explain reports every ignored candidate, so it walks ignored directories.
        for path in glob.walk(ignore, prune=trace is None, index=index):
            if not path.is_file():
                continue
            matched = True
            ignored = _ignored(path, ignore)
            if trace is not None:
                trace.record(path, role, pattern=glob.pattern, ignored_by=ignored)
            if ignored is None:
                out.add(path)
        if not matched and trace is not None:
            item = {"kind": role, "pattern": glob.pattern}
            if item not in trace.unmatched:
                trace.unmatched.append(item)
    return sorted(out)


def close_docs(root: Path, seeds: list[Path], ignore: tuple[Glob, ...],
               trace: ScanTrace | None = None, *, agent_imports: bool = False,
               index: Index | None = None) -> list[Path]:
    """Follow existing in-repo links while recording all encountered reasons; each
    document is read through `index`."""
    from .schemas import LoadError  # schemas imports this module through check
    seen = {path.resolve() for path in seeds}
    queue = sorted(seen)
    while queue:
        path = queue.pop()
        try:
            linked = file_link_targets(path, root, agent_imports=agent_imports, index=index)
        except LoadError:
            continue
        for target in linked:
            key = target.resolve()
            ignored = _ignored(target, ignore)
            if trace is not None:
                trace.record(target, "link", source=path, ignored_by=ignored)
            if ignored is not None or key in seen:
                continue
            seen.add(key)
            queue.append(target)
    return sorted(seen, key=str)


def installed(cfg: Config, index: Index | None = None) -> list[Path]:
    """The files `edges.install` places once the repository is installed, walked through `index` when given."""
    return expand(cfg.edges.install, cfg.ignore, None, "install", index)
