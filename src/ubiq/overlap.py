"""Near-duplicate prose across records: candidates for a shared part.

Each live doc that a record owns (see graph.owners) splits into blocks:
paragraphs, or single lines for one-sentence-per-line prose. Blocks compare by
word shingles across different owners, and similar blocks join one cluster.
Advisory only: it never fails the check and never writes.

Two labels mark clusters with an obvious fix. `restates_include`: a record
restates a part it already includes, so the copy can go. `restates_composite`: a
record holds every invoke edge of a composite whose whole text it restates, so it
could invoke the composite instead.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Set as AbstractSet
from itertools import combinations
from pathlib import Path

from .graph import Edge, blocks_invoke
from .markdown import blank, doc_link_path, interpret

SHINGLE = 4
# A short block fully inside a longer one is a restatement even when Jaccard
# is low, so containment has its own bar.
CONTAINMENT = 0.8
# Shingles shared by more blocks than this are boilerplate, not evidence.
COMMON = 40
# Blocks of one passage that are at least this similar share a wording: they differ by
# a name or a slot, not by a rule. Below it, a copy has drifted from the others.
WORDING = 0.8
LIST_MARK = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
LINK_TARGET = re.compile(r"\]\([^)]*\)")


def _blocks(text: str, unit: str):
    buf: list[str] = []
    start = 0
    for i, line in enumerate(interpret(text).body.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            if buf:
                yield start, " ".join(buf)
            buf = []
            continue
        if not buf:
            start = i
        buf.append(line.strip())
        if unit == "line":
            yield start, buf.pop()
    if buf:
        yield start, " ".join(buf)


def _words(block: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", LIST_MARK.sub("", LINK_TARGET.sub("]", block)).lower())


def _without_includes(path: Path, text: str, parts: AbstractSet[Path]) -> str:
    """Blank links to shared parts: an include is the call, not repeated prose,
    so callers of one part are not near-duplicates of each other."""
    for start, end, spec in interpret(text).links:
        dest = doc_link_path(path, spec)
        if dest is not None and dest.resolve() in parts:
            text = text[:start] + blank(text[start:end]) + text[end:]
    return text


def _variants(passage: list[int], units: list, matched: AbstractSet[tuple[int, int]]) -> list[dict]:
    """The wordings of one passage, largest first, when its copies have drifted.

    A passage is one set of blocks that match each other. Its blocks split into
    wordings: copies that still agree almost word for word. Drift is a wording that
    two records share beside another wording, so a rule changed in some copies only.
    Two blocks that merely resemble each other are the cluster itself, not drift.
    A wording counts only when one of its blocks matches the largest wording directly:
    a passage also chains blocks that match a neighbor and not each other.
    """
    wording = {n: n for n in passage}

    def find(x: int) -> int:
        while wording[x] != x:
            wording[x] = wording[wording[x]]
            x = wording[x]
        return x

    for a, b in combinations(sorted(passage), 2):
        sa, sb = units[a][4], units[b][4]
        if len(sa & sb) / len(sa | sb) >= WORDING:
            wording[find(a)] = find(b)
    grouped: dict[int, list[int]] = defaultdict(list)
    for n in sorted(passage, key=lambda n: (str(units[n][1]), units[n][2])):
        grouped[find(n)].append(n)
    wordings = sorted(grouped.values(), key=lambda ns: (-len(ns), str(units[ns[0]][1]), units[ns[0]][2]))
    main = set(wordings[0])
    wordings = [ns for ns in wordings
                if ns is wordings[0] or any((min(a, b), max(a, b)) in matched for a in ns for b in main)]
    if len(wordings) < 2 or len({id(units[n][0]) for n in main}) < 2:
        return []
    return [{"blocks": [{"record": units[n][0].qualified, "file": units[n][1], "line": units[n][2]}
                        for n in ns], "text": units[ns[0]][3]} for ns in wordings]


def find_overlap(docs: list[Path], owner, edges: list[Edge], similarity: float = 0.5,
                 unit: str = "paragraph", min_words: int | None = None,
                 parts: AbstractSet[Path] = frozenset(), blocked_by: str | None = None) -> list[dict]:
    if min_words is None:
        min_words = 7 if unit == "line" else 10
    units = []  # (owner, path, line, text, shingles)
    for path in docs:
        term = owner(path)
        if term is None:
            continue
        text = path.read_text(encoding="utf-8")
        for line, block in _blocks(_without_includes(path, text, parts) if parts else text, unit):
            words = _words(block)
            if len(words) >= min_words:
                grams = {tuple(words[i:i + SHINGLE]) for i in range(len(words) - SHINGLE + 1)}
                units.append((term, path, line, block, grams))

    index: dict[tuple, set[int]] = defaultdict(set)
    for n, u in enumerate(units):
        for g in u[4]:
            index[g].add(n)
    pairs = {(a, b) for ids in index.values() if 1 < len(ids) <= COMMON
             for a, b in combinations(sorted(ids), 2) if units[a][0] is not units[b][0]}

    parent = list(range(len(units)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    linked: set[int] = set()
    matched: set[tuple[int, int]] = set()
    matched_by: dict[int, set[int]] = defaultdict(set)
    for a, b in sorted(pairs):
        sa, sb = units[a][4], units[b][4]
        shared = len(sa & sb)
        if shared / len(sa | sb) >= similarity or shared / min(len(sa), len(sb)) >= CONTAINMENT:
            parent[find(a)] = find(b)
            linked.update((a, b))
            matched.add((a, b))
            matched_by[a].add(id(units[b][0]))
            matched_by[b].add(id(units[a][0]))

    groups: dict[int, list[int]] = defaultdict(list)
    for n in sorted(linked):
        groups[find(n)].append(n)
    # One cluster per set of records: two skills that share ten lines are one
    # finding, not ten.
    by_records: dict[tuple, list[int]] = defaultdict(list)
    passages: dict[tuple, list[list[int]]] = defaultdict(list)
    for members in groups.values():
        key = tuple(sorted({units[n][0].qualified for n in members}))
        by_records[key].extend(members)
        passages[key].append(members)
    includes = {(id(e.source), id(e.target)) for e in edges if e.kind == "include"}
    invokes: dict[int, set[int]] = defaultdict(set)
    for e in edges:
        if e.kind == "invoke":
            invokes[id(e.source)].add(id(e.target))
    compared = Counter(id(u[0]) for u in units)
    clusters: list[dict] = []
    for key, members in by_records.items():
        members.sort(key=lambda n: (str(units[n][1]), units[n][2]))
        owners = list({id(units[n][0]): units[n][0] for n in members}.values())
        # The strongest signal: a record restates a part it already includes.
        restates = any((id(a), id(b)) in includes for a in owners for b in owners)
        inside = Counter(id(units[n][0]) for n in members)
        composites = []
        for c in sorted(owners, key=lambda t: t.qualified):
            needs = invokes.get(id(c))
            # A composite invokes other records, and this cluster holds all of its
            # compared text. Without the second test, two callers that share one
            # block and the same edges would each be the other's composite.
            if not needs or inside[id(c)] < compared[id(c)]:
                continue
            covered_by = set.intersection(*(matched_by[n] for n in members if units[n][0] is c))
            could = sorted(s.qualified for s in owners if s is not c
                           and id(s) in covered_by
                           and needs <= invokes.get(id(s), set())
                           and id(c) not in invokes.get(id(s), ()))
            if could:
                composites.append({"composite": c.qualified, "records": could,
                                   "blocked": blocks_invoke(c, blocked_by)})
        clusters.append({
            "records": sorted(t.qualified for t in owners),
            "restates_include": restates,
            "restates_composite": composites,
            "variants": [found for passage in sorted(passages[key], key=min)
                         if (found := _variants(passage, units, matched))],
            "blocks": [{"record": units[n][0].qualified, "file": units[n][1],
                        "line": units[n][2], "text": units[n][3]} for n in members],
        })
    clusters.sort(key=lambda c: (-len(c["records"]), -len(c["blocks"]), c["records"]))
    return clusters
