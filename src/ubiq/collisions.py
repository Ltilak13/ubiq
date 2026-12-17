"""`ubiq impact --collisions`: open pull requests that touch the same feature, symbol, or diagnostic code.

Each open pull request has a footprint: the features it involves directly (feature_impact.py), the
symbols whose definition or sidecar entry it changes, and the diagnostic codes it adds, either to a
feature record's `codes` or as a `Code('X000', ...)` entry in the diff. Two pull requests collide
when their footprints share an item. A pull request that contains the other's head is stacked on
it and does not collide with it. See "Pull request collisions" in docs/spec.md.
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from . import feature_impact, review
from .base import display_path
from .build import build
from .config import InvalidConfig, load_config
from .github import GitHub, Pull, Transport, urllib_transport
from .globs import GlobError
from .interactions import derive, feature_facts
from .records import ConflictingGlossary
from .revision import Baseline, RevisionError, checkout, git, resolve_baseline
from .sync import SyncError

KINDS = ("code", "feature", "symbol")  # the order a report lists the shared items in
_CODE_ENTRY = re.compile(r"^\+\s*Code\(\s*['\"]([A-Z][0-9]{3})['\"]", re.MULTILINE)
_UNREADABLE = (RevisionError, InvalidConfig, ConflictingGlossary, GlobError, OSError)


@dataclass(frozen=True)
class Footprint:
    """What one open pull request changes: feature records, symbol ids, and new diagnostic codes."""
    number: int
    features: frozenset[str] = frozenset()
    symbols: frozenset[str] = frozenset()
    codes: frozenset[str] = frozenset()

    def items(self) -> dict[str, frozenset[str]]:
        return {"code": self.codes, "feature": self.features, "symbol": self.symbols}


@dataclass(frozen=True)
class Collision:
    """Two pull requests, `first` the lower number, and one item both change."""
    first: int
    second: int
    kind: str  # code, feature, or symbol
    item: str

    def as_json(self) -> dict:
        return {"pulls": [self.first, self.second], "kind": self.kind, "item": self.item}


def collide(prints: Iterable[Footprint], stacked: Callable[[int, int], bool] = lambda a, b: False
            ) -> list[Collision]:
    """Each item that two footprints share, once per pair, sorted by pair, kind, and item.

    `stacked(a, b)` says that one pull request is built on the other, which then do not collide."""
    ordered = sorted(prints, key=lambda p: p.number)
    found: list[Collision] = []
    for i, a in enumerate(ordered):
        for b in ordered[i + 1:]:
            shared = [(kind, item) for kind in KINDS for item in sorted(a.items()[kind] & b.items()[kind])]
            if shared and not stacked(a.number, b.number):
                found += [Collision(a.number, b.number, kind, item) for kind, item in shared]
    return found


def footprint(number: int, base: Baseline, head: str) -> Footprint:
    """The footprint of `head` against `base`, each built from its own checkout of the commit."""
    diff = review.diff_between(base, head)
    lines = review.parse_changed_lines(diff, base.prefix)
    with checkout(base) as base_root, checkout(Baseline(head, head, base.toplevel, base.prefix)) as head_root:
        before, after = build(base_root), build(head_root)
        facts = feature_facts(after.glossary, after.index)
        symbols = after.symbols()
        items = feature_impact.involved(
            facts, derive(facts, symbols), symbols, before.symbols(), lines.head, lines.baseline,
            lambda p: display_path(p, head_root), lambda p: display_path(p, base_root), 0)
        old = {c for f in feature_facts(before.glossary, before.index).values() for c in f.codes}
        new = {c for f in facts.values() for c in f.codes} | set(_CODE_ENTRY.findall(diff))
    return Footprint(
        number, frozenset(i.record for i in items),
        frozenset(c.item for i in items for c in i.causes if c.kind == "symbol"), frozenset(new - old))


def _has(top: Path, commit: str) -> bool:
    try:
        git(top, "cat-file", "-e", f"{commit}^{{commit}}")
    except RevisionError:
        return False
    return bool(commit)


def stacked(top: Path, heads: Mapping[int, str]) -> Callable[[int, int], bool]:
    """Whether one of two pull requests' heads contains the other's: one is stacked on the other."""
    def check(a: int, b: int) -> bool:
        try:
            return git(top, "merge-base", heads[a], heads[b]).strip() in (heads[a], heads[b])
        except RevisionError:
            return False
    return check


def fetch(top: Path, pulls: Sequence[Pull]) -> None:
    """Fetch from `origin` the heads and bases of `pulls` that the repository lacks, in one call.

    When that call fails, because one commit is unreachable, fetch each commit alone: only the
    pull requests whose commits stay missing are skipped by `measure`."""
    wanted = sorted({c for pull in pulls for c in (pull.get("head", ""), pull.get("base", ""))
                     if c and not _has(top, c)})
    if not wanted:
        return
    try:
        git(top, "fetch", "--no-tags", "--quiet", "origin", *wanted)
        return
    except RevisionError as exc:
        print(f"note: cannot fetch the pull requests' commits in one call: {exc}", file=sys.stderr)
    for commit in wanted:
        try:
            git(top, "fetch", "--no-tags", "--quiet", "origin", commit)
        except RevisionError as exc:
            print(f"note: cannot fetch {commit}: {exc}", file=sys.stderr)


def measure(root: Path, pulls: Sequence[Pull], fetching: bool = False
            ) -> tuple[list[Footprint], dict[int, str], dict[int, str]]:
    """The footprint of each pull request whose commits are in the repository at `root`, the heads
    of those, and why each other one was skipped."""
    top = resolve_baseline(root, "HEAD")  # only for the repository's top level and the root's place in it
    if fetching:
        fetch(top.toplevel, pulls)
    prints: list[Footprint] = []
    heads: dict[int, str] = {}
    skipped: dict[int, str] = {}
    for pull in sorted(pulls, key=lambda p: p["number"]):
        number, head, base = pull["number"], pull.get("head", ""), pull.get("base", "")
        if not (_has(top.toplevel, head) and _has(top.toplevel, base)):
            skipped[number] = "its commits are not in the repository (run with --fetch)"
            continue
        try:
            merge_base = git(top.toplevel, "merge-base", base, head).strip()
            prints.append(footprint(number, Baseline(merge_base, merge_base, top.toplevel, top.prefix), head))
            heads[number] = head
        except _UNREADABLE as exc:
            skipped[number] = f"cannot be read: {exc}"
    return prints, heads, skipped


def markdown(found: Sequence[Collision], skipped: Mapping[int, str], count: int) -> list[str]:
    """A step-summary section: a table of the shared items per pair of pull requests."""
    lines = ["### Open pull request collisions", ""]
    if not found:
        lines.append(f"No two of the {count} open pull requests touch the same feature, symbol, or code.")
    else:
        lines += ["| Pull requests | Shared | Item |", "| --- | --- | --- |"]
        lines += [f"| #{c.first} and #{c.second} | {c.kind} | `{c.item}` |" for c in found]
    if skipped:
        lines += ["", "Not compared:", ""] + [f"- #{n}: {why}" for n, why in sorted(skipped.items())]
    return lines


def cmd_collisions(args, transport: Transport = urllib_transport) -> int:
    """`ubiq impact --collisions`: print the collisions. A report: it exits 0 and names what it could not read."""
    root = Path(args.root).resolve()
    try:
        cfg = load_config(root)
    except (InvalidConfig, ConflictingGlossary) as exc:
        print(f"note: cannot read the configuration: {exc}", file=sys.stderr)
        return 0
    repo = args.repo or (cfg.sync.repo if cfg.sync else "") or os.environ.get("GITHUB_REPOSITORY")
    token = os.environ.get("GITHUB_TOKEN", "")
    if not (repo and token):
        print("note: pull requests not read; that needs GITHUB_TOKEN and a repository", file=sys.stderr)
        return 0
    try:
        pulls = GitHub(repo, token, transport, 0).open_heads()
    except (OSError, SyncError) as exc:
        print(f"note: cannot read the pull requests of {repo}: {exc}", file=sys.stderr)
        return 0
    try:
        prints, heads, skipped = measure(root, pulls, args.fetch)
    except RevisionError as exc:
        print(f"note: {exc}", file=sys.stderr)
        return 0
    found = collide(prints, stacked(resolve_baseline(root, 'HEAD').toplevel, heads))
    if args.json:
        print(json.dumps({"compared": [p.number for p in prints], "collisions": [c.as_json() for c in found],
                          "skipped": {str(n): why for n, why in sorted(skipped.items())}}, indent=2))
    elif args.markdown:
        print("\n".join(markdown(found, skipped, len(prints))))
    else:
        for c in found:
            print(f"#{c.first} #{c.second}  {c.kind} {c.item}")
        for n, why in sorted(skipped.items()):
            print(f"skipped #{n}: {why}", file=sys.stderr)
        print(f"{len(found)} shared item{'s' * (len(found) != 1)} across {len(prints)} open pull requests")
    return 0
