"""Carry an edited field-link label back to frontmatter: `ubiq sync` (plan view-sync).

A field link such as `[15](#pct)` shows a frontmatter field in prose, and `ubiq check`
reports E013 when its label differs from the field. A field link has no marker to hold a
baseline, so decision 0021 takes it from git: the label and the field's value at `HEAD`,
when they agree there. A run then compares the label now (V), the value now (F), and that
baseline (B), and `baseline.verdict` names what follows:

- the label changed: the field takes the label, typed through the record's schema, and
  every other label of the field is rewritten to match;
- the value changed: the label is rewritten;
- both changed and disagree, or two labels of one field changed to different text: the
  run reports them and writes nothing.

`plan_field_links` returns the edits for `view_edits.plan_sync` to apply: label
replacements by offset into each document as it is, and field assignments by name.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import NoReturn
from urllib.parse import unquote

import yaml
from referencing.exceptions import Unresolvable

from .base import FRONTMATTER_RE, MISSING, field_at
from .baseline import Problem, Verdict, verdict
from .check import restatements
from .index import Index
from .markdown import fence_lines
from .revision import run_git
from .scan import label_text as plain
from .schemas import bound_schema

LABEL = re.compile(r"(?:[^\[\]\\\n]|\\.)*")
LINK = re.compile(rf"(?<!!)\[(?P<label>{LABEL.pattern})\]\((?P<dest>[^()\s#]*)#(?P<field>[^()\s#]+)\)")
WRAP = re.compile(r"(?P<open>\*{1,3}|_{1,3}|`+)(?P<inner>.+?)(?P=open)", re.DOTALL)


@dataclass(frozen=True)
class Rewritten:
    """A field edit made: `text` is the file as it now reads."""

    text: str


@dataclass(frozen=True)
class Cannot:
    """A field edit that cannot be made in place, and why."""

    reason: str


Edited = Rewritten | Cannot


def never(value: NoReturn) -> NoReturn:
    """Ends a `match` over `Edited` that names every case; mypy fails the call when one is missing."""
    raise AssertionError(f"unhandled {value!r}")


@dataclass
class Edits:
    """What a run changes in one file: label spans of the text as it is, then fields by name."""

    labels: list[tuple[int, int, str]] = field(default_factory=list)
    fields: list[tuple[str, Callable[[str], Edited]]] = field(default_factory=list)

    def apply(self, text: str) -> tuple[str, list[tuple[str, str]]]:
        """The edited text, and the description and reason of each field edit that could not be made."""
        for start, end, label in sorted(set(self.labels), reverse=True):
            text = text[:start] + label + text[end:]
        failed = []
        for description, edit in self.fields:
            match edit(text):
                case Rewritten(new):
                    text = new
                case Cannot(reason):
                    failed.append((description, reason))
                case other:
                    never(other)
        return text, failed


@dataclass(frozen=True)
class Link:
    path: Path        # the document that holds the link
    line: int
    start: int        # the label's offsets in the document's text
    end: int
    raw: str          # the label as written
    record: Path      # the file whose frontmatter holds the field
    field: str
    index: int        # its position among the document's links to this field


def relabel(raw: str, value: str) -> str:
    """A label that reads as `value`, keeping the emphasis or code span around `raw` when it can.

    Brackets and backslashes are escaped. A leading emphasis or code mark is escaped
    when the reader would take it for a wrapper. A code span cannot hold an escape, so
    a value it cannot show as written loses the span.
    """
    text = re.sub(r"([\\\[\]])", r"\\\1", value)
    forms = [text, "\\" + text]
    wrapped = WRAP.fullmatch(raw.strip())
    if wrapped:
        mark = wrapped["open"]
        inner = forms if "`" not in mark else [] if "`" in value else [value]
        forms = [f"{mark}{form}{mark}" for form in inner] + forms
    return next((form for form in forms if LABEL.fullmatch(form) and plain(form) == value), text)


def links(text: str, path: Path) -> list[Link]:
    """The field links in `text`, the document at `path`, outside fenced code."""
    found: list[Link] = []
    seen: dict[tuple[Path, str], int] = {}
    offset = 0
    for number, (line, role, _) in enumerate(fence_lines(text.splitlines(keepends=True)), 1):
        if not role:
            for match in LINK.finditer(line):
                record = (path.parent / unquote(match["dest"])).resolve() if match["dest"] else path.resolve()
                key = (record, match["field"])
                seen[key] = seen.get(key, -1) + 1
                found.append(Link(path, number, offset + match.start("label"), offset + match.end("label"),
                                  match["label"], record, match["field"], seen[key]))
        offset += len(line)
    return found


def field_text(text: str, name: str) -> str | None:
    """The frontmatter field a link fragment names (a top-level field or a dotted path into
    nested maps, as `field_at` reads it) as text, a list read as its items joined by ", "."""
    match = FRONTMATTER_RE.match(text)
    try:
        data = yaml.load(match.group(1), Loader=yaml.BaseLoader) if match else None
    except yaml.YAMLError:
        return None
    value = field_at(data, name) if isinstance(data, dict) else None
    if isinstance(value, str):
        return " ".join(value.split())
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return ", ".join(value)
    return None


def _top_level(text: str, name: str) -> bool:
    """Whether `name` is a top-level frontmatter field of `text`, not a path into a nested map."""
    match = FRONTMATTER_RE.match(text)
    try:
        data = yaml.load(match.group(1), Loader=yaml.BaseLoader) if match else None
    except yaml.YAMLError:
        return False
    return isinstance(data, dict) and name in data


class Committed:
    """Files as committed at HEAD, read once each; None outside git or for an untracked file."""

    def __init__(self, root: Path):
        self.root = root
        self._texts: dict[Path, str | None] = {}

    def text(self, path: Path) -> str | None:
        if path not in self._texts:
            try:
                name = path.resolve().relative_to(self.root).as_posix()
                shown = run_git(self.root, "show", f"HEAD:{name}")
                self._texts[path] = shown.stdout.decode("utf-8") if shown.returncode == 0 else None
            except (OSError, ValueError, UnicodeDecodeError):
                self._texts[path] = None
        return self._texts[path]

    def baseline(self, link: Link) -> str | None:
        """The text the link's label and field shared at HEAD, or None when they did not."""
        document, record = self.text(link.path), self.text(link.record)
        if document is None or record is None:
            return None
        then = next((old for old in links(document, link.path)
                     if (old.record, old.field, old.index) == (link.record, link.field, link.index)), None)
        value = field_text(record, link.field)
        return value if then is not None and value is not None and plain(then.raw) == value else None


