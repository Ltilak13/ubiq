"""Scope review: what a candidate name needs before it becomes a record.

`ubiq terms --candidates --scope` joins three read-only signals about each
candidate: where it is used and which record owns that file, which defined
term it resembles, and which near-duplicate blocks repeat the text around it
(see overlap). Evidence that the repository cannot give is marked
`unavailable` with the reason, never left out. The report is advisory and
deterministic: the same files give the same report, with no agent.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from difflib import get_close_matches
from pathlib import Path

from .records import Glossary, Term, normalize

SIMILAR_CUTOFF = 0.8


def _unavailable(reason: str) -> dict:
    return {"status": "unavailable", "reason": reason}


def _words(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def meaning(name: str, glossary: Glossary) -> dict:
    """The defined terms that `name` resembles; a candidate itself resolves to none."""
    by_name: dict[str, list[Term]] = {}
    for term in glossary.terms:
        for known in term.names():
            by_name.setdefault(normalize(known), []).append(term)
    near = get_close_matches(normalize(name), sorted(by_name), n=3, cutoff=SIMILAR_CUTOFF)
    if not near:
        return _unavailable("no record, alias, or imported term resolves or resembles it")
    similar = sorted({t.qualified: t for key in near for t in by_name[key]}.values(),
                     key=lambda t: t.qualified)
    return {"status": "similar", "similar": [
        {"term": t.qualified, "origin": "imported" if t.repository else "local",
         "definition": t.definition.strip().split("\n\n")[0].strip()} for t in similar]}


def overlap(name: str, locations: list[tuple[Path, int]], clusters: list[dict],
            owned: Callable[[Path], bool], display: Callable[[Path], str]) -> dict:
    """The overlap clusters with a block in a file that uses `name` and that mention it."""
    if not any(owned(path) for path, _ in locations):
        return _unavailable("no file that uses it belongs to a record, so overlap compares nothing")
    files = {display(path) for path, _ in locations}
    wanted = _words(name)
    found = [c for c in clusters
             if any(b["file"] in files and wanted in _words(b["text"]) for b in c["blocks"])]
    if not found:
        return _unavailable("no near-duplicate block around its uses")
    return {"status": "found", "clusters": [
        {"records": c["records"], "blocks": [
            {"record": b["record"], "file": b["file"], "line": b["line"], "text": b["text"]}
            for b in c["blocks"]]} for c in found]}


def review(candidates: list[dict], glossary: Glossary, clusters: list[dict],
           owner: Callable[[Path], Term | None], display: Callable[[Path], str]) -> list[dict]:
    """One entry per candidate, in the order `find_candidates` gave them."""
    report = []
    for c in candidates:
        locations = c["locations"]
        report.append({
            "name": c["name"], "files": c["files"], "occurrences": c["occurrences"],
            "locations": [{"file": display(path), "line": line,
                           "owner": term.qualified if (term := owner(path)) else None}
                          for path, line in locations],
            "meaning": meaning(c["name"], glossary),
            "overlap": overlap(c["name"], locations, clusters,
                               lambda path: owner(path) is not None, display),
        })
    return report


def render(found: list[dict]) -> list[str]:
    """The report as text lines, one block per candidate."""
    lines: list[str] = []
    for c in found:
        files = f"{c['files']} file{'s' if c['files'] != 1 else ''}"
        uses = f"{c['occurrences']} use{'s' if c['occurrences'] != 1 else ''}"
        lines.append(f"{c['name']} — {files}, {uses}")
        for loc in c["locations"]:
            lines.append(f"  used at {loc['file']}:{loc['line']}, owner: {loc['owner'] or 'none'}")
        m = c["meaning"]
        if m["status"] == "similar":
            for s in m["similar"]:
                lines.append(f"  resembles {s['term']} ({s['origin']}): {s['definition'][:100]}")
        else:
            lines.append(f"  meaning: unavailable ({m['reason']})")
        o = c["overlap"]
        if o["status"] == "found":
            for cluster in o["clusters"]:
                lines.append(f"  overlaps across {', '.join(cluster['records'])}:")
                for b in cluster["blocks"]:
                    lines.append(f"    {b['file']}:{b['line']}  {b['text'][:100]}")
        else:
            lines.append(f"  overlap: unavailable ({o['reason']})")
    lines.append(f"{len(found)} candidate{'s' if len(found) != 1 else ''} reviewed")
    return lines
