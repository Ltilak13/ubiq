"""Doc scanning: find references in markdown files.

What each kind matches, where, how it resolves, and what it reports lives in
the policy table in `kinds.py`; this module extracts candidate matches and asks
each kind's policy which document regions it may match in.

  wiki      — [[term]] / [[ns:term]]                       (E002/E003)
  delimiter — configured wrappers such as /term             (E002/E003)
  markdown  — Markdown link to a record or glossary path    (E002/E003, by destination)
  id        — matches of configured id_patterns             (E004)
  field     — values of configured ref_fields in frontmatter (E006)
  catalog   — values from a JSON/YAML inventory (catalog.py) (E006)
  value     — link whose #fragment names a frontmatter field   (E013)
  mention   — plain-prose occurrence of a known name        (never an error; W002)
  link      — relative link to a missing file, not a record  (W007)

Fenced code, frontmatter, and reference definitions are never scanned as prose.
Refs from `historical` files are indexed, but unresolved ones do not fail.
"""

from __future__ import annotations

import os
import re
from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

from .base import FRONTMATTER_RE, LoadError
from .blocks import Pair
from .kinds import Context, Policy
from .markdown import (
    DOC_SUFFIXES,
    MD_ESCAPE_RE,
    MD_LINK_RE,
    anchors,
    covers,
    doc_link_path,
    escaped,
    local_path,
    mask,
    read,
)
from .records import (
    Glossary,
    InvalidRecord,
    Term,
    normalize,
    shared_fields,
)

if TYPE_CHECKING:
    from .config import Config
    from .index import Index

README = Pair("ubiq:readme")

# field values that are placeholders, not references
SKIP_FIELD_VALUES = {"", "-", "—", "na", "n/a", "none", "no", "yes"}

# (?<!!) skips ![[...]] embeds/transclusions (Obsidian-style includes, not term refs)
EXPLICIT_RE = re.compile(r"(?<!!)\[\[([^\[\]|]+?)(?:\|[^\[\]]*)?\]\]")
# Agent harnesses commonly spell a relative import as ``@path/to/file.md``.
# This is matched against the interpreted prose view, so fenced examples are
# excluded along with the other Markdown syntax.
AGENT_IMPORT_RE = re.compile(
    r"(?<![\w@])@(?P<path>(?:[\w.-]+/)*[\w.-]+\.(?:markdown|mdc?))(?=$|[\s.,;:!?()])"
)
# GLOSSARY.md, SKILL.md, foo.json — wiki-link targets that are filenames, not terms
FILE_EXT_RE = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,7}$")
# A whitespace-separated token, without the brackets, quotes, and emphasis around it.
TOKEN_RE = re.compile(r"[^\s()\[\]<>`\"'*]+")
# HTML code elements: code, like a backtick span, so their words are not mentions.
HTML_CODE_RE = re.compile(r"<code(?:\s[^>]*)?>.*?</code\s*>", re.DOTALL | re.IGNORECASE)
# ATX headings start sections for unlinked-mention checks (W002).
HEADING_RE = re.compile(r"^ {0,3}#{1,6}(?=[ \t]|$)", re.MULTILINE)


def _looks_like_path(target: str) -> bool:
    """Obsidian-style file link, not a term: `[[GLOSSARY.md]]`, `[[./x]]`, `[[dir/x]]`."""
    t = target.strip()
    if "/" in t or "\\" in t:
        return True
    if t.startswith("."):
        return True
    return bool(FILE_EXT_RE.search(t))


def _path_tokens(text: str) -> list[tuple[int, int]]:
    """Spans of path-shaped tokens (`skills/x/SKILL.md`, `x.sh`), which hold no mentions.

    Sentence punctuation is trimmed first, so `a session.` is prose. A mention that is
    the whole token (`Node.js`) is still a mention; `scan_file` checks that."""
    spans = []
    for m in TOKEN_RE.finditer(text):
        token = m.group().strip(".,;:!?")
        if token and _looks_like_path(token):
            start = m.start() + m.group().index(token)
            spans.append((start, start + len(token)))
    return spans


