"""The Markdown subset ubiq reads, interpreted once per text.

A `Document` answers what is prose, where its links go, which line an offset is
on, which anchors it defines, and which fenced blocks it holds. Every view keeps
the source's offsets and newlines, so an offset found in one view names the same
line in all of them. `read` takes a file's `Document` from the record index, so the
scanner, link closure, anchors, and edge checks share one interpretation of a file per
index; `interpret` builds a new one for text that is not a file.

`blank_code` serves text that is not a Markdown file, such as commit messages
and issue bodies: it hides code and nothing else.
"""

from __future__ import annotations

import os
import re
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Container, Iterable, Iterator
from functools import cached_property
from html import unescape
from html.entities import html5
from pathlib import Path
from string import punctuation
from typing import TYPE_CHECKING
from urllib.parse import quote, unquote, urlsplit

from .base import FRONTMATTER_RE

if TYPE_CHECKING:
    from .index import Index

FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
MD_DESTINATION = r"<[^>\n]*>|(?:\\.|[^()\s]|\([^()\n]*\))+"
MD_TITLE = r"(?:[ \t]+(?:\"[^\"\n]*\"|'[^'\n]*'|\([^()\n]*\)))?"
MD_DEFINITION_RE = re.compile(
    r"^ {0,3}\[(?P<label>(?:\\.|[^\[\]\n])+)\]:[ \t]*"
    r"(?P<destination>" + MD_DESTINATION + r")" + MD_TITLE + r"[ \t]*$",
    re.MULTILINE,
)
# Consume images and complete reference usages too, so their suffixes cannot
# become accidental shortcut links. Nested labels are outside this grammar.
MD_LINK_RE = re.compile(
    r"(?P<image>!)?\[(?P<label>(?:\\.|[^\[\]\n])*)\]"
    r"(?:\([ \t]*(?P<destination>" + MD_DESTINATION + r")" + MD_TITLE
    + r"[ \t]*\)|\[(?P<reference>(?:\\.|[^\[\]\n])*)\])?"
)
MD_ESCAPE_RE = re.compile(r"\\([" + re.escape(punctuation) + r"])")
MD_ENTITY_RE = re.compile(
    r"&(?:#[0-9]{1,7}|#[xX][0-9a-fA-F]{1,6}|[A-Za-z][A-Za-z0-9]{1,31});")
# Raw HTML open/close tags, per the CommonMark grammar: attributes may span
# lines and need no value (`<details open>`). "x < y" is prose: no tag name.
HTML_TAG_RE = re.compile(
    r"</[A-Za-z][A-Za-z0-9-]*\s*>"
    r"|<[A-Za-z][A-Za-z0-9-]*"
    r"(?:\s+[A-Za-z_:][A-Za-z0-9_.:-]*"
    r"(?:\s*=\s*(?:[^\s\"'=<>`]+|'[^']*'|\"[^\"]*\"))?)*\s*/?>")
# Bare URLs (`scheme://`, `www.`), emails, and `<scheme:...>` / `<a@b.c>`
# autolinks: addresses, not prose mentions.
URL_RE = re.compile(r"<[A-Za-z][A-Za-z0-9+.-]*:[^\s<>]*>|<[^\s<>@]+@[^\s<>]+>"
                    # Lookbehinds, not `\b`: `\b` re-enters every dotted run (quadratic).
                    r"|(?:(?<![A-Za-z0-9+.-])[A-Za-z][A-Za-z0-9+.-]*://|\bwww\.)"
                    r"[^\s<>()\[\]`]+"  # a closing backtick ends a URL in code
                    # The domain ends in a letter TLD, so `tdd@2.0` is a pin, not an email.
                    r"|(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b")
