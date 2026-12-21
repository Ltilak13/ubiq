"""Rules engine: glossary + refs -> diagnostics. build.py runs every rule for `ubiq check`.

The diagnostic codes, their names, and what each reports are defined once, in codes.py.
`ubiq check --help` lists them, and the table in docs/spec.md is generated from them.

A reference kind's policy (kinds.py) sets the severity of what its refs report:
`references.id.severity: warn` keeps E004 visible without failing the build.
`edges.<kind>.severity` does the same for an edge kind's constraints (graph.py).
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from difflib import get_close_matches
from pathlib import Path

from . import vale
from .base import MISSING, Diagnostic, field_at
from .kinds import Policy, Severity
from .markdown import mask, read
from .records import (
    Glossary,
    InvalidRecord,
    normalize,
    parse_frontmatter,
    shared_fields,
)
from .scan import EXPLICIT_RE, Ref, value_of

# Fewer repeats print one line each: a header would not shorten them.
GROUP_MIN = 3


def render_grouped(diags: Sequence[Diagnostic]) -> list[str]:
    """Text lines with repeats of a code in one file folded under a header.

    The header is the first diagnostic's rendering with the words every message
    shares; each item below it shows the words that differ. Diagnostics that do
    not fold print in place.
    """
    groups: dict[tuple, list[int]] = {}
    for i, d in enumerate(diags):
        groups.setdefault((d.file, d.code, d.severity), []).append(i)
    blocks: dict[int, list[str]] = {}
    for idx in groups.values():
        if len(idx) >= GROUP_MIN and (block := _fold([diags[i] for i in idx])):
            blocks |= {i: [] for i in idx} | {idx[0]: block}
    return [line for i, d in enumerate(diags) for line in blocks.get(i, [d.render()])]


def _fold(group: list[Diagnostic]) -> list[str]:
    """The header and items for one group, or nothing when its items would not tell it apart."""
    words = [d.message.split() for d in group]
    short = min(map(len, words))
    head = next((i for i in range(short) if len({w[i] for w in words}) > 1), short)
    tail = next((i for i in range(short - head) if len({w[-1 - i] for w in words}) > 1),
                short - head)
    middles = [" ".join(w[head:len(w) - tail]) for w in words]
    if any(middles) and not all(middles):
        return []  # an empty item would hide which diagnostic it is
    shared = " ".join(words[0][:head]), " ".join(words[0][len(words[0]) - tail:])
    same_line = len({d.line for d in group}) == 1
    summary = f"{shared[0]} … {shared[1]}".strip() if any(middles) else shared[0]
    header = replace(group[0], line=group[0].line if same_line else 0,
                     message=f"×{len(group)} {summary}").render()
    if same_line and not any(middles):
        return [header]
    return [header] + [f"  - {m if same_line else f'{d.line}: {m}' if m else d.line}"
                       for d, m in zip(group, middles)]


def at(severity: Severity | None, diags: list[Diagnostic]) -> list[Diagnostic]:
    """`diags` at a configured severity: none when off, unchanged when unset."""
    if severity is None:
        return diags
    if severity is Severity.OFF:
        return []
    return [replace(d, severity=severity) for d in diags]


def reported(policy: Policy, code: str, message: str, file: Path,
             line: int = 0) -> list[Diagnostic]:
    """The diagnostic at the policy's severity, or none when it is off."""
    return at(policy.severity, [Diagnostic(code, message, file, line)])


def _term_files(glossary: Glossary) -> dict[int, Path]:
    """Each term's resolved record path, keyed by `id(term)`."""
    return {id(t): path for path, ts in glossary.by_file.items() for t in ts}


def _resolver():
    """Memoized `Path.resolve`: per-ref filesystem calls dominate large repos."""
    cache: dict[Path, Path] = {}

    def resolve(path: Path) -> Path:
        if path not in cache:
            cache[path] = path.resolve()
        return cache[path]
    return resolve


