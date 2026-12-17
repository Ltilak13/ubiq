"""Change review: compare a git baseline with the working tree.

The baseline is the committed tree at `git merge-base <rev> HEAD`. The head is
the working tree, including untracked files. See "Change review" in docs/spec.md.
revision.py resolves the baseline and checks it out.
"""

from __future__ import annotations

import os
import re
import shutil
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from .graph import DEPENDS, Edge
from .records import Term
from .revision import Baseline, git


@dataclass(frozen=True)
class ChangedFile:
    status: str  # added, modified, deleted, renamed
    file: str  # root-relative, head path
    source: str | None = None  # root-relative baseline path of a rename

    def as_json(self) -> dict:
        out = {"status": self.status, "file": self.file}
        return {**out, "from": self.source} if self.source else out


@dataclass
class Side:
    """One built side of a review: records, edges, and what could not be read."""
    name: str  # "head" or "baseline"
    root: Path
    terms: dict[str, Term]  # qualified name -> record, including named dependencies
    owner: Callable[[Path], Term | None]
    edges: Sequence[Edge]
    invalid: dict[str, str]  # root-relative file -> E005 reason
    unread: list[tuple[Path, str]] = field(default_factory=list)
    dependencies: dict[str, str | None] = field(default_factory=dict)
    locations: dict[Path, str] = field(default_factory=dict)

    def rel(self, path: Path) -> str:
        p = path if path.is_absolute() else self.root / path
        p = p.resolve()
        for root, namespace in self.locations.items():
            if p.is_relative_to(root):
                return f"{namespace}/{p.relative_to(root).as_posix()}"
        return str(p.relative_to(self.root)) if p.is_relative_to(self.root) else str(p)


_STATUS = {"A": "added", "C": "added", "M": "modified", "T": "modified",
           "D": "deleted", "R": "renamed"}


def _staged_diff(baseline: Baseline, *args: str) -> str:
    """`git diff --cached <args> <baseline>` with the working tree staged in a throwaway index."""
    top = baseline.toplevel
    index = Path(git(top, "rev-parse", "--git-path", "index").strip())
    index = index if index.is_absolute() else top / index
    with tempfile.TemporaryDirectory(prefix="ubiq-index-") as tmp:
        scratch = Path(tmp) / "index"
        if index.is_file():
            # copy2 keeps the index mtime, which git compares against each entry
            # to find racily clean files (same-size edits within the stat tick).
            shutil.copy2(index, scratch)
        env = {**os.environ, "GIT_INDEX_FILE": str(scratch)}
        git(top, "add", "-A", "--", ".", env=env)
        return git(top, "diff", "--cached", *args, "--no-ext-diff", baseline.commit, env=env)


_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


@dataclass
class ChangedLines:
    """Root-relative path -> changed line numbers, on each side of a change."""
    head: dict[str, set[int]] = field(default_factory=dict)
    baseline: dict[str, set[int]] = field(default_factory=dict)


def changed_lines(baseline: Baseline) -> ChangedLines:
    """The lines each change touches: added and edited lines in the head, removed and
    edited lines in the baseline. A removal with no head lines marks the head lines
    on either side of it, so deleting the body of a definition touches the definition."""
    out = _staged_diff(baseline, "-M", "-U0", "--no-color", "--src-prefix=a/", "--dst-prefix=b/")
    return parse_changed_lines(out, baseline.prefix)


def diff_between(baseline: Baseline, head: str) -> str:
    """The `-U0` diff from the baseline commit to the commit `head`, as `changed_lines` reads it."""
    return git(baseline.toplevel, "diff", "-M", "-U0", "--no-color", "--src-prefix=a/", "--dst-prefix=b/",
               "--no-ext-diff", baseline.commit, head)


def parse_changed_lines(out: str, root_prefix: str) -> ChangedLines:
    """`changed_lines` of a `-U0` diff, for the paths under `root_prefix`."""
    prefix = f"{root_prefix}/" if root_prefix else ""
    found = ChangedLines()
    old: str | None = None
    new: str | None = None

    def local(header: str, mark: str) -> str | None:
        path = header[len(mark):]
        return path[len(prefix):] if path.startswith(prefix) else None

    body = 0  # lines of the current hunk still to skip: their text may look like a header
    for line in out.split("\n"):
        if line.startswith("\\"):
            continue  # "\ No newline at end of file"
        if body:
            body -= 1
        elif line.startswith("--- "):
            old = local(line, "--- a/") if line.startswith("--- a/") else None
        elif line.startswith("+++ "):
            new = local(line, "+++ b/") if line.startswith("+++ b/") else None
        elif (hunk := _HUNK.match(line)):
            start, count = int(hunk[1]), int(hunk[2] if hunk[2] is not None else 1)
            body = count
            if old is not None and count:
                found.baseline.setdefault(old, set()).update(range(start, start + count))
            start, count = int(hunk[3]), int(hunk[4] if hunk[4] is not None else 1)
            body += count
            if new is not None:
                lines = range(start, start + count) if count else (start, start + 1)
                found.head.setdefault(new, set()).update(lines)
    return found