def _forms(label: str, old: object) -> list[str]:
    """YAML texts for a field that should read as `label`: plain first, then quoted."""
    if isinstance(old, list):
        items = [item.strip() for item in label.split(",")]
        return [f"[{', '.join(items)}]", f"[{', '.join(json.dumps(item) for item in items)}]"]
    return [label, json.dumps(label)]


def _validators(index: Index, path: Path) -> list:
    found = []
    cfg = index.config
    for spec in cfg.schemas:
        if spec.format == "frontmatter" and any(glob.matches(path) for glob in spec.files):
            try:
                found.append(bound_schema(spec.schema, index)[2])
            except (OSError, ValueError):
                continue
    return found


def _defines(index: Index, path: Path, name: str) -> bool:
    """Whether a schema bound to the record at `path` declares `name` as a property, in the
    selected schema or in an `allOf` member of it (a `$ref` member is followed)."""
    def declares(node: object, resolver, depth: int = 0) -> bool:
        if not isinstance(node, dict) or depth > 8:
            return False
        if name in (node.get("properties") or {}):
            return True
        for member in node.get("allOf") or []:
            if isinstance(member, dict) and "$ref" in member:
                try:
                    found = resolver.lookup(member["$ref"])
                except Unresolvable:  # an unresolvable reference defines nothing
                    found = None
                if found is None:
                    continue
                member, inner = found.contents, found.resolver
            else:
                inner = resolver
            if declares(member, inner, depth + 1):
                return True
        return False

    for spec in index.config.schemas:
        if spec.format == "frontmatter" and any(glob.matches(path) for glob in spec.files):
            try:
                selected, resolver, _ = bound_schema(spec.schema, index)
            except (OSError, ValueError):
                continue
            if declares(selected, resolver):
                return True
    return False