def unlinked_mentions(glossary: Glossary, refs: list[Ref],
                      skip_files: set[Path] | None = None,
                      except_names: Sequence[str] | None = None) -> list[Diagnostic]:
    """W002: the first plain mention of a term in a section that never links it.

    A section starts at an ATX heading (or the top of the file). Any wiki-link,
    delimiter, Markdown vocabulary link, id reference, or other link whose label
    names the term in that section counts as linked. Headings, historical docs,
    the term's own record, files in `skip_files` (overlay sidecars), and terms
    named in `except_names` are not checked.
    """
    if not any(r.policy.name == "mention" and r.policy.severity is not Severity.OFF
               for r in refs):
        return []
    skip = skip_files or set()
    excepted = {normalize(n) for n in except_names or []}
    term_files = _term_files(glossary)
    linked: set[tuple[Path, int, int]] = set()
    for r in refs:
        if r.policy.links or r.linked:
            linked.update((r.file, r.section, id(t)) for t in r.resolve(glossary))

    resolved = _resolver()
    warned: set[tuple[Path, int, int]] = set()
    diags: list[Diagnostic] = []
    for r in refs:
        if r.policy.name != "mention" or r.historical or r.heading or r.fenced:
            continue
        matches = [t for t in r.resolve(glossary)
                   if t.term not in excepted and normalize(t.qualified) not in excepted]
        if not matches or any((r.file, r.section, id(t)) in linked for t in matches):
            continue
        source = resolved(r.file)
        if source in skip or any(term_files[id(t)] == source for t in matches):
            continue
        # Once per term: a mention matching several terms reports those not yet seen.
        fresh = [t for t in matches if (r.file, r.section, id(t)) not in warned]
        if not fresh:
            continue
        warned.update((r.file, r.section, id(t)) for t in fresh)
        names = " or ".join(t.qualified for t in fresh)
        diags += reported(r.policy, r.policy.code,
                          f"unlinked mention '{r.raw}' — this section never links {names}",
                          r.file, r.line)
    return diags


# YAML 1.1 booleans: the vocabulary loader keeps every scalar as text.
BOOLEANS = {"true", "false", "yes", "no", "on", "off", "y", "n"}


@dataclass(frozen=True)
class Restatement:
    """One bare occurrence in a record's prose of the value of one of its own fields."""

    file: Path
    line: int
    start: int  # offsets of the occurrence in the file's text
    end: int
    field: str
    value: str  # the field's value, as the prose should show it


def restatements(glossary: Glossary, fields: Sequence[str]) -> Iterator[Restatement]:
    """Every restatement in each record's prose of the value of one of its own `fields`.

    The value belongs in frontmatter only; prose that copies it drifts when the
    value changes. Fenced and inline code, links, wiki-links, URLs, HTML, and
    comments are not prose. Lists, booleans, one-character values, and values
    that spell the record's own term are not checked. A record's occurrences come
    in field order, then text order. W008 reports the first of each field and
    `ubiq sync` links them all.
    """
    for t in glossary.terms:
        try:
            meta, _ = parse_frontmatter(t.file, index=glossary.index)
        except InvalidRecord:
            continue  # already E005
        own = {normalize(s) for s in t.spellings}
        values = {f: str(meta[f]).strip() for f in fields
                  if isinstance(meta.get(f), str)}
        values = {f: v for f, v in values.items() if len(v) > 1
                  and v.lower() not in BOOLEANS and normalize(v) not in own}
        if not values:
            continue
        md = read(t.file, glossary.index)  # readable: parse_frontmatter read it
        prose = mask(md.prose, [*((s, e) for s, e, _ in md.links), *md.addresses, *md.comments,
                                *(m.span() for m in EXPLICIT_RE.finditer(md.prose))])
        for f, v in values.items():
            # A number inside a longer one (100, 10.5, 10,000, 2026-10-01, 10:30)
            # is not a restatement.
            # Prose may hard-wrap a multi-word value across lines.
            words = r"\s+".join(map(re.escape, v.split()))
            for m in re.finditer(rf"(?<![\w.,:/-]){words}(?!\w|[.,:/-]\d)", prose, re.IGNORECASE):
                yield Restatement(t.file, md.line(m.start()), m.start(), m.end(), f, v)


def restated_values(glossary: Glossary, fields: Sequence[str]) -> list[Diagnostic]:
    """W008: a record's prose repeats the value of one of its own `fields`.

    Reported once per field, at the first restatement `restatements` finds.
    """
    first: dict[tuple[Path, str], Restatement] = {}
    for r in restatements(glossary, fields):
        first.setdefault((r.file, r.field), r)
    return [Diagnostic("W008", f"restated value '{r.value}' — prose repeats frontmatter "
                       f"'{r.field}'; keep the value in frontmatter only", r.file, r.line)
            for r in first.values()]