# HTML comments are not rendered, so their words are not prose mentions.
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
DOC_SUFFIXES = {".md", ".markdown", ".mdc"}
# `<a id="x">` and `<a name="x">` anchors, which a fragment may name like a heading.
HTML_ANCHOR_RE = re.compile(r"<[A-Za-z][^>]*?\s(?:id|name)\s*=\s*[\"']?([^\"'\s>]+)")
SETEXT_RE = re.compile(r" {0,3}(?:=+|-+)[ \t]*$")
# Block quote and list markers may open the line before an ATX heading.
BLOCK_PREFIX = r" {0,3}(?:(?:>|[-+*]|\d{1,9}[.)])[ \t]+ {0,3})*"
ATX_RE = re.compile(BLOCK_PREFIX + r"#{1,6}(?:[ \t]+(.*?))?[ \t]*#*[ \t]*$")
# An ATX heading that starts its line: the level marks and the heading text.
OUTLINE_RE = re.compile(r" {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*#*[ \t]*$")
CONTAINER_RE = re.compile(r" {0,3}(?:>|[-+*][ \t]|\d{1,9}[.)][ \t])")
EMPHASIS_RE = re.compile(r"(?<![\w*])(\*{1,3}|_{1,3})(?=\S)(.+?)(?<=\S)\1(?![\w*])")
# One-line **strong** or __strong__ text; ***both*** is strong too. `__` that
# touches a word character on the outside is literal (snake__case__).
BOLD_RE = re.compile(r"\*\*(?!\s)([^*\n]+?)(?<!\s)\*\*"
                     r"|(?<!\w)__(?!\s)([^_\n]+?)(?<!\s)__(?!\w)")

Span = tuple[int, int]
Link = tuple[int, int, str]
Block = tuple[str, int, int]


def local_path(source: Path, spec: str, root: Path | None = None) -> Path | None:
    """Return a relative link's local destination, including missing files.

    URLs, anchor-only links, and root-relative paths (`/x`) have none.
    """
    try:
        destination = spec.strip().removeprefix("<").removesuffix(">")
        url = urlsplit(MD_ESCAPE_RE.sub(r"\1", destination))
        if url.scheme or url.netloc or not url.path or url.path.startswith("/"):
            return None
        candidate = Path(os.path.abspath(source.parent / unquote(url.path)))
        if root is not None and not candidate.is_relative_to(root.absolute()):
            return None
        return candidate
    except ValueError:
        return None


def doc_link_path(source: Path, spec: str, root: Path | None = None) -> Path | None:
    """Return a local Markdown destination, including missing files."""
    candidate = local_path(source, spec, root)
    return candidate if candidate and candidate.suffix.lower() in DOC_SUFFIXES else None


def blank(text: str) -> str:
    """Keep source offsets and line numbers while hiding syntax."""
    return "".join(c if c == "\n" else " " for c in text)


def mask(text: str, spans) -> str:
    """`text` with each span blanked; offsets and newlines are kept."""
    parts: list[str] = []
    end = 0
    for start, stop in sorted(spans):
        if stop <= end:
            continue
        start = max(start, end)
        parts.extend((text[end:start], blank(text[start:stop])))
        end = stop
    parts.append(text[end:])
    return "".join(parts)


def escaped(text: str, pos: int) -> bool:
    """Whether the character at `pos` follows an odd run of backslashes."""
    start = pos
    while start and text[start - 1] == "\\":
        start -= 1
    return (pos - start) % 2 == 1


def covers(spans):
    """Return pos -> whether any half-open span holds pos. Spans may overlap."""
    starts: list[int] = []
    ends: list[int] = []
    for start, end in sorted(spans):
        if ends and start <= ends[-1]:
            ends[-1] = max(ends[-1], end)
        else:
            starts.append(start)
            ends.append(end)
    return lambda pos: (i := bisect_right(starts, pos) - 1) >= 0 and pos < ends[i]


class _AnyLanguage:
    """Every info string, so a fence pass collects every block."""

    def __contains__(self, _language: object) -> bool:
        return True


_ANY_LANGUAGE = _AnyLanguage()


