"""Check the membership declared by records against their README field links."""

import functools
import os
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import yaml

from .base import FRONTMATTER_RE, Diagnostic, display_path
from .blocks import replace
from .config import Config
from .field_edits import links, relabel
from .globs import first_match
from .markdown import DOC_SUFFIXES
from .records import (
    Glossary,
    InvalidRecord,
    parse_frontmatter,
    shared_fields,
)
from .scan import README, Ref
from .scan import label_text as plain

if TYPE_CHECKING:
    from .index import Index


# The field a new entry displays: the first of these that the record sets as text.
DISPLAY_FIELDS = ("summary", "description")


@dataclass(frozen=True)
class Membership:
    readme: Path
    record: Path
    source: Path
    line: int


def _declaration_line(path: Path, field: str, index: "Index") -> int:
    text = index.entry(path).text
    if not isinstance(text, str):
        return 1
    match = FRONTMATTER_RE.match(text)
    if match is None:
        return 1
    first_line = text.count("\n", 0, match.start(1)) + 1
    try:
        node = yaml.compose(match[1], Loader=yaml.SafeLoader)
    except yaml.YAMLError:
        # Lenient frontmatter uses one key per line.
        return next((i for i, line in enumerate(match[1].splitlines(), first_line)
                     if line.partition(":")[0].strip() == field), 1)
    if isinstance(node, yaml.MappingNode):
        for key, _ in reversed(node.value):
            if isinstance(key, yaml.ScalarNode) and key.value == field:
                return key.start_mark.line + first_line
    return 1


def _target(cfg: Config, record: Path, scope: str) -> Path | None:
    root = cfg.root
    candidates: tuple[Path, ...]
    if scope == "root":
        candidates = (root / "README.md",)
    elif scope == "parent":
        # Start above the record's containing folder and stop at the checkout root.
        candidates = tuple(directory / "README.md" for directory in record.parents[1:]
                           if directory.is_relative_to(root))
    else:
        path = Path(scope)
        if path.is_absolute() or ".." in path.parts or path.suffix.lower() not in DOC_SUFFIXES:
            return None
        candidates = (root / path,)
    for candidate in candidates:
        try:
            resolved = candidate.resolve()
            if (resolved.is_relative_to(root) and not first_match(cfg.ignore, candidate)
                    and not first_match(cfg.ignore, resolved) and candidate.is_file()):
                return candidate
        except (OSError, RuntimeError, ValueError):
            continue
    return None


def declarations(cfg: Config, glossary: Glossary) -> tuple[list[Membership], list[Diagnostic]]:
    memberships: list[Membership] = []
    diagnostics: list[Diagnostic] = []
    field = cfg.readme_field
    paths = sorted({term.file.resolve() for term in glossary.terms
                    if term.file.resolve().is_relative_to(cfg.root)})
    for record in paths:
        try:
            value = shared_fields(record, glossary.index, glossary, cfg.lenient).get(field)
            if value is None:
                continue
            sidecar = glossary.overlay_sources.get(record)
            source = (sidecar if sidecar and parse_frontmatter(sidecar, cfg.lenient, index=glossary.index)[0].get(field)
                      is not None else record)
            line = _declaration_line(source, field, glossary.index)
        except InvalidRecord:
            continue  # Record parsing reports its own diagnostics.
        scopes = value if isinstance(value, list) else [value]
        if any(not isinstance(scope, str) or not scope.strip() for scope in scopes):
            diagnostics.append(Diagnostic(
                "E015", f"{field} must be a string or a list of nonempty strings", source, line))
            continue
        for scope in dict.fromkeys(scopes):
            readme = _target(cfg, record, scope)
            if readme is None:
                diagnostics.append(Diagnostic(
                    "E015", f"{field} target {scope!r} does not resolve to a repository README",
                    source, line))
                continue
            memberships.append(Membership(readme, record, source, line))
    return memberships, diagnostics


