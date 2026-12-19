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
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from multiprocessing import get_context
from pathlib import Path

from . import feature_impact, review
from .base import display_path
from .build import Build, build
from .config import InvalidConfig, load_config
from .globs import GlobError, first_match
from .interactions import derive, feature_facts
from .records import ConflictingGlossary
from .revision import Baseline, RevisionError, checkout, git, resolve_baseline
from .symbols import SymbolRegistry, load_symbols
from .tracking.github import GitHub, Pull, Transport, urllib_transport
from .tracking.sync import SyncError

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


class BaseSide:
    """One merge base, checked out for every pull request that branches from it, and built once,
    when the first pull request that needs it asks."""

    def __init__(self, root: Path):
        self.root = root
        self.config = load_config(root)
        self._built: Build | None = None

    @property
    def built(self) -> Build:
        if self._built is None:
            self._built = build(self.root, cfg=self.config)
        return self._built

    def scans(self, prefix: str, changed: Iterable[str]) -> bool:
        """Whether a change to any of the repository's `changed` paths can alter a footprint.

        A footprint comes from the feature records, the symbols with their sidecars (any Python or
        Markdown file), and the configuration that finds them. A path none of those can read leaves
        every footprint item unchanged. A path outside the root, or any path when the configuration
        composes other repositories, counts as read."""
        cfg = self.config
        if cfg.edges.external:
            return True
        globs = (*(rule.glob for rule in cfg.glossary), *cfg.docs, *cfg.historical, *cfg.overlays,
                 *cfg.symbol_coverage, *cfg.edges.install,
                 *(g for schema in cfg.schemas for g in schema.files),
                 *(g for catalog in cfg.catalogs for g in (*catalog.cover, *catalog.glob)))
        for path in changed:
            if prefix and not path.startswith(f"{prefix}/"):
                return True
            local = path[len(prefix) + 1:] if prefix else path
            if (local.endswith((".py", ".md")) or local == "ubiq.yaml" or local.startswith(".ubiq/")
                    or first_match(globs, self.root / local)):
                return True
        return False


def _records(built: Build) -> SymbolRegistry:
    """The symbol records of `built`: a footprint reads which symbols a change touches, not how
    modules use each other, so the analysis of uses that `Build.symbols` adds is not run."""
    return load_symbols(built.config, built.index, records_only=True)


@contextmanager
def base_side(base: Baseline) -> Iterator[BaseSide]:
    with checkout(base) as root:
        yield BaseSide(root)


def footprint(number: int, base: Baseline, head: str, side: BaseSide | None = None) -> Footprint:
    """The footprint of `head` against `base`, each built from its own checkout of the commit.

    `side` is the checked-out base, when the caller shares it between pull requests. A pull request
    that changes no file the build reads, and adds no `Code(...)` entry, has an empty footprint, and
    nothing is built for it."""
    diff = review.diff_between(base, head)
    lines = review.parse_changed_lines(diff, base.prefix)
    with ExitStack() as stack:
        side = side or stack.enter_context(base_side(base))
        changed = git(base.toplevel, "diff", "--no-renames", "--name-only", "-z", base.commit, head).split("\0")
        if not _CODE_ENTRY.search(diff) and not side.scans(base.prefix, [c for c in changed if c]):
            return Footprint(number)
        head_root = stack.enter_context(checkout(Baseline(head, head, base.toplevel, base.prefix)))
        before, after, base_root = side.built, build(head_root), side.root
        facts = feature_facts(after.glossary, after.index)
        symbols = _records(after)
        items = feature_impact.involved(
            facts, derive(facts, symbols), symbols, _records(before), lines.head, lines.baseline,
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


def _measure_group(top: Baseline, merge_base: str, group: Sequence[tuple[int, str]]
                   ) -> tuple[list[Footprint], dict[int, str], dict[int, str]]:
    """`measure` of the pull requests `group`, as (number, head), that branch from `merge_base`."""
    prints: list[Footprint] = []
    heads: dict[int, str] = {}
    skipped: dict[int, str] = {}
    baseline = Baseline(merge_base, merge_base, top.toplevel, top.prefix)
    try:
        with base_side(baseline) as side:
            for number, head in group:
                try:
                    prints.append(footprint(number, baseline, head, side))
                    heads[number] = head
                except _UNREADABLE as exc:
                    skipped[number] = f"cannot be read: {exc}"
    except _UNREADABLE as exc:
        skipped.update({n: f"cannot be read: {exc}" for n, _ in group if n not in heads and n not in skipped})
    return prints, heads, skipped


def measure(root: Path, pulls: Sequence[Pull], fetching: bool = False, jobs: int = 1
            ) -> tuple[list[Footprint], dict[int, str], dict[int, str]]:
    """The footprint of each pull request whose commits are in the repository at `root`, the heads
    of those, and why each other one was skipped. `jobs` merge bases are measured at once."""
    top = resolve_baseline(root, "HEAD")  # only for the repository's top level and the root's place in it
    if fetching:
        fetch(top.toplevel, pulls)
    prints: list[Footprint] = []
    heads: dict[int, str] = {}
    skipped: dict[int, str] = {}
    by_base: dict[str, list[tuple[int, str]]] = {}  # merge base -> its pull requests, in number order
    for pull in sorted(pulls, key=lambda p: p["number"]):
        number, head, base = pull["number"], pull.get("head", ""), pull.get("base", "")
        if not (_has(top.toplevel, head) and _has(top.toplevel, base)):
            skipped[number] = "its commits are not in the repository (run with --fetch)"
            continue
        try:
            by_base.setdefault(git(top.toplevel, "merge-base", base, head).strip(), []).append((number, head))
        except _UNREADABLE as exc:
            skipped[number] = f"cannot be read: {exc}"
    # Pull requests that share a merge base share one checkout and build of it; only one is held at a time.
    # Each group is independent, so `jobs` of them run at once, each in its own process.
    work = [(top, merge_base, group) for merge_base, group in by_base.items()]
    if jobs > 1 and len(work) > 1:
        with ProcessPoolExecutor(max_workers=min(jobs, len(work)), mp_context=get_context("spawn")) as pool:
            results = list(pool.map(_measure_group, *zip(*work)))
    else:
        results = [_measure_group(*item) for item in work]
    for found, group_heads, group_skipped in results:
        prints += found
        heads.update(group_heads)
        skipped.update(group_skipped)
    prints.sort(key=lambda p: p.number)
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
        prints, heads, skipped = measure(root, pulls, args.fetch, max(1, getattr(args, 'jobs', 1)))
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