def resolve_doc_link(source: Path, spec: str, root: Path) -> Path | None:
    """Resolve a relative file link against `source`, staying inside `root`.

    Missing files (a teaching-workspace `[[MISSION.md]]`) return None — not an error.
    """
    cand = doc_link_path(source, spec, root)
    if cand is None:
        return None
    try:
        resolved = cand.resolve()
        if not resolved.is_file() or resolved.suffix.lower() not in DOC_SUFFIXES:
            return None
        if not resolved.is_relative_to(root.resolve()):
            return None
        return resolved
    except (OSError, ValueError):
        return None


def _agent_imports(document):
    hidden = covers([*document.comments, *document.addresses])
    return (match for match in AGENT_IMPORT_RE.finditer(document.prose)
            if not hidden(match.start()) and not escaped(document.prose, match.start()))


def file_link_targets(path: Path, index: Index) -> list[Path]:
    """Existing markdown files this doc points at via path wiki-links or relative md links.
    The doc is read through `index`; raises `LoadError` when it cannot be read."""
    root, agent_imports = index.config.root, index.config.agent_imports
    document = read(path, index)
    found: list[Path] = []
    seen: set[Path] = set()
    specs: list[str] = []
    for m in EXPLICIT_RE.finditer(document.prose):
        target = m.group(1).strip()
        if not escaped(document.prose, m.start()) and _looks_like_path(target):
            specs.append(target)
    specs.extend(destination for _, _, destination in document.links)
    if agent_imports:
        specs.extend(m.group("path") for m in _agent_imports(document))
    for spec in specs:
        hit = resolve_doc_link(path, spec, root)
        if hit and hit not in seen:
            seen.add(hit)
            found.append(hit)
    return found


# Slash-command / wiki-token: one identifier, hyphens ok. Trailing `/` rejected so
# `/skills/engineering/tdd` is a path, not a `/skills` ref.
TERM_TOKEN = r"[A-Za-z][A-Za-z0-9_-]*"


@dataclass
class Delimiter:
    """An extra explicit-ref wrapper. `pattern` contains `{term}` or is a prefix."""
    regex: re.Pattern
    except_names: frozenset[str]
    only_known: bool
    qualified: re.Pattern  # matches `ns:name` in the same wrapper
    ns: tuple[str, ...]  # namespaces an unqualified token resolves in, first match wins


def compile_delimiter(pattern: str, except_names: Sequence[str] = (), only_known: bool = False,
                      ns: tuple[str, ...] = ()) -> Delimiter:
    """A delimiter from the validated `delimiters` entry in config: `"/"` or `"/{term}"`,
    or `{pattern: "/", except: [plugin], only_known: true, ns: skill}`.

    `only_known: true` matches a token only if it is already a glossary name, so
    `/tmp` and `/clear` are silent; typos of unknown names are also invisible.
    Default is strict: every `/slug` is an explicit ref (typos fail the build).
    `ns` is the namespace an unqualified `/x` resolves in, or an ordered list of them:
    `/x` resolves in the first that defines `x`. `/other:x` still qualifies.
    """
    if "{term}" not in pattern:
        pattern = f"{pattern}{{term}}"
    prefix, _, suffix = pattern.partition("{term}")
    # Not a URL (`//host`, `/tmp/foo`), relative path (`./file.md`), or HTML
    # close tag (`</picture>`). Slash-commands sit after whitespace, backticks,
    # or markdown punctuation.
    head = r"(?<![A-Za-z0-9/.<>])" + re.escape(prefix)
    tail = re.escape(suffix) + r"(?![A-Za-z0-9_/-])"
    regex = re.compile(head + r"(" + TERM_TOKEN + r")" + tail)
    # `/ns:name`: only a known namespace qualifies; see `scan_file`.
    qualified = re.compile(head + r"(" + TERM_TOKEN + r":" + TERM_TOKEN + r")" + tail)
    return Delimiter(regex, frozenset(map(normalize, except_names)), only_known, qualified, ns)


@dataclass
class Ref:
    policy: Policy  # what this kind matches, how it resolves, and what it reports
    raw: str   # text as written
    name: str  # normalized term (explicit/mention) or the id string
    ns: str | None
    file: Path
    line: int
    target: str = ""  # as written: a name, an id, a field value, or a value link's label
    historical: bool = False  # historical docs: unresolved refs do not fail
    destination: Path | None = None  # Markdown links resolve by file, not label
    section: int = 0  # ATX headings seen at or before this line (0 = before the first)
    heading: bool = False  # the reference sits on a heading line
    linked: bool = False  # mention inside a non-vocabulary link label (author linked it)
    edge: str = ""  # edge name from an `x-ubiq-ref` schema annotation; empty for other refs
    field: str = ""  # value refs: the frontmatter field the fragment or fence pattern names
    fenced: bool = False  # a configured fence use, independent of prose checks
    readme_entry: bool = False  # value refs inside a managed README section

    @property
    def kind(self) -> str:
        return self.policy.kind

    def resolve(self, glossary: Glossary) -> list[Term]:
        """Resolve consistently for checks, usage tracking, and refs queries."""
        return self.policy.resolve(glossary, self)