def check_membership(cfg: Config, glossary: Glossary, declarations: list[Membership],
                     refs: list[Ref], historical: set[Path]) -> list[Diagnostic]:
    expected: dict[Path, dict[Path, Membership]] = defaultdict(dict)
    for declaration in declarations:
        expected[declaration.readme.resolve()][declaration.record] = declaration

    linked: set[tuple[Path, Path]] = set()
    diagnostics: list[Diagnostic] = []
    for ref in refs:
        record = ref.destination
        if (ref.kind != "value" or not ref.readme_entry or ref.historical
                or record is None or record not in glossary.by_file):
            continue
        readme = ref.file
        if not readme.is_relative_to(cfg.root):
            continue
        linked.add((readme, record))
        if record not in expected.get(readme, {}):
            name = display_path(record, cfg.root)
            diagnostics.append(Diagnostic(
                "E015", f"{name} does not declare this README in {cfg.readme_field}",
                readme, ref.line))

    for readme, records in expected.items():
        if readme in historical:
            continue
        for record, declaration in records.items():
            if (readme, record) not in linked:
                name = display_path(declaration.readme, cfg.root)
                missing = ("has no managed section, so it cannot hold a field link to this record"
                           if not _has_managed_section(declaration.readme)
                           else "has no field link to this record in a managed section")
                diagnostics.append(Diagnostic("E015", f"{name} {missing}", declaration.source, declaration.line))
    return diagnostics


def _has_managed_section(readme: Path) -> bool:
    """Whether the README at `readme` holds a pair of managed-section markers."""
    try:
        return bool(README.parse(readme.read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError):
        return True  # An unreadable README gets the field-link report, as before.


def _text_value(record: Path, field: str, glossary: Glossary, lenient: bool) -> str | None:
    """The frontmatter field `field` of `record` as one line of text, or None when it holds none."""
    try:
        value = shared_fields(record, glossary.index, glossary, lenient).get(field)
    except InvalidRecord:
        return None
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        value = ", ".join(value)
    return " ".join(value.split()) if isinstance(value, str) and value.strip() else None


def _rewrite(text: str, readme: Path, members: list[Membership], cfg: Config,
            glossary: Glossary) -> str | None:
    """`text`, the README at `readme`, with its one managed section holding a field link for each
    of `members`. Returns None when the README does not have exactly one readable managed section.

    A link to a member keeps its place and its line, and only its label changes to the field's
    value. A member with no link gets a line `- **name**: [value](path#field)` after the others,
    in order of name, displaying its first of `DISPLAY_FIELDS`. Lines that link to no member stay,
    so prose in the section survives and `ubiq check` still reports a link that no record
    declares. Raises ValueError for a member that sets none of `DISPLAY_FIELDS`.
    """
    sections = README.parse(text)
    if len(sections) != 1 or sections[0].problem or not sections[0].end:
        return None
    wanted = {member.record.resolve() for member in members}
    present: set[Path] = set()
    lines = []
    for line in sections[0].body:
        for link in reversed(links(line + "\n", readme)):
            if link.record not in wanted:
                continue
            present.add(link.record)
            value = _text_value(link.record, link.field, glossary, cfg.lenient)
            if value is not None and plain(link.raw) != value:
                line = line[:link.start] + relabel(link.raw, value) + line[link.end:]
        lines.append(line)
    added = []
    for record in wanted:
        if record in present:
            continue
        field = next((f for f in DISPLAY_FIELDS if _text_value(record, f, glossary, cfg.lenient)), None)
        if field is None:
            name = display_path(record, cfg.root)
            raise ValueError(f"{name} sets none of {', '.join(DISPLAY_FIELDS)}, so its entry in "
                             f"{display_path(readme, cfg.root)} has no value to show")
        term = glossary.by_file[record][0]
        name = term.spellings[0] if term.spellings else term.term
        value = _text_value(record, field, glossary, cfg.lenient) or ""
        target = Path(os.path.relpath(record, readme.resolve().parent)).as_posix()
        entry = f"[{relabel('', value)}]({target}#{field})"
        added.append((name.lower(), f"- **{name}**: {entry}"))
    lines.extend(line for _, line in sorted(added))
    return replace(text, sections[0], lines)


def generated(cfg: Config, glossary: Glossary, historical: set[Path]) -> list[tuple[Path, Callable[[str], str | None]]]:
    """Each live README with declared members, and how `ubiq maps` rewrites its managed section."""
    memberships, _ = declarations(cfg, glossary)
    by_readme: dict[Path, list[Membership]] = defaultdict(list)
    for membership in memberships:
        by_readme[membership.readme].append(membership)
    return [(readme, functools.partial(_rewrite, readme=readme, members=members, cfg=cfg, glossary=glossary))
            for readme, members in sorted(by_readme.items()) if readme.resolve() not in historical]