def assign(index: Index, path: Path, name: str, label: str, *, declare: bool = False) -> Callable[[str], Edited]:
    """An edit that sets top-level field `name` of the record at `path` to read as `label`.

    With `declare`, a field the frontmatter lacks is appended as its last field.

    The value takes the first form, plain or quoted, that the record's schemas accept at
    that field, or without a schema, the form that keeps the value's YAML type. The edit
    returns Cannot when the field is not a top-level field it can rewrite. The schemas are
    read through `index`.
    """
    validators = _validators(index, path)

    def edit(text: str) -> Edited:
        match = FRONTMATTER_RE.match(text)
        if not match:
            return Cannot("no frontmatter")
        lines = text.splitlines(keepends=True)
        end = match.group(0).count("\n")
        at = next((i for i in range(1, end) if re.match(rf"{re.escape(name)}:(\s|$)", lines[i])), None)
        if at is None and not declare:
            return Cannot(f"{name} is not a top-level field")
        if at is None:
            at = stop = match.group(1).count("\n") + 2  # insert before the closing marker
        else:
            stop = next((i for i in range(at + 1, end) if lines[i].strip() and not lines[i][0].isspace()), end - 1)
        try:
            old = yaml.safe_load(match.group(1)).get(name)
        except (yaml.YAMLError, AttributeError):
            return Cannot("the frontmatter does not parse")
        for form in _forms(label, old):
            new = "".join([*lines[:at], f"{name}: {form}\n", *lines[stop:]])
            if field_text(new, name) != " ".join(label.split()):
                continue
            typed = yaml.safe_load(FRONTMATTER_RE.match(new).group(1))  # type: ignore[union-attr]
            if validators:
                if all(not any(e.absolute_path and e.absolute_path[0] == name for e in v.iter_errors(typed))
                       for v in validators):
                    return Rewritten(new)
            elif old is None or type(typed.get(name)) is type(old):
                return Rewritten(new)
        return Cannot(f"no form of {label!r} fits {name}")

    return edit


def _declare(built, record: Path, name: str, group: list[Link], text: str,
             edits: dict[Path, Edits]) -> list[Problem]:
    """Add to `edits` the declaration of a top-level field that the links name, the frontmatter
    lacks, and a bound schema defines; return what stops it. Any other missing field is E013's."""
    match = FRONTMATTER_RE.match(text)
    try:
        data = yaml.load(match.group(1), Loader=yaml.BaseLoader) if match else None
    except yaml.YAMLError:
        return []
    if not isinstance(data, dict) or field_at(data, name) is not MISSING or not _defines(built.index, record, name):
        return []
    labels = {plain(link.raw) for link in group}
    where = record.relative_to(built.config.root).as_posix()
    if len(labels) > 1:
        return [Problem(link.path, link.line, (
            f"the labels of {name} in {where}, which has no {name} yet, are different text "
            f"({', '.join(sorted(labels))}); make them agree, then run again")) for link in group]
    (label,) = labels
    edits.setdefault(record, Edits()).fields.append(
        (f"declare {name} in {where} as '{label}'", assign(built.index, record, name, label, declare=True)))
    return []