def field_fragment(file: Path, fragment: str, index: Index, glossary: Glossary | None = None) -> bool:
    """Whether a link fragment into `file` names a frontmatter field: the file has
    frontmatter and the fragment names none of its headings or HTML anchors.
    A heading wins over a same-named field; a fragment naming neither is a
    misspelled field. The file is read through `index`."""
    try:
        fields = shared_fields(file, index, glossary)
    except InvalidRecord:
        return False
    criteria = fields.get("criteria")
    if isinstance(criteria, dict) and fragment in criteria:
        return False  # `#AC6` in a goal record names a criterion, which is not a field to show
    return bool(fields) and fragment.lower() not in anchors(file, index)


def value_of(glossary: Glossary, ref: Ref) -> str:
    """The text of the frontmatter field a `value` ref names, for checks and renderers.

    A list of strings reads as its items joined by ", ". Raises LookupError with
    the reason when the field is absent, null, or not text. Another repository's record
    reads that repository's overlays.
    """
    path = ref.destination
    assert path is not None, "value refs always have a destination"
    owner = next((g for g in glossary.external.values() if path in g.by_file), glossary)
    where = Path(os.path.relpath(path, ref.file.resolve().parent)).as_posix()
    try:
        fields = shared_fields(path, owner.index, owner)
    except InvalidRecord as exc:
        raise LookupError(f"{where}: {exc}") from None
    if ref.field not in fields:
        raise LookupError(f"no field or heading '{ref.field}' in {where}")
    value = fields[ref.field]
    if value is None:
        raise LookupError(f"{where} has no value for field '{ref.field}'")
    if isinstance(value, str):
        return value
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return ", ".join(value)
    raise LookupError(f"field '{ref.field}' in {where} is not text or a list of "
                      "text; link a scalar field")


def label_text(label: str) -> str:
    """A link label as plain text: one enclosing code span is literal, one
    enclosing emphasis is dropped, other backslash escapes are undone, and
    whitespace runs read as one space."""
    text = label.strip()
    emphasis = re.fullmatch(r"(\*{1,3}|_{1,3})(?=\S)(.+?)(?<=\S)\1", text, re.DOTALL)
    text = emphasis[2] if emphasis else text
    code = re.fullmatch(r"(`+)(.*?)\1", text, re.DOTALL)
    text = code[2] if code else MD_ESCAPE_RE.sub(r"\1", text)
    return " ".join(text.split())


def _readme_sections(text: str, comments: Sequence[tuple[int, int]]) -> list[tuple[int, int]]:
    """Spans between standalone README markers, outside frontmatter, code, and other comments.

    A marker is standalone when it is the only text on its line, indented by at most three
    spaces. A pair counts only when both of its markers are HTML comments of their own.
    """
    lines = text.splitlines(keepends=True)
    starts = [0]
    for line in lines:
        starts.append(starts[-1] + len(line))

    def marker(number: int) -> tuple[int, int, bool]:
        """Where the marker on line `number` starts and ends, and whether it is standalone."""
        line = lines[number - 1]
        indent = line[:len(line) - len(line.lstrip())]
        begin = starts[number - 1] + len(indent)
        return begin, starts[number - 1] + len(line.rstrip()), len(indent) <= 3 and "\t" not in indent

    own = set(comments)
    sections: list[tuple[int, int]] = []
    for block in README.parse(text):
        if block.problem:
            continue
        open_start, open_end, open_ok = marker(block.line)
        close_start, close_end, close_ok = marker(block.end)
        if not (open_ok and close_ok and (open_start, open_end) in own and (close_start, close_end) in own):
            continue
        sections.append((open_end, close_start))
    return sections