def changed_files(baseline: Baseline) -> list[ChangedFile]:
    """Name-status from the baseline to the working tree, untracked files included.

    A throwaway index stages the working tree so unstaged moves pair as renames;
    the real index is never written.
    """
    out = _staged_diff(baseline, "-M", "--name-status", "-z")
    fields = out.split("\0")
    prefix = f"{baseline.prefix}/" if baseline.prefix else ""

    def local(path: str) -> str | None:
        return path[len(prefix):] if path.startswith(prefix) else None

    found: list[ChangedFile] = []
    i = 0
    while i < len(fields) and fields[i]:
        code = fields[i][0]
        if code in "RC":
            old, new = local(fields[i + 1]), local(fields[i + 2])
            i += 3
            if new is None and old is not None:
                found.append(ChangedFile("deleted", old))
            elif new is not None and code == "R" and old is not None:
                found.append(ChangedFile("renamed", new, old))
            elif new is not None:  # a copy, or a move in from outside the root
                found.append(ChangedFile("added", new))
            continue
        path = local(fields[i + 1])
        i += 2
        if path is not None:
            found.append(ChangedFile(_STATUS.get(code, "modified"), path))
    return sorted(found, key=lambda c: c.file)


@dataclass
class Change:
    record: str
    change: str  # added, deleted, edited, renamed, unknown, dependency
    files: list[str]
    source: str | None = None  # baseline qualified name of a rename

    def starts(self, side: str) -> str | None:
        """The name to walk callers from in that side's graph, if any."""
        if side == "head":
            return None if self.change == "deleted" else self.record
        if self.change == "renamed":
            return self.source
        return self.record if self.change in ("deleted", "unknown", "dependency") else None

    def as_json(self) -> dict:
        out: dict = {"record": self.record, "change": self.change}
        if self.source:
            out["from"] = self.source
        return {**out, "files": self.files}


def classify(files: list[ChangedFile], base: Side, head: Side) -> list[Change]:
    """Changed records, by the changed files each side's records own."""
    head_defines = {head.rel(t.file): q for q, t in head.terms.items()}
    base_defines = {base.rel(t.file): q for q, t in base.terms.items()}
    renamed_to = {c.source: c.file for c in files if c.source}

    owned: dict[str, set[str]] = {}
    unknown: dict[str, set[str]] = {}
    for c in files:
        old = c.source or c.file
        # A record file that one side cannot parse: what that side defines is unknown.
        hidden = ((c.file in head.invalid and base_defines.get(old))
                  or (old in base.invalid and head_defines.get(c.file)))
        if hidden:
            unknown.setdefault(hidden, set()).add(c.file)
            continue
        for side, path, skip in ((head, c.file, "deleted"), (base, old, "added")):
            owner = side.owner(side.root / path) if c.status != skip else None
            if owner is not None and owner.repository is None:
                owned.setdefault(owner.qualified, set()).add(c.file)

    changes: dict[str, Change] = {q: Change(q, "unknown", sorted(f))
                                  for q, f in unknown.items()}
    for q in sorted(owned.keys() - changes.keys()):
        files_ = sorted(owned[q])
        if q in head.terms and q in base.terms:
            changes[q] = Change(q, "edited", files_)
        elif q in head.terms:
            changes[q] = Change(q, "added", files_)
        else:
            changes[q] = Change(q, "deleted", files_)

    # A deleted record whose file (or that file's rename) defines an added record
    # is one rename.
    for q, ch in list(changes.items()):
        if ch.change != "deleted":
            continue
        old_file = base.rel(base.terms[q].file)
        added = changes.get(head_defines.get(renamed_to.get(old_file, old_file), ""))
        if added is not None and added.change == "added":
            del changes[q]
            added.change, added.source = "renamed", q
            added.files = sorted(set(added.files) | set(ch.files))
    for name in sorted(base.dependencies.keys() | head.dependencies.keys()):
        if (name in base.dependencies and name in head.dependencies
                and base.dependencies[name] == head.dependencies[name]):
            continue
        for q in base.terms.keys() | head.terms.keys():
            if q.startswith(name + "/"):
                changes.setdefault(q, Change(q, "dependency", ["ubiq.yaml"]))
    return sorted(changes.values(), key=lambda c: c.record)