def plan_field_links(built, edits: dict[Path, Edits]) -> list[Problem]:
    """Add to `edits` what one run does with each field link; return what stops the run."""
    root = built.config.root
    committed = Committed(root)
    groups: dict[tuple[Path, str], list[Link]] = {}
    checked = {(r.file.resolve(), r.line, r.field) for r in built.refs
               if r.kind == "value" and not r.fenced and not r.historical and r.destination is not None}
    for path in sorted({file for file, _, _ in checked}):
        if not path.is_relative_to(root):
            continue
        for link in links(path.read_text(encoding="utf-8"), path):
            if (path, link.line, link.field) in checked and link.record.is_relative_to(root):
                groups.setdefault((link.record, link.field), []).append(link)
    problems: list[Problem] = []
    for (record, name), group in sorted(groups.items()):
        text = record.read_text(encoding="utf-8")
        value = field_text(text, name)
        if value is None:
            problems.extend(_declare(built, record, name, group, text, edits))
            continue  # otherwise E013 reports a missing or non-text field
        verdicts = [(link, verdict(plain(link.raw), value, committed.baseline(link))) for link in group]
        conflicts = [link for link, found in verdicts if found is Verdict.CONFLICT]
        adopted = {plain(link.raw) for link, found in verdicts if found is Verdict.ADOPT}
        where = record.relative_to(root).as_posix()
        for link in conflicts:
            problems.append(Problem(link.path, link.line, (
                f"conflict: the label '{plain(link.raw)}' and {name} '{value}' in {where} both changed "
                "since HEAD and disagree; make one match the other, then run again")))
        if len(adopted) > 1:
            for link, found in verdicts:
                if found is Verdict.ADOPT:
                    problems.append(Problem(link.path, link.line, (
                        f"the labels of {name} in {where} changed to different text "
                        f"({', '.join(sorted(adopted))}); make them agree, then run again")))
        if conflicts or len(adopted) > 1:
            continue
        if adopted and not _top_level(text, name):
            for link, found in verdicts:
                if found is Verdict.ADOPT:
                    problems.append(Problem(link.path, link.line, (
                        f"the label '{plain(link.raw)}' of {name} in {where} was edited, but a nested "
                        f"field is not written back; change {name} in {where}, then run again")))
            continue
        target = value
        if adopted:
            target = adopted.pop()
            edits.setdefault(record, Edits()).fields.append(
                (f"set {name} in {where} to '{target}'", assign(built.index, record, name, target)))
        for link in group:
            if plain(link.raw) != target:
                edits.setdefault(link.path, Edits()).labels.append((link.start, link.end, relabel(link.raw, target)))
    return problems


def plan_restatements(built, edits: dict[Path, Edits]) -> list[Problem]:
    """Add to `edits` the rewrite of each restatement W008 would report into a link to its field.

    Every occurrence the shared matcher finds is linked, not only the first: once one is
    linked W008 reports the next. A value that two fields of one record share cannot be
    linked, because the prose does not say which field it means; it is reported instead.
    """
    root = built.config.root
    found = list(restatements(built.glossary, built.config.restated_values))
    problems: list[Problem] = []
    shared: set[tuple[Path, int]] = set()
    for i, one in enumerate(found):
        for other in found[i + 1:]:
            if (one.file == other.file and one.field != other.field
                    and one.start < other.end and other.start < one.end):
                shared |= {(one.file, one.start), (one.file, other.start)}
                problems.append(Problem(one.file, one.line, (
                    f"the value '{one.value}' of {one.field} and the value '{other.value}' of {other.field} "
                    f"in {one.file.relative_to(root).as_posix()} are written the same here; "
                    "link it by hand, or reword it")))
    for r in found:
        if (r.file, r.start) in shared or not r.file.is_relative_to(root):
            continue
        shown = " ".join(r.value.split())
        edits.setdefault(r.file, Edits()).labels.append((r.start, r.end, f"[{relabel('', shown)}](#{r.field})"))
    return problems