def _field_refs(fm_text: str, meta: Mapping | Exception, path: Path, ref_fields: tuple[str, ...],
                policy: Policy, errors: list[str]) -> list[Ref]:
    """Field refs from the parsed frontmatter `meta` (`Entry.vocabulary`), appending a
    malformed declaration, or the parse error, to `errors` (E005)."""
    refs: list[Ref] = []
    if isinstance(meta, Exception):
        errors.append(str(meta))
        return refs
    lines = fm_text.splitlines()
    for fld in ref_fields:
        vals = meta.get(fld)
        if vals is None:
            continue
        vals = vals if isinstance(vals, list) else [vals]
        if not all(isinstance(v, str) for v in vals):
            errors.append(f"{fld}: expected a string or list of strings")
            continue
        line = next((i + 2 for i, ln in enumerate(lines)
                     if re.match(rf"^{re.escape(fld)}\s*:", ln)), 1)
        for v in vals:
            v = v.strip().strip("'\"")
            if not v or v.lower() in SKIP_FIELD_VALUES:
                continue
            refs.append(Ref(policy, f"{fld}: {v}", normalize(v), None, path,
                            line, target=v))
    return refs


def _mention_pattern(name: str) -> str:
    """Regex for a name as written: a name with no spaces needs `-` or `_`."""
    words = re.split(r"[\s_-]+", name.strip())
    slug = len(name.split()) == 1
    return (r"[_-]+" if slug else r"[\s_-]+").join(re.escape(w) for w in words if w)