def edge_json(e: Edge, side: Side) -> dict:
    return {"kind": e.kind, "source": e.source.qualified, "target": e.target.qualified,
            "file": side.rel(e.file), "line": e.line, "side": side.name}


def affected(changes: list[Change], base: Side, head: Side,
             depth: int | None) -> list[dict]:
    """Records that depend on a changed record, each with its shortest path.

    Breadth-first over incoming invoke and include edges, from every changed
    record at once. Head callers reach added, edited, and renamed records;
    baseline callers reach deleted records and the old names of renamed ones.
    On equal length, the head path wins.
    """
    changed = {c.record for c in changes} | {c.source for c in changes if c.source}
    paths: dict[str, list[tuple[Edge, Side]]] = {}
    for side in (head, base):
        starts = {q for c in changes if (q := c.starts(side.name))}
        incoming: dict[str, list[Edge]] = {}
        for e in side.edges:
            if e.kind in DEPENDS:
                incoming.setdefault(e.target.qualified, []).append(e)
        found: dict[str, list[Edge]] = {q: [] for q in starts}
        frontier, level = sorted(starts), 0
        while frontier and (depth is None or level < depth):
            nxt: dict[str, list[Edge]] = {}
            for target in frontier:
                for e in sorted(incoming.get(target, []),
                                key=lambda e: (e.source.qualified, str(e.file), e.line)):
                    src = e.source.qualified
                    if src in found or src in nxt:
                        continue
                    nxt[src] = [e, *found[target]]
            found.update(nxt)
            frontier, level = sorted(nxt), level + 1
        for q, path in found.items():
            if q in changed or not path or (q in side.terms and side.terms[q].repository is not None):
                continue
            if q not in paths or len(path) < len(paths[q]):
                paths[q] = [(e, side) for e in path]
    return [{"record": q, "via": [edge_json(e, s) for e, s in paths[q]]}
            for q in sorted(paths)]


def incomplete(*sides: Side) -> list[dict]:
    """Missing dependency data on either side: unreadable repositories and E005 files."""
    out = [{"side": s.name, "file": str(repo.resolve()), "reason": reason}
           for s in sides for repo, reason in s.unread]
    out += [{"side": s.name, "file": f, "reason": r}
            for s in sides for f, r in sorted(s.invalid.items())]
    return sorted(out, key=lambda i: (i["side"] != "baseline", i["file"]))


def _order(f: dict) -> tuple:
    return (f["file"], f["line"], f["code"], f["message"])


def compare_findings(base: list[dict], head: list[dict]) -> tuple[list, list, list]:
    """(new, resolved, unchanged). Identity is code, file, and message; identical
    findings pair in line order, so the extra ones are the latest lines."""
    def group(findings: list[dict]) -> dict[tuple, list[dict]]:
        out: dict[tuple, list[dict]] = {}
        for f in sorted(findings, key=_order):
            out.setdefault((f["code"], f["file"], f["message"]), []).append(f)
        return out
    before, after = group(base), group(head)
    new, resolved, unchanged = [], [], []
    for key in before.keys() | after.keys():
        old, now = before.get(key, []), after.get(key, [])
        kept = min(len(old), len(now))
        unchanged += now[:kept]
        new += now[kept:]
        resolved += old[kept:]
    return sorted(new, key=_order), sorted(resolved, key=_order), sorted(unchanged, key=_order)


def summary(new: list[dict], resolved: list[dict], unchanged: list[dict],
            markdown: bool) -> str:
    """Counts, then new and resolved findings. Unchanged findings are only counted."""
    counts = f"{len(new)} new, {len(resolved)} resolved, {len(unchanged)} unchanged"
    lines = [f"**ubiq:** {counts}" if markdown else counts]
    for title, findings in (("New", new), ("Resolved", resolved)):
        if not findings:
            continue
        lines += ["", f"{title}:"] if markdown else []
        for f in findings:
            where = f"{f['file']}:{f['line']}" if f["line"] else f["file"]
            lines.append(f"- `{f['code']}` {where} {f['message']}" if markdown
                         else f"{title.lower()} {where}: {f['code']} {f['message']}")
    return "\n".join(lines)