def fence_lines(lines: Iterable[str]) -> Iterator[tuple[str, str, str]]:
    """Each line with its place in fenced code, as (line, role, language).

    The role is "open" for a line that opens a fence, "body" for a line inside one,
    "close" for the line that closes it, and "" outside. The language is the first word
    of the opening line's info string, on every line of the fence. An opening fence
    stands at most three spaces in, and a backtick fence's info string holds no backtick.
    A closing fence repeats the opening character at least as often and carries no info
    string. A fence the text never closes runs to the end.
    """
    fence = language = ""
    for line in lines:
        match = FENCE_RE.match(line.rstrip("\r\n"))
        if fence:
            closing = bool(match and match[1][0] == fence[0] and len(match[1]) >= len(fence)
                           and not match[2].strip())
            yield line, "close" if closing else "body", language
            if closing:
                fence = language = ""
        elif match and not (match[1][0] == "`" and "`" in match[2]):
            fence = match[1]
            tokens = match[2].split(maxsplit=1)
            language = tokens[0] if tokens else ""
            yield line, "open", language
        else:
            yield line, "", ""


def _blank_fences(text: str, languages: Container[str] = (),
                  blocks: list[Block] | None = None) -> str:
    """Mask fences and optionally collect the body offsets of selected languages."""
    offset = start = 0
    lines: list[str] = []
    previous = ""
    language = ""
    for line, role, language_now in fence_lines(text.splitlines(keepends=True)):
        if role:
            lines.append(blank(line))
            if role == "open":
                start = offset + len(line)
            elif role == "close" and blocks is not None and language_now in languages:
                blocks.append((language_now, start, offset))
        else:
            lines.append(line)
        previous, language = role, language_now
        offset += len(line)
    if previous in ("open", "body") and blocks is not None and language in languages:
        blocks.append((language, start, offset))
    return "".join(lines)


def _inline_spans(text: str) -> list[Span]:
    """Inline code spans, backticks included: matching runs, unescaped openers."""
    ticks = list(re.finditer(r"`+", text))
    spans: list[Span] = []
    following: dict[str, int] = {}
    closers: dict[int, int] = {}
    for index in range(len(ticks) - 1, -1, -1):
        marker = ticks[index].group()
        if marker in following:
            closers[index] = following[marker]
        following[marker] = index
    i = 0
    while i < len(ticks):
        opener = ticks[i]
        if escaped(text, opener.start()):
            i += 1
            continue
        closer = closers.get(i)
        if closer is None:
            i += 1
        else:
            spans.append((opener.start(), ticks[closer].end()))
            i = closer + 1
    return spans


def _blank_inline(text: str) -> str:
    return mask(text, _inline_spans(text))


def blank_code(text: str, fences: list[Block] | None = None) -> str:
    """`text` with fenced and inline code blanked, offsets kept, for text that is not a
    Markdown file. Collects every fenced block, whatever its info string, into `fences`."""
    return _blank_inline(_blank_fences(text, _ANY_LANGUAGE, fences))


def _reference_label(label: str) -> str:
    return " ".join(MD_ESCAPE_RE.sub(r"\1", label).split()).casefold()


def _heading_text(heading: str) -> str:
    """Heading text as rendered: no tags, link syntax, or emphasis markers."""
    text = re.sub(r"<[^>]*>", "", unescape(heading))
    text = re.sub(r"!?\[([^\]]*)\](?:\([^)]*\)|\[[^\]]*\])?", r"\1", text)
    return EMPHASIS_RE.sub(r"\2", text).strip()


def _slug(heading: str) -> str:
    """The GitHub anchor for heading text, without the duplicate suffix."""
    return re.sub(r"[^\w\- ]", "", _heading_text(heading).lower()).replace(" ", "-")