class _FileScan:
    """The refs of one document, found in passes that share its policies, spans, and mention pattern."""

    def __init__(self, path: Path, glossary: Glossary, cfg: Config):
        self.path = path
        self.glossary = glossary
        self.cfg = cfg
        self.document = read(path, glossary.index)
        self.text = self.document.text
        self.policies = cfg.policies
        self.refs: list[Ref] = []
        self.link_spans: list[tuple[int, int]] = []
        self.delim_spans: list[tuple[int, int]] = []
        self.mention_re: re.Pattern | None = None

    def line_of(self, pos: int) -> int:
        return self.document.line(pos)

    def view(self, policy: Policy, claimed: list[tuple[int, int]]):
        """The text a kind searches, and whether a match start is admitted.

        Code a kind does not scan is masked, since it must not form tokens.
        Addresses and comments are skipped by match start instead, so blanked
        text cannot create new token boundaries.
        """
        document = self.document
        source = document.delimiters if Context.INLINE_CODE in policy.scans else document.prose
        blocked = [*([] if Context.ADDRESS in policy.scans else document.addresses),
                   *([] if Context.COMMENT in policy.scans else document.comments)]
        covered = covers(blocked)
        return mask(source, claimed), lambda pos: not covered(pos)

    def frontmatter(self, invalid: list[tuple[Path, str]] | None) -> None:
        path, cfg = self.path, self.cfg
        fm = FRONTMATTER_RE.match(self.text)
        if fm and cfg.ref_fields:
            errors: list[str] = []
            loaded = self.glossary.index.vocabulary(path)
            meta = loaded if isinstance(loaded, Exception) else loaded[0]
            self.refs += _field_refs(fm.group(1), meta, path, cfg.ref_fields, self.policies["field"], errors)
            if invalid is not None:
                # A record's own parse error is already reported once.
                reported = {(p.resolve(), msg) for p, msg in invalid}
                invalid += [(path, msg) for msg in errors if (path.resolve(), msg) not in reported]

    def links(self) -> None:
        path, cfg, text, document, glossary = self.path, self.cfg, self.text, self.document, self.glossary
        line_of, refs = self.line_of, self.refs
        markdown, link = self.policies["markdown"], self.policies["link"]
        _, admits = self.view(markdown, [])
        _, link_admits = self.view(link, [])
        value = self.policies["value"]
        _, value_admits = self.view(value, [])
        readme_entry = covers(_readme_sections(text, document.comments))
        in_comment = covers(document.comments)
        for start, end, spec in document.links:
            try:
                url = urlsplit(spec)
            except ValueError:  # `http://[oops`: not a local link, so not a value ref
                url = urlsplit("")
            fragment = unquote(url.fragment)
            if fragment and value_admits(start) and not (url.scheme or url.netloc or url.query):
                # A heading wins over a same-named field; in a file with
                # frontmatter, a fragment naming neither is a misspelled field.
                file = path if not url.path else doc_link_path(path, spec, cfg.root)
                if (file is not None and file.is_file()
                        and field_fragment(file, fragment, glossary.index, glossary)):
                    found = MD_LINK_RE.match(document.delimiters, start)
                    label = label_text(found["label"]) if found else ""
                    refs.append(Ref(value, text[start:end], "", None, path, line_of(start),
                                    target=label, field=fragment, destination=file.resolve(),
                                    readme_entry=readme_entry(start) and not in_comment(start)))
            destination = doc_link_path(path, spec, cfg.root)
            if destination is not None and (
                    glossary.at(destination.resolve(), fragment)
                    or any(rule.glob.matches(destination) for rule in cfg.glossary)):
                if admits(start):
                    refs.append(Ref(markdown, text[start:end], "", None, path, line_of(start),
                                    target=spec, destination=destination.resolve()))
                    self.link_spans.append((start, end))
                continue
            local = local_path(path, spec, cfg.root)
            if (local is not None and link_admits(start) and not local.exists()
                    and local.resolve().is_relative_to(cfg.root.resolve())):
                refs.append(Ref(link, text[start:end], "", None, path, line_of(start),
                                target=spec, destination=local))

    def agent_imports(self) -> None:
        path, cfg, link = self.path, self.cfg, self.policies["link"]
        if cfg.agent_imports:
            for match in _agent_imports(self.document):
                spec = match.group("path")
                local = local_path(path, spec, cfg.root)
                if (local is not None and not local.is_file()
                        and local.resolve().is_relative_to(cfg.root.resolve())):
                    self.refs.append(Ref(link, match.group(), "", None, path, self.line_of(match.start()),
                                         target=spec, destination=local))

    def wiki(self) -> None:
        glossary, wiki = self.glossary, self.policies["wiki"]
        source, admits = self.view(wiki, self.link_spans)
        for m in EXPLICIT_RE.finditer(source):
            if escaped(source, m.start()) or not admits(m.start()):
                continue
            target = m.group(1).strip()
            ns, name = glossary.split(target)
            # Path-shaped wiki-links are file refs, not terms — unless the name is
            # actually a defined term (`[[SKILL.md]]` in a repo that named that file).
            if _looks_like_path(target) and not (ns and "/" in ns) and not glossary.resolve(name, ns):
                continue
            self.refs.append(Ref(wiki, m.group(0), normalize(name), ns, self.path,
                                 self.line_of(m.start()), target=name.strip()))

    def delimiters(self) -> None:
        glossary, delimiter = self.glossary, self.policies["delimiter"]
        source, admits = self.view(delimiter, self.link_spans)
        # Two delimiters with one pattern both match a qualified `/ns:name`, which
        # names one term whichever delimiter matched it, so emit it once.
        qualified_seen: set[tuple[int, int]] = set()
        for delim in self.cfg.delimiters:
            for m in delim.regex.finditer(source):
                if not admits(m.start()):
                    continue
                # `/ns:name` is qualified only when `ns` is a namespace here; otherwise
                # the colon is not ours and `/ns` is read as before.
                raw, end, target = m.group(0), m.end(), m.group(1)
                name, qualified = normalize(target), False
                ns = next((n for n in delim.ns if glossary.resolve(name, n)),
                          delim.ns[0] if delim.ns else None)
                if q := delim.qualified.match(source, m.start()):
                    qns, qname = glossary.split(q.group(1))
                    if qns is not None:
                        if (m.start(), q.end()) in qualified_seen:
                            continue
                        raw, end, target = q.group(0), q.end(), q.group(1)
                        ns, name, qualified = qns, normalize(qname), True
                if name in delim.except_names:
                    continue
                if delim.only_known and not glossary.resolve(name, ns):
                    continue
                if qualified:
                    qualified_seen.add((m.start(), end))
                self.refs.append(Ref(delimiter, raw, name, ns, self.path,
                                     self.line_of(m.start()), target=target))
                self.delim_spans.append((m.start(), end))

    def ids(self) -> None:
        # A ticket URL (`https://tracker/UB-9`) is an address, not an id reference.
        id_policy = self.policies["id"]
        source, admits = self.view(id_policy, self.link_spans)
        for pattern in self.cfg.id_patterns:
            for m in pattern.finditer(source):
                if admits(m.start()):
                    self.refs.append(Ref(id_policy, m.group(0), m.group(0), None, self.path,
                                         self.line_of(m.start()), target=m.group(0)))

    def mentions(self) -> None:
        # Plain mentions of known terms/aliases (longest-first so multiword terms win).
        # A slug name (`grill-me`) needs a hyphen or underscore, so the phrase
        # "grill me" is prose; a spaced name (`issue tracker`) takes any separator.
        # Lookarounds, not `\b`, so names that start or end in punctuation (`C++`,
        # `.NET`) still match as whole words.
        names = sorted({_mention_pattern(n) for t in self.glossary.terms
                        for n in t.spellings or t.names()},
                       key=len, reverse=True)
        mention = self.policies["mention"]
        self.mention_re = (re.compile(r"(?<!\w)(" + "|".join(names) + r")(?!\w)", re.IGNORECASE)
                           if names else None)
        if self.mention_re is None:
            return
        source, admits = self.view(mention, self.link_spans)
        explicit_spans = [(m.start(), m.end()) for m in EXPLICIT_RE.finditer(source)]
        html_code = [m.span() for m in HTML_CODE_RE.finditer(source)]
        claimed = covers(explicit_spans + self.delim_spans + self.link_spans + html_code)
        paths = _path_tokens(source)
        in_path = covers(paths)
        whole_tokens = set(paths)
        # Labels of other links stay mentions (they still count as use) but
        # are linked.
        vocabulary = set(self.link_spans)
        in_label = covers([(a, b) for a, b, _ in self.document.links if (a, b) not in vocabulary])
        for m in self.mention_re.finditer(source):
            if claimed(m.start()) or not admits(m.start()):
                continue
            if in_path(m.start()) and m.span() not in whole_tokens:
                continue
            self.refs.append(Ref(mention, m.group(0), normalize(m.group(0)), None,
                                 self.path, self.line_of(m.start()), linked=in_label(m.start())))

    def fences(self) -> None:
        cfg, text, value, mention = self.cfg, self.text, self.policies["value"], self.policies["mention"]
        blocks = self.document.blocks(cfg.fences) if cfg.fences else []
        for language, start, end in blocks:
            rule = cfg.fences[language]
            body = text[start:end]
            for pattern in rule.value_refs:
                for match in pattern.finditer(body):
                    if field := match.group(1):
                        self.refs.append(Ref(value, match[0], "", None, self.path,
                                             self.line_of(start + match.start(1)), field=field,
                                             destination=self.path.resolve(), fenced=True))
            if rule.terms and self.mention_re is not None:
                for match in self.mention_re.finditer(body):
                    self.refs.append(Ref(mention, match[0], normalize(match[0]), None, self.path,
                                         self.line_of(start + match.start()), fenced=True))

    def sections(self) -> None:
        # Fences, inline code, and frontmatter are already blank in `prose`.
        heading_lines = [self.line_of(m.start()) for m in HEADING_RE.finditer(self.document.prose)]
        headings = set(heading_lines)
        for ref in self.refs:
            ref.section = bisect_right(heading_lines, ref.line)
            ref.heading = ref.line in headings


