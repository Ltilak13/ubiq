"""Rules engine: glossary + refs -> diagnostics. build.py runs every rule for `ubiq check`.

Errors (fail the build):
  E001 duplicate-definition   same name claimed by >1 record in one namespace
  E002 unresolved-reference   [[term]] with no defining record
  E003 ambiguous-reference    unqualified [[term]] defined in >1 namespace
  E004 unresolved-id          id-pattern match with no record carrying that id
  E005 invalid-record         a record file exists but its frontmatter cannot be parsed
  E006 unresolved-field-ref   a frontmatter ref_fields value or catalog entry with no
                              defining record (external_id_patterns whitelists ids
                              defined outside records)
  E007 catalog-cover-gap      a record matching a catalog's `cover` globs is not listed
  E008 invalid-configuration  invalid settings or conflicting glossary selection rules
  E011 include-cycle          a shared part includes itself through other parts (graph.py)
  E012 part-input             an include names no value, or an undeclared one, for a part input
  E013 field-value            a link to #field whose field is absent, null, not text, or not
                              its label (in any file with frontmatter, a fragment that names
                              no heading or anchor names a field)
  E014 edge-cycle             records loop through an `acyclic` x-ubiq-ref edge (cycles.py)
  E015 readme-membership      invalid README target or membership declaration/link mismatch
  E018 adoption-scorecard    a configured scorecard is stale or its policy fails
  E019 plan-unproved-step    a `done` plan has a step with no executable proof (`checks:`,
                              `scenario: true`) and not `status: done` with a `review` (scenarios.py)
  E016 criterion-scenario     a `scenario: true` criterion, feature or plan step has no
                              tagged scenario, or a tag names no such record (scenarios.py)
  E020 missing-check          a criterion, feature or plan step cites a test in `checks:` that
                              names no test function in the repository (proof.py)
  E021 field-reader           a field of a schema that declares readers names none, or names a
                              reader that is neither `people` nor a symbol record (schemas.py)

Warnings (reported, exit 0):
  W001 orphan-term            defined but never referenced or mentioned outside its own record
  W002 unlinked-mention       a section mentions a term but never links it (once per
                              term per section; `unlinked_mentions: warn` enables it)
  W003 blocked-invoke         an invoke edge the model cannot follow (graph.py)
  W004 install-layout         a link that resolves in only one of source tree and install
  W005 drift                  a reference without an edge, or an edge the text never names
  W006 coverage-scope         a coverage pattern or exclusion matches nothing (coverage.py)
  W007 broken-link            a relative link to a missing file that is not a record
  W008 restated-value         a record's prose repeats a `restated_values` field's value
  W011 unproved-record        a feature set to `shipped` or a plan step set to `done` with no
                              proof: no `checks:`, no `scenario: true`, and no `review` (scenarios.py)
  W014 judged-record          a criterion, feature or plan step proved by a review alone whose
                              review does not say why no test can prove it (scenarios.py)
  W012 unrouted-criterion     a goal criterion with an issue and no scenario, assessment, or gap
                              that routes it to proof (scenarios.py)
  W017 unrouted-step          a plan step with an issue (its own, or one the sync opens) and no
                              `checks:`, `scenario: true`, or `status: done`, so its issue cannot
                              close (scenarios.py)
  W019 unrecorded-pr          a plan step that landed (its proof passed, or its issue is closed) and
                              names no `pr`; only `ubiq check --results FILE` or `--github` (landed.py)
  W020 unreferenced-symbol    a public symbol of a covered module that no other module, test, or
                              record references, is no entry point, and whose record gives no
                              `unreferenced` reason (symbols.py)
  W021 proposed-goal         a `proposed` goal that a step of an `active` plan advances (scenarios.py)
  W022 proposed-decision     a `proposed` decision that a document other than a decision, plan, or
                              goal record links as the rule (decisions.py)
  W009 graph-block           a `<!-- ubiq:graph -->` block that differs from `ubiq graph`
                              output, or cannot be read (mermaid.py)
  W013 related-view           a `<!-- ubiq:related -->` table that differs from `ubiq related`
                              output, or cannot be read (related.py)
  W015 authored-diagram       an opted-in Mermaid diagram makes an unsupported assertion or fails to match its records
  W016 record-map             a `<!-- ubiq:map -->` block that differs from `ubiq maps`
                              output, selects nothing, names no view, or is missing (record_maps.py)
  W021 reference-block        a `<!-- ubiq:reference -->` list of subcommands or feature records that
                              differs from the parser or the records (reference_blocks.py)
  W018 constant-field         a frontmatter schema field with one value in every record that
                              sets it, when two or more records set it (schemas.py)

A reference kind's policy (kinds.py) sets the severity of what its refs report:
`references.id.severity: warn` keeps E004 visible without failing the build.
`edges.<kind>.severity` does the same for an edge kind's constraints (graph.py).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from difflib import get_close_matches
from pathlib import Path

from .files import display_path
from .kinds import Policy, Severity
from .markdown import Document, interpret, mask
from .records import (
    Glossary,
    InvalidRecord,
    normalize,
    parse_frontmatter,
    shared_fields,
)
from .scan import EXPLICIT_RE, Ref, value_of


@dataclass
class Diagnostic:
    code: str
    message: str
    file: Path
    line: int = 0
    # ERROR or WARN, the type reference policies use; unset takes the code letter's default.
    severity: Severity | None = None

    def __post_init__(self):
        if self.severity is None:
            self.severity = Severity.ERROR if self.code.startswith("E") else Severity.WARN

    @property
    def is_error(self) -> bool:
        return self.severity is Severity.ERROR

    @property
    def label(self) -> str:
        """The severity as reports name it: `error` or `warning`."""
        return "error" if self.is_error else "warning"

    def render(self) -> str:
        loc = f"{self.file}:{self.line}" if self.line else str(self.file)
        # Configuration can move a code off its letter's default; say so next to it.
        note = f" ({self.label})" if self.is_error != self.code.startswith("E") else ""
        return f"{loc}: {self.code}{note} {self.message}"

    def as_json(self, root: Path) -> dict:
        """The JSON form of a diagnostic in every report; a file inside `root` is relative to it."""
        return {"code": self.code, "message": self.message, "file": display_path(self.file, root),
                "line": self.line, "severity": self.label}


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


def restated_values(glossary: Glossary, fields: Sequence[str],
                    lenient: bool = False) -> list[Diagnostic]:
    """W008: a record's prose repeats the value of one of its own `fields`.

    The value belongs in frontmatter only; prose that copies it drifts when the
    value changes. Fenced and inline code, links, wiki-links, URLs, HTML, and
    comments are not prose. Lists, booleans, one-character values, and values
    that spell the record's own term are not checked. Reported once per field,
    at the first restatement.
    """
    diags: list[Diagnostic] = []
    for t in glossary.terms:
        try:
            meta, _ = parse_frontmatter(t.file, lenient, glossary.index)
            text = (glossary.index.entry(t.file).text if glossary.index
                    else t.file.read_text(encoding="utf-8"))
        except (InvalidRecord, OSError, UnicodeError):
            continue  # already E005
        if not isinstance(text, str):
            continue  # unreadable: parse_frontmatter has raised already
        own = {normalize(s) for s in t.spellings}
        values = {f: str(meta[f]).strip() for f in fields
                  if isinstance(meta.get(f), str)}
        values = {f: v for f, v in values.items() if len(v) > 1
                  and v.lower() not in BOOLEANS and normalize(v) not in own}
        if not values:
            continue
        document = glossary.index.entry(t.file).document if glossary.index else None
        md = document if isinstance(document, Document) else interpret(text)
        prose = mask(md.prose, [*((s, e) for s, e, _ in md.links), *md.addresses, *md.comments,
                                *(m.span() for m in EXPLICIT_RE.finditer(md.prose))])
        line_of = md.line
        for f, v in values.items():
            # A number inside a longer one (100, 10.5, 10,000, 2026-10-01, 10:30)
            # is not a restatement.
            # Prose may hard-wrap a multi-word value across lines.
            words = r"\s+".join(map(re.escape, v.split()))
            m = re.search(rf"(?<![\w.,:/-]){words}(?!\w|[.,:/-]\d)", prose, re.IGNORECASE)
            if m:
                diags.append(Diagnostic(
                    "W008", f"restated value '{v}' — prose repeats frontmatter "
                    f"'{f}'; keep the value in frontmatter only", t.file, line_of(m.start())))
    return diags


def run_checks(glossary: Glossary, refs: list[Ref],
               external_id_patterns=(), *,
               skip_unlinked: set[Path] | None = None,
               unlinked_except: Sequence[str] | None = None,
               lenient: bool = False) -> list[Diagnostic]:
    diags: list[Diagnostic] = []
    external = [re.compile(p) for p in external_id_patterns]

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

    # E002/E003/E004/E006/E013 — reference resolution, at each kind's severity
    for r in refs:
        if r.kind == "mention":
            continue
        if r.kind == "value":
            try:
                if r.historical:
                    continue
                if r.fenced:
                    if r.field not in shared_fields(r.file, glossary, lenient):
                        raise LookupError(f"no frontmatter field '{r.field}' in this file")
                else:
                    value = " ".join(value_of(glossary, r, lenient).split())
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
        if r.kind in ("field", "catalog") and any(p.fullmatch(r.target) for p in external):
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