class Document:
    """One Markdown text, interpreted on first use and then kept.

    Views blank what they leave out, so offsets and line numbers match `text`:

    - `body`: frontmatter and fenced code blanked.
    - `delimiters`: `body` without reference definitions; inline code stays,
      since delimiters match there.
    - `prose`: `delimiters` without inline code.

    Treat every view as read-only: documents are shared through the cache.
    """

    def __init__(self, text: str):
        self.text = text

    @cached_property
    def _unfronted(self) -> str:
        fm = FRONTMATTER_RE.match(self.text)
        return blank(fm.group()) + self.text[fm.end():] if fm else self.text

    @cached_property
    def _fenced(self) -> tuple[str, tuple[Block, ...]]:
        found: list[Block] = []
        body = _blank_fences(self._unfronted, _ANY_LANGUAGE, found)
        return body, tuple(found)

    @property
    def body(self) -> str:
        return self._fenced[0]

    @cached_property
    def _interpreted(self) -> tuple[str, str, tuple[Link, ...], tuple[Span, ...], tuple[Span, ...]]:
        fenced = self.body
        outside_inline = _blank_inline(fenced)
        definitions: dict[str, str] = {}
        definition_spans: list[Span] = []
        for m in MD_DEFINITION_RE.finditer(fenced):
            if outside_inline[m.start("label") - 1] != "[":
                continue
            definitions.setdefault(_reference_label(m['label']), m['destination'])
            definition_spans.append(m.span())
        delimiters = mask(fenced, definition_spans)
        prose = _blank_inline(delimiters)
        links: list[Link] = []
        destinations: list[Span] = []
        for m in MD_LINK_RE.finditer(prose):
            if m["destination"] is not None:
                destinations.append(m.span("destination"))
            start = m.start()
            if m["image"] and escaped(prose, start):
                start += 1  # An escaped exclamation mark is prose, not an image.
            elif m["image"] or escaped(prose, start):
                continue
            if start and prose[start - 1] == "[":
                continue
            destination = m['destination']
            if destination is None:
                label = m['reference'] if m['reference'] else m['label']
                destination = definitions.get(_reference_label(label))
            if destination is not None:
                if destination.startswith("<") and destination.endswith(">"):
                    destination = destination[1:-1]
                # Decode complete entities once. html.unescape alone also consumes
                # unterminated entities and valid prefixes of unknown entity names.
                destination = MD_ENTITY_RE.sub(
                    lambda m: unescape(m[0]) if m[0].startswith("&#")
                    else html5.get(m[0][1:], m[0]), destination)
                # Preserve decoded brackets and whitespace as URL data. Consumers
                # must not mistake them for source delimiters or discard controls.
                destination = quote(MD_ESCAPE_RE.sub(r"\1", destination), safe="/:?#[]@!$&'()*+,;=%")
                links.append((start, m.end(), destination))
        # Found in `delimiters`, which keeps inline code, because delimiters match
        # there; comments in `prose`, so a code span such as `<!--` opens none.
        addresses = (destinations + [m.span() for m in URL_RE.finditer(delimiters)]
                     + [m.span() for m in HTML_TAG_RE.finditer(delimiters)])
        comments = [m.span() for m in HTML_COMMENT_RE.finditer(prose)]
        return prose, delimiters, tuple(links), tuple(addresses), tuple(comments)

    @property
    def prose(self) -> str:
        return self._interpreted[0]

    @property
    def delimiters(self) -> str:
        return self._interpreted[1]

    @property
    def links(self) -> tuple[Link, ...]:
        """(start, end, destination) of each link: source offsets, normalized URL destinations."""
        return self._interpreted[2]

    @property
    def addresses(self) -> tuple[Span, ...]:
        """Spans that hold addresses, not prose: link and image destinations, bare
        URLs and emails, and HTML tags (`(/setup.md)`, `?next=/home`,
        `href="/install"`). Neither delimiters nor mentions match inside them."""
        return self._interpreted[3]

    @property
    def comments(self) -> tuple[Span, ...]:
        """HTML comments: not rendered, so no mentions. Delimiters still match there."""
        return self._interpreted[4]

    @cached_property
    def _newlines(self) -> list[int]:
        return [m.start() for m in re.finditer("\n", self.text)]

    def line(self, pos: int) -> int:
        """The one-based line of offset `pos`."""
        return bisect_left(self._newlines, pos) + 1

    def blocks(self, languages: Container[str]) -> list[Block]:
        """(language, start, end) of each fenced block body in `languages`, outside comments."""
        found = [block for block in self._fenced[1] if block[0] in languages]
        if found:
            # Locate openers in prose so a comment marker inside real code cannot
            # hide a later block. Look for its closer in the source since the
            # fences may have masked a closer inside a commented-out example.
            text, prose = self._unfronted, self.prose
            comment_spans = []
            end = 0
            for opener in re.finditer("<!--", prose):
                if opener.start() >= end:
                    closer = text.find("-->", opener.end())
                    end = len(text) if closer == -1 else closer + 3
                    comment_spans.append((opener.start(), end))
            in_comment = covers(comment_spans)
            found = [block for block in found
                     if not in_comment(text.rfind("\n", 0, block[1] - 1) + 1)]
        return found

    @cached_property
    def anchors(self) -> frozenset[str]:
        """GitHub-style anchors for the ATX and setext headings, plus the HTML
        `id`/`name` anchors in prose."""
        # Comments and code are not rendered as anchors.
        html = {a.lower() for a in HTML_ANCHOR_RE.findall(mask(self.prose, self.comments))}
        return frozenset(html | self.headings.keys())

    @cached_property
    def outline(self) -> list[tuple[int, int, str]]:
        """The line, level and rendered text of each ATX heading that starts its line, in order,
        outside frontmatter and fenced code."""
        found = []
        for number, line in enumerate(self.body.splitlines(), 1):
            if (m := OUTLINE_RE.match(line)):
                found.append((number, len(m[1]), _heading_text(m[2] or "")))
        return found

    @cached_property
    def headings(self) -> dict[str, str]:
        """Each heading's anchor slug and its text as rendered."""
        slugs: dict[str, str] = {}
        seen: Counter[str] = Counter()
        paragraph: list[str] = []
        for line in self.body.splitlines():
            m = ATX_RE.match(line)
            heading = (m.group(1) or "") if m else None
            if heading is None and paragraph and SETEXT_RE.match(line):
                heading = " ".join(paragraph)
            if heading is not None or not line.strip() or CONTAINER_RE.match(line):
                paragraph = []
            else:
                paragraph.append(line.strip())
            if heading is None:
                continue
            slug = _slug(heading)
            slugs[f"{slug}-{seen[slug]}" if seen[slug] else slug] = _heading_text(heading)
            seen[slug] += 1
        return slugs

    def inline_code(self) -> list[tuple[int, str]]:
        """(line, content) of each inline code span outside frontmatter and fences."""
        out = []
        for start, end in _inline_spans(self.body):
            span = self.body[start:end]
            ticks = len(span) - len(span.lstrip("`"))
            out.append((self.line(start), span[ticks:len(span) - ticks]))
        return out

    def bold(self) -> list[tuple[int, str]]:
        """(line, content) of each bold span in prose: outside frontmatter, fences,
        reference definitions, and inline code."""
        prose = self.prose
        return [(self.line(m.start()), m[1] or m[2]) for m in BOLD_RE.finditer(prose)
                if not escaped(prose, m.start())]


def interpret(text: str) -> Document:
    """A `Document` for `text`. A file's `Document` comes from `read`, which shares it."""
    return Document(text)


def read(path: Path, index: Index) -> Document:
    """The `Document` for the file at `path`, read as UTF-8 through `index`, which shares
    it with every other reader. Raises `LoadError` when the file cannot be read."""
    document = index.entry(path).document
    if isinstance(document, Exception):
        raise type(document)(str(document)) from document.__cause__
    return document


def anchors(path: Path, index: Index) -> frozenset[str]:
    """The anchors of the Markdown file at `path`, read through `index`, or none if it
    cannot be read."""
    document = index.entry(path).document
    return frozenset() if isinstance(document, Exception) else document.anchors