def scan_file(path: Path, glossary: Glossary, cfg: Config,
              invalid: list[tuple[Path, str]] | None = None) -> list[Ref]:
    """The refs in the document at `path`, read through `glossary.index`.
    Raises `LoadError` when the document cannot be read."""
    scan = _FileScan(path, glossary, cfg)
    scan.frontmatter(invalid)
    scan.links()
    scan.agent_imports()
    scan.wiki()
    scan.delimiters()
    scan.ids()
    scan.mentions()
    scan.fences()
    scan.sections()
    return scan.refs


def scan_docs(paths: list[Path], glossary: Glossary, cfg: Config,
              historical: set[Path] | None = None,
              invalid: list[tuple[Path, str]] | None = None) -> list[Ref]:
    """The refs in each document of `paths`, read through `glossary.index`."""
    hist = {p.resolve() for p in (historical or [])}
    refs: list[Ref] = []
    for p in sorted(paths):
        try:
            found = scan_file(p, glossary, cfg, invalid)
        except LoadError as exc:
            if invalid is None:
                raise
            if not any(path.resolve() == p.resolve() for path, _ in invalid):
                invalid.append((p, f"cannot read document: {exc}"))
            continue
        if p.resolve() in hist:
            for r in found:
                r.historical = True
        refs.extend(found)
    return refs