def run_checks(glossary: Glossary, refs: list[Ref],
               external_id_patterns: Sequence[re.Pattern] = (), *,
               skip_unlinked: set[Path] | None = None,
               unlinked_except: Sequence[str] | None = None) -> list[Diagnostic]:
    diags: list[Diagnostic] = []

    # E005 — records that exist but cannot be parsed
    for path, msg in glossary.invalid:
        diags.append(Diagnostic("E005", msg, path))

    # E001 — duplicate definitions within a namespace (canonical names and aliases collide alike)
    for name, terms in sorted(glossary.by_name.items()):
        by_ns: dict[str, list] = {}
        for t in terms:
            by_ns.setdefault(t.ns, []).append(t)
        for ns, ts in by_ns.items():
            if len(ts) > 1:
                files = ", ".join(str(t.file) for t in ts)
                diags.append(Diagnostic(
                    "E001", f"'{name}' defined {len(ts)} times in namespace '{ns}' ({files})",
                    ts[0].file))

    # E001 — same id claimed twice
    for id_, terms in sorted(glossary.by_id.items()):
        if len(terms) > 1:
            files = ", ".join(str(t.file) for t in terms)
            diags.append(Diagnostic(
                "E001", f"id '{id_}' claimed by {len(terms)} records ({files})", terms[0].file))

    # W030 — a `use_instead` word that is a term or alias, or that two records list
    diags.extend(vale.check(glossary))

    # E002/E003/E004/E006/E013 — reference resolution, at each kind's severity
    for r in refs:
        if r.kind == "mention":
            continue
        if r.kind == "value":
            try:
                if r.historical:
                    continue
                if r.fenced:
                    if field_at(shared_fields(r.file, glossary.index, glossary), r.field) is MISSING:
                        raise LookupError(f"no frontmatter field '{r.field}' in this file")
                else:
                    value = " ".join(value_of(glossary, r).split())
                    if r.target != value:
                        raise LookupError(f"label '{r.target}' ≠ {r.field} '{value}' — "
                                          "update the label")
            except (LookupError, InvalidRecord) as exc:
                diags += reported(r.policy, r.policy.code,
                                  f"field value {r.raw} — {exc}", r.file, r.line)
            continue
        matches = r.resolve(glossary)
        if matches:
            # Records that share one qualified name are a duplicate, already E001;
            # qualifying cannot pick between them.
            qualified = list(dict.fromkeys(t.qualified for t in matches))
            if len(qualified) > 1 and not r.historical:
                options = ", ".join(f"[[{name}]]" for name in qualified)
                diags += reported(r.policy, "E003",
                                  f"ambiguous reference {r.raw} — qualify as one of: {options}",
                                  r.file, r.line)
            continue
        if r.historical:
            continue
        if r.kind in ("field", "catalog") and any(p.fullmatch(r.target) for p in external_id_patterns):
            continue
        diags += reported(r.policy, r.policy.code, _unresolved(glossary, r), r.file, r.line)

    # W001 — orphan terms (no reference or mention outside the defining record)
    term_files = _term_files(glossary)
    resolved = _resolver()
    used: set[int] = set()
    for r in refs:
        matches = r.resolve(glossary)
        if len(matches) == 1 or r.kind == "mention":
            source = resolved(r.file)
            used.update(id(t) for t in matches if source != term_files[id(t)])
    for t in glossary.terms:
        if id(t) not in used:
            diags.append(Diagnostic(
                "W001", f"orphan term '{t.qualified}' — defined but never used", t.file))

    diags.extend(unlinked_mentions(glossary, refs, skip_unlinked, unlinked_except))
    return diags


def _unresolved(glossary: Glossary, r: Ref) -> str:
    if r.kind == "link":
        return f"broken link {r.raw} — no file at {r.target}"
    if r.kind == "id":
        return f"unresolved id '{r.name}' — no record carries id: {r.name}"
    if r.kind in ("field", "catalog"):
        label = "catalog entry" if r.kind == "catalog" else "field ref"
        scope = f" in namespace '{r.ns}'" if r.ns else ""
        return f"unresolved {label} '{r.raw}' — no record with that id or name{scope}"
    scope = f" in namespace '{r.ns}'" if r.ns else ""
    hint = ""
    if r.kind == "explicit":
        candidates = sorted(n for n in glossary.by_name if glossary.resolve(n, r.ns))
        near = get_close_matches(r.name, candidates, n=1)
        if near:
            target = f"{r.ns}:{near[0]}" if r.ns else near[0]
            hint = f". Did you mean [[{target}]]?"
    return f"unresolved reference {r.raw}{scope} — no defining record{hint}"
