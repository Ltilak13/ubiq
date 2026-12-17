"""Validate repository configuration into one typed `Config` before discovery."""

from __future__ import annotations

import math
import os
import re
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from difflib import get_close_matches
from glob import escape
from pathlib import Path

import yaml

from .candidates import Shape
from .globs import Glob
from .kinds import POLICIES, Context, Policies, Severity, broken_guarantees
from .records import normalize
from .scan import Delimiter, compile_delimiter


class InvalidConfig(ValueError):
    """Invalid configuration, reported as E008."""


DEFAULT_CONFIG: dict = {
    "glossary": ["glossary/**/*.md", ".ubiq/glossary/**/*.md"],
    "docs": [
        "README.md",
        "AGENTS.md",
        "CLAUDE.md",
        "CONTEXT.md",
        ".agents/**/*.md",
        ".ubiq/**/*.md",
        "docs/**/*.md",
    ],
    "historical": ["CHANGELOG.md"],
    # Patterns start at the root, so `**/` ignores nested copies too.
    "ignore": ["**/.git/**", "**/node_modules/**", "**/.venv/**"],
    "id_patterns": [],
    # Frontmatter field(s) holding the term, tried in order. Lets existing repos
    # keep their schema (e.g. [name, title]) instead of renaming to `term:`.
    "term_field": ["term"],
    # "strict" = invalid YAML frontmatter is an error (E005).
    # "lenient" = fall back to line-based key: value parsing for non-YAML dialects.
    "frontmatter": "strict",
    # Frontmatter fields in scanned docs whose values are references that must
    # resolve by record id or name (e.g. solves: [T1]) — E006 otherwise.
    "ref_fields": [],
    # Frontmatter field declaring README membership (E015).
    "readme_field": "readme",
    # Regexes for ids that are defined outside records (e.g. requirement ids that
    # live as headings in a research doc); matching field refs are accepted.
    "external_id_patterns": [],
    # Extra explicit wrappers besides [[term]]. A string is a prefix ("/" → /{term})
    # or a pattern containing {term}. Dict form adds `except` for tokens that look
    # like refs but aren't vocabulary (`/plugin` colliding with a term named plugin)
    # and `only_known: true` to match only glossary names (quieter; typos invisible).
    "delimiters": [],
    "fences": {},
    # Sidecar records that attach frontmatter to a source file they do not own.
    # Each overlay is markdown with `source: path/to/source.md` plus optional ns,
    # aliases, id, and any ref_fields. The source file is not edited.
    "overlays": [".ubiq/overlays/**/*.md"],
    # JSON/YAML inventories of terms. Each item must resolve (E006). Optional
    # `cover` globs: every matching record must appear in the inventory (E007).
    "catalogs": [],
    # Explicit JSON Schema contracts for structured files or Markdown frontmatter.
    "schemas": [],
    # Per-kind overrides: {kind: {severity: error|warn|off, scans: [...]}}.
    # Kinds: wiki, delimiter, markdown, id, field, catalog, mention.
    "references": {},
    # W002 shorthand for `references.mention.severity`. Off by default: on a
    # 39-skill repo it reported 820 warnings on first run, and still 111 after
    # excepting 18 ordinary or ubiquitous terms.
    "unlinked_mentions": "off",
    # Terms whose plain mentions are ordinary words here (`pr` vs "PR"), by name
    # or qualified name. Explicit references to them are still checked.
    "unlinked_except": [],
    # W008: frontmatter fields whose values a record's own prose must not repeat
    # (`pct: 10` with "10%" in the body). Off (empty) by default.
    "restated_values": [],
    # Markup that `ubiq terms --candidates` reads as possible vocabulary: `code` spans
    # that are hyphenated identifiers, and `bold` names for repos that bold
    # their terms. Bold is off by default because most bold is emphasis.
    "candidate_shapes": ["code"],
    # Names the owner rejected as vocabulary; `ubiq terms --candidates` stops proposing
    # them. Matched like term names (case, spaces, and hyphens ignored).
    "candidate_except": [],
    # Composition edges between records (`ubiq graph`, E011, E012, W003-W005).
    # invoke.fields: frontmatter fields whose values invoke another record
    #   (default: ref_fields minus route.fields and reference.fields). invoke.blocked_by: a boolean
    #   field that, when true on the target, means the model cannot invoke it (W003).
    # route.fields: fields that point elsewhere without depending on the target
    #   ("not for X; use Y"). Walks show route edges but don't follow them.
    # reference.fields: informational examples and comparisons; these are validated
    #   relationships, but graph walks do not follow them as dependencies.
    # include.ns: namespaces of shared parts; a Markdown link to one is an include.
    # include.inputs: the part field listing enumerated inputs ({mode: [new, existing]});
    #   each include names one value as "`new` mode" after the link (E012).
    # install: globs of files whose directory installs as a sibling under one
    #   root (skills/*/SKILL.md); links that leave such a directory must resolve
    #   both there and in the source tree (W004).
    # external: other repositories whose own edges.install joins the same root.
    # drift.ns: namespaces whose explicit references and declared edges must agree (W005).
    # invoke.severity, route.severity, include.severity: error|warn|off for what
    #   checks of that kind's edges report; unset, each code keeps its letter.
    "edges": {},
    # Typed-metadata coverage (`ubiq coverage`). Unset: the command reports
    # setup guidance and exits 2. `files` selects the denominator; each
    # `exclude` entry needs a `reason`.
    "coverage": None,
    "adoption": None,
    # Python modules whose public symbols require sibling Markdown records.
    "symbols": {},
    # Mirror records to GitHub issues (`ubiq sync github`). Unset: the command
    # reports setup guidance and exits 2.
    # repo: owner/name of the issue tracker (default: $GITHUB_REPOSITORY).
    # label_prefix: prefix of the labels the sync owns (default "priority: ").
    # records: the record files to mirror, each a `glob` and its `kind` (goal, plan, feature, decision).
    # create: which open goal criteria get a new issue: `always` (default), or
    # `prioritized`, only those whose criterion or goal sets a `priority`.
    "sync": None,
    # Support matrix as records (E017, W010, `ubiq maps`). `records` globs one
    # record per runtime version; `pyproject` and `workflow` (with its test `job`
    # and matrix key `matrix`) are the views checked against them; `table` is the
    # document holding the generated support table; `features` optionally globs
    # feature records whose `runtime` and `extra` fields are checked.
    "support": None,
    "agent_imports": False,
    # Record maps (`ubiq maps`, W016): preset name -> {select, owner, question, edges,
    # features, required}. record_maps.py documents the selectors; a malformed preset is E008.
    "maps": None,
    # Enable checks for GitHub Spec Kit's specs/<feature> artifacts.
    "spec_kit": False,
}


@dataclass(frozen=True)
class GlossaryRule:
    glob: Glob
    term_field: tuple[str, ...]
    ns: str | None
    label: str  # names the rule in E008 conflicts: "glossary[0] (glossary/*.md)"
    term_from: str | None = None  # "stem": the record's name is the file name without extension


@dataclass(frozen=True)
class CatalogSpec:
    file: Path | None  # the hand-written inventory; None for a catalog that is only a glob
    path: str  # as written, for messages
    items: str
    term: str  # basename | name | literal | path
    cover: tuple[Glob, ...]
    glob: tuple[Glob, ...] = ()  # every file a glob matches is listed; `file` adds exceptions


@dataclass(frozen=True)
class SchemaSpec:
    schema: str
    files: tuple[Glob, ...]
    format: str
    records: str | None = None  # the kind of the record each frontmatter file is, for `ubiq query`


@dataclass(frozen=True)
class Exclusion:
    glob: Glob
    reason: str


@dataclass(frozen=True)
class CoverageSpec:
    files: tuple[Glob, ...]
    exclude: tuple[Exclusion, ...]
    min_typed_percent: int | float | None
    no_regression: bool


SYNC_KINDS = ("goal", "plan", "feature", "decision")
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


@dataclass(frozen=True)
class SyncRecord:
    glob: Glob
    kind: str


@dataclass(frozen=True)
class SyncSpec:
    records: tuple[SyncRecord, ...]
    repo: str | None = None
    label_prefix: str = "priority: "
    create: str = "always"
    unbacked: str = "report"  # `drift` makes an open issue that no record names fail `--check`
    unbacked_ignore_labels: tuple[str, ...] = ()  # issues with one of these labels are exempt
    stale_after_days: int | None = None  # list tracked issues idle this long; never a failure


SYNC_CREATE = ("always", "prioritized")
SYNC_UNBACKED = ("report", "drift")


@dataclass(frozen=True)
class FenceRule:
    value_refs: tuple[re.Pattern, ...]
    terms: bool


@dataclass(frozen=True)
class SupportSpec:
    records: Glob
    pyproject: str
    workflow: str
    job: str
    matrix: str
    table: str | None
    features: tuple[Glob, ...]


@dataclass(frozen=True)
class AdoptionSpec:
    readme: str | None = None
    goal: str | None = None
    finished: tuple[str, ...] = ()


@dataclass(frozen=True)
class Config:
    root: Path
    glossary: tuple[GlossaryRule, ...]
    docs: tuple[Glob, ...]
    historical: tuple[Glob, ...]
    ignore: tuple[Glob, ...]
    overlays: tuple[Glob, ...]
    term_field: tuple[str, ...]
    lenient: bool
    ref_fields: tuple[str, ...]
    id_patterns: tuple[re.Pattern, ...]
    external_id_patterns: tuple[re.Pattern, ...]
    delimiters: tuple[Delimiter, ...]
    fences: Mapping[str, FenceRule]
    catalogs: tuple[CatalogSpec, ...]
    schemas: tuple[SchemaSpec, ...]
    policies: Policies
    unlinked_except: tuple[str, ...]
    restated_values: tuple[str, ...]
    candidate_shapes: Shape
    candidate_except: tuple[str, ...]
    edges: EdgeConfig
    adoption: AdoptionSpec | None = None
    coverage: CoverageSpec | None = None
    readme_field: str = "readme"
    sync: SyncSpec | None = None
    symbol_coverage: tuple[Glob, ...] = ()
    support: SupportSpec | None = None
    agent_imports: bool = False
    spec_kit: bool = False
    maps: tuple[Preset, ...] = ()

    @property
    def part_rules(self) -> tuple[GlossaryRule, ...]:
        """Rules whose files are shared parts: a Markdown link into one is an include link."""
        return tuple(rule for rule in self.glossary if rule.ns in self.edges.include_ns)


@dataclass(frozen=True)
class Dependency:
    name: str | None
    path: Path
    revision: str | None = None
    required: bool = False
    snapshot: bool = False  # internal: files were extracted from revision by review


# The edge kinds that ubiq derives itself (graph.py), each with the settings its `edges`
# section accepts besides severity. An `x-ubiq-ref` annotation cannot reuse a kind's name (xref.py).
_EDGE_SETTINGS = {"invoke": ("fields", "blocked_by"), "route": ("fields",),
                  "reference": ("fields",), "include": ("ns", "inputs")}
EDGE_KINDS = tuple(_EDGE_SETTINGS)
# The kinds a frontmatter field can declare. A Markdown link declares an include.
_FIELD_KINDS = tuple(kind for kind in EDGE_KINDS if kind != "include")


@dataclass(frozen=True)
class EdgeConfig:
    fields: Mapping[str, str]  # frontmatter field -> the edge kind it declares
    blocked_by: str | None
    include_ns: tuple[str, ...]
    inputs: str  # part frontmatter field: {input name: [allowed values]}
    install: tuple[Glob, ...]
    external: tuple[Dependency, ...]
    drift_ns: tuple[str, ...]  # namespaces whose mentions and edges must agree (W005)
    # Edge kind -> configured severity; a kind left out keeps each code's default.
    severity: Mapping[str, Severity]


def _section(raw: dict, key: str, allowed) -> dict:
    value = raw.get(key) or {}
    if not isinstance(value, dict):
        raise InvalidConfig(f"edges.{key}: expected a mapping")
    _known(value, f"edges.{key}", allowed)
    return value


def _edges(raw, ref_fields: tuple[str, ...], root: Path) -> EdgeConfig:
    if not isinstance(raw, dict):
        raise InvalidConfig("edges: expected a mapping")
    _known(raw, "edges", (*EDGE_KINDS, "install", "external", "drift"))
    sections = {kind: _section(raw, kind, (*settings, "severity"))
                for kind, settings in _EDGE_SETTINGS.items()}
    drift = _section(raw, "drift", ("ns",))
    severity = {kind: _severity(section["severity"], f"edges.{kind}.severity")
                for kind, section in sections.items() if section.get("severity") is not None}
    invoke, include = sections["invoke"], sections["include"]
    blocked = invoke.get("blocked_by")
    external = []
    declarations = raw.get("external", [])
    if isinstance(declarations, str):
        declarations = [declarations]
    if not isinstance(declarations, list):
        raise InvalidConfig("edges.external: expected a list")
    names: set[str] = set()
    for i, value in enumerate(declarations):
        label = f"edges.external[{i}]"
        dependency_name: str | None = None
        revision = None
        required = False
        if isinstance(value, dict):
            _known(value, label, ("name", "path", "revision", "required"))
            dependency_name = _string(value.get("name"), f"{label}.name")
            if not re.fullmatch(r"[a-z][a-z0-9-]*", dependency_name):
                raise InvalidConfig(f"{label}.name: expected lowercase letters, digits, or hyphens")
            if dependency_name in names:
                raise InvalidConfig(f"{label}.name: duplicate dependency name {dependency_name!r}")
            names.add(dependency_name)
            if not isinstance(value.get("required"), bool):
                raise InvalidConfig(f"{label}.required: expected an explicit boolean")
            required = value["required"]
            revision = value.get("revision")
            if "revision" in value and (not isinstance(revision, str)
                                       or not re.fullmatch(r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", revision)):
                raise InvalidConfig(f"{label}.revision: expected a full commit SHA")
            value = value.get("path")
        path = Path(os.path.expanduser(_string(value, f"{label}.path")))
        external.append(Dependency(dependency_name, path if path.is_absolute() else root / path,
                                   revision.lower() if revision else None, required))
    return EdgeConfig(
        fields=_edge_fields(sections, ref_fields),
        blocked_by=None if blocked is None else _string(blocked, "edges.invoke.blocked_by"),
        include_ns=tuple(_strings(include.get("ns", ["part"]), "edges.include.ns", scalar=True)),
        inputs=_string(include.get("inputs", "inputs"), "edges.include.inputs"),
        install=tuple(Glob.parse(g, root) for g in _strings(raw.get("install", []), "edges.install")),
        external=tuple(external),
        drift_ns=tuple(_strings(drift.get("ns", []), "edges.drift.ns", scalar=True)),
        severity=severity,
    )


def _edge_fields(sections: dict[str, dict], ref_fields: tuple[str, ...]) -> dict[str, str]:
    """Map each edge field to its kind. A field declares one kind, and an edge must
    resolve, so it must be in ref_fields (E006). Invoke defaults to the ref_fields
    that route and reference leave."""
    declared = {kind: tuple(_strings(sections[kind].get("fields", []), f"edges.{kind}.fields",
                                     scalar=True))
                for kind in _FIELD_KINDS if kind != "invoke"}
    claimed = {f for values in declared.values() for f in values}
    declared["invoke"] = tuple(_strings(
        sections["invoke"].get("fields", [f for f in ref_fields if f not in claimed]),
        "edges.invoke.fields", scalar=True))
    fields: dict[str, str] = {}
    for kind in _FIELD_KINDS:
        for name in declared[kind]:
            if name not in ref_fields:
                raise InvalidConfig(f"edges.{kind}.fields: each field must also be in ref_fields")
            if fields.setdefault(name, kind) != kind:
                raise InvalidConfig(f"edges.{kind}.fields: {name} cannot both {fields[name]} and {kind}")
    return fields


def _relative(pattern: str, field: str) -> str:
    if os.path.isabs(pattern) or ".." in Path(pattern).parts:
        raise InvalidConfig(f"{field}: expected a repository-relative pattern")
    return pattern


def _sync(raw, root: Path) -> SyncSpec | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise InvalidConfig("sync: expected a mapping")
    _known(raw, "sync", ("repo", "label_prefix", "records", "create", "unbacked",
                           "unbacked_ignore_labels", "stale_after_days"))
    repo = raw.get("repo")
    if repo is not None and (not isinstance(repo, str) or not REPO_RE.match(repo)):
        raise InvalidConfig("sync.repo: expected owner/name")
    prefix = raw.get("label_prefix", "priority: ")
    if not isinstance(prefix, str):
        raise InvalidConfig("sync.label_prefix: expected a string")
    if not prefix.strip():
        raise InvalidConfig("sync.label_prefix: must not be empty (the sync owns every label with it)")
    entries = raw.get("records")
    if not isinstance(entries, list) or not entries:
        raise InvalidConfig("sync.records: list the record files to mirror")
    records: list[SyncRecord] = []
    for i, entry in enumerate(entries):
        field = f"sync.records[{i}]"
        if not isinstance(entry, dict):
            raise InvalidConfig(f"{field}: expected a mapping with glob and kind")
        _known(entry, field, ("glob", "kind"))
        pattern = _relative(_string(entry.get("glob"), f"{field}.glob"), f"{field}.glob")
        kind = entry.get("kind")
        if kind not in SYNC_KINDS:
            raise InvalidConfig(f"{field}.kind: expected one of {', '.join(SYNC_KINDS)}")
        records.append(SyncRecord(Glob.parse(pattern, root), kind))
    create = raw.get("create", "always")
    if create not in SYNC_CREATE:
        raise InvalidConfig(f"sync.create: expected one of {', '.join(SYNC_CREATE)}")
    unbacked = raw.get("unbacked", "report")
    if unbacked not in SYNC_UNBACKED:
        raise InvalidConfig(f"sync.unbacked: expected one of {', '.join(SYNC_UNBACKED)}")
    ignore = _strings(raw.get("unbacked_ignore_labels", []), "sync.unbacked_ignore_labels")
    days = raw.get("stale_after_days")
    if days is not None and (type(days) is not int or days < 1):
        raise InvalidConfig("sync.stale_after_days: expected a whole number of days, 1 or more")
    return SyncSpec(tuple(records), repo, prefix, create, unbacked, tuple(ignore), days)


def _coverage(raw, root: Path) -> CoverageSpec | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise InvalidConfig("coverage: expected a mapping")
    _known(raw, "coverage", ("files", "exclude", "min_typed_percent", "no_regression"))
    if "files" not in raw:
        raise InvalidConfig("coverage.files: list the repository files to measure")
    files = _strings(raw["files"], "coverage.files")
    if not files:
        raise InvalidConfig("coverage.files: expected at least one pattern")
    exclude = raw.get("exclude") or []
    if not isinstance(exclude, list):
        raise InvalidConfig("coverage.exclude: expected a list")
    exclusions: list[Exclusion] = []
    for i, item in enumerate(exclude):
        field = f"coverage.exclude[{i}]"
        if not isinstance(item, dict):
            raise InvalidConfig(f"{field}: expected a mapping with glob and reason")
        _known(item, field, ("glob", "reason"))
        pattern = _relative(_string(item.get("glob"), f"{field}.glob"), f"{field}.glob")
        if item.get("reason") is None:
            raise InvalidConfig(f"{field}.reason: explain why {pattern} is excluded")
        exclusions.append(Exclusion(Glob.parse(pattern, root),
                                    _string(item["reason"], f"{field}.reason")))
    patterns = [e.glob.pattern for e in exclusions]
    if len(set(patterns)) != len(patterns):
        raise InvalidConfig("coverage.exclude: each glob may appear once")
    floor = raw.get("min_typed_percent")
    if floor is not None and (isinstance(floor, bool) or not isinstance(floor, (int, float))
                              or not math.isfinite(floor) or not 0 <= floor <= 100):
        raise InvalidConfig("coverage.min_typed_percent: expected a number from 0 through 100")
    no_regression = raw.get("no_regression", False)
    if not isinstance(no_regression, bool):
        raise InvalidConfig("coverage.no_regression: expected true or false")
    return CoverageSpec(tuple(Glob.parse(_relative(f, "coverage.files"), root) for f in files),
                        tuple(exclusions), floor, no_regression)


def _support(raw, root: Path) -> SupportSpec | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise InvalidConfig("support: expected a mapping")
    _known(raw, "support", ("records", "pyproject", "workflow", "job", "matrix", "table",
                            "features"))
    if "records" not in raw:
        raise InvalidConfig("support.records: give the glob of support records")
    table = raw.get("table")
    if table is not None:
        table = _relative(_string(table, "support.table"), "support.table")
    features = _strings(raw.get("features", []), "support.features", scalar=True)
    return SupportSpec(
        Glob.parse(_relative(_string(raw["records"], "support.records"), "support.records"), root),
        _relative(_string(raw.get("pyproject", "pyproject.toml"), "support.pyproject"),
                  "support.pyproject"),
        _relative(_string(raw.get("workflow", ".github/workflows/ci.yml"), "support.workflow"),
                  "support.workflow"),
        _string(raw.get("job", "test"), "support.job"),
        _string(raw.get("matrix", "python-version"), "support.matrix"),
        table,
        tuple(Glob.parse(_relative(f, "support.features"), root) for f in features))


def _strings(value, field: str, scalar: bool = False) -> list[str]:
    values = [value] if scalar and isinstance(value, str) else value
    if not isinstance(values, list) or any(
            not isinstance(v, str) or not v.strip() for v in values):
        raise InvalidConfig(f"{field}: expected {'a string or ' if scalar else ''}a list of nonempty strings")
    return values


def _string(value, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidConfig(f"{field}: expected a nonempty string")
    return value


# A plain key (today's form, with dots for nesting) or a JSONPath subset: dotted
# member names, each optionally followed by [*], with an optional leading $.
# Every JSONPath accepted here is valid RFC 9535, so a full library can replace it.
_PLAIN_ITEMS = re.compile(r"[^\s.\[\]$*'\"?@()]+(?:\.[^\s.\[\]$*'\"?@()]+)*")
_PATH_ITEMS = re.compile(
    r"(?:\$\.)?[A-Za-z_][A-Za-z0-9_]*(?:\[\*\])?(?:\.[A-Za-z_][A-Za-z0-9_]*(?:\[\*\])?)*")


def parse_items(text: str) -> tuple[tuple[str, bool], ...] | None:
    """Segments (key, wildcard) of a JSONPath `items` value, or None for a plain
    key. Raises ValueError for any other syntax."""
    if _PLAIN_ITEMS.fullmatch(text):
        return None
    if not _PATH_ITEMS.fullmatch(text):
        raise ValueError(text)
    body = text.removeprefix("$.")
    return tuple((seg[:-3], True) if seg.endswith("[*]") else (seg, False)
                 for seg in body.split("."))


def _known(mapping: dict, field: str, allowed) -> None:
    """E008 for a key the schema does not define, with a likely-typo hint."""
    unknown = sorted(str(key) for key in mapping if key not in allowed)
    if unknown:
        near = get_close_matches(unknown[0], list(allowed), n=1)
        hint = f"; did you mean {near[0]}?" if near else ""
        prefix = f"{field}: " if field else ""
        raise InvalidConfig(f"{prefix}unknown setting {unknown[0]}{hint}")


def _severity(value, field: str) -> Severity:
    # ubiq.yaml uses YAML 1.1 typing, where bare `off` loads as False.
    if value is False:
        value = "off"
    try:
        return Severity(value)
    except ValueError:
        raise InvalidConfig(f"{field}: expected error, warn, or off") from None


def _regexes(values: list[str], field: str) -> tuple[re.Pattern, ...]:
    compiled = []
    for i, pattern in enumerate(values):
        try:
            compiled.append(re.compile(pattern))
        except (re.error, OverflowError, RecursionError) as exc:
            raise InvalidConfig(f"{field}[{i}]: {exc}") from exc
    return tuple(compiled)


def _fences(raw) -> dict[str, FenceRule]:
    if not isinstance(raw, dict):
        raise InvalidConfig("fences: expected a mapping of language to settings")
    rules: dict[str, FenceRule] = {}
    for language, settings in raw.items():
        field = f"fences.{language}"
        if not isinstance(language, str) or not re.fullmatch(r"[^\s]+", language):
            raise InvalidConfig(f"{field}: expected a single language token")
        if not isinstance(settings, dict):
            raise InvalidConfig(f"{field}: expected a mapping")
        _known(settings, field, ("value_refs", "terms"))
        path = f"{field}.value_refs"
        patterns = _regexes(_strings(settings.get("value_refs", []), path), path)
        for i, pattern in enumerate(patterns):
            if pattern.groups != 1:
                raise InvalidConfig(f"{path}[{i}]: expected exactly one capturing group")
        terms = settings.get("terms", False)
        if not isinstance(terms, bool):
            raise InvalidConfig(f"{field}.terms: expected a boolean")
        rules[language] = FenceRule(patterns, terms)
    return rules


def _policies(raw, unlinked) -> Policies:
    """Compose `references:` overrides onto the default policy table."""
    if not isinstance(raw, dict):
        raise InvalidConfig("references: expected a mapping of kind to settings")
    if isinstance(unlinked, bool):
        unlinked = "warn" if unlinked else "off"
    if unlinked not in ("warn", "off"):
        raise InvalidConfig("unlinked_mentions: expected warn or off")
    policies = dict(POLICIES)
    policies["mention"] = policies["mention"].override(severity=Severity(unlinked))
    for name, settings in raw.items():
        field = f"references.{name}"
        if name not in policies:
            raise InvalidConfig(f"{field}: unknown kind; expected one of {', '.join(policies)}")
        if not isinstance(settings, dict):
            raise InvalidConfig(f"{field}: expected a mapping")
        _known(settings, field, ("severity", "scans"))
        severity = (_severity(settings["severity"], f"{field}.severity")
                    if settings.get("severity") is not None else None)
        scans = None
        if settings.get("scans") is not None:
            regions = _strings(settings["scans"], f"{field}.scans", scalar=True)
        try:
            if settings.get("scans") is not None:
                scans = Context.parse(regions)
            policies[name] = policies[name].override(severity=severity, scans=scans)
        except ValueError as exc:
            raise InvalidConfig(f"{field}.scans: {exc}") from None
    return policies



# -- record map presets (parsed here so that load_config can reject a malformed one) --


@dataclass(frozen=True)
class Selector:
    kind: str           # the view kind: plan or goal
    direction: str      # the flowchart direction
    edges: tuple[str, ...]
    chain: tuple[str, ...]  # a view needs two chained edges of these kinds (or a branch, below)
    question: str       # the default question, formatted with `owner` and `key`
    branching: bool = False  # a node with two chain edges on one side also makes a view worth a map


SELECTORS = {
    "plan-steps": Selector("plan", "LR", ("requires", "implemented_by"), ("requires",),
                           "Which {owner} steps wait on which?", branching=True),
    "criterion-support": Selector("goal", "TD", ("part_of", "tracked_by", "supported_by", "cites"),
                                  ("supported_by", "cites"), "Does {owner} meet {key}, and what supports it?"),
}


@dataclass(frozen=True)
class Preset:
    name: str
    select: str
    owner: str                      # the owning records' namespace
    question: str
    edges: tuple[str, ...]
    features: str = "feature"       # criterion-support: the supporting records' namespace
    required: bool = False          # a selected view without a managed block is W016

    @property
    def selector(self) -> Selector:
        return SELECTORS[self.select]


def presets(raw: object) -> list[Preset]:
    """The presets of `ubiq.yaml`'s `maps:` section. Raises ValueError or TypeError for a malformed one."""
    if raw is None:
        return []
    if not isinstance(raw, Mapping):
        raise TypeError("maps: expected a mapping of preset names to presets")
    found = []
    for name, spec in raw.items():
        where = f"maps.{name}"
        if not isinstance(spec, Mapping):
            raise TypeError(f"{where}: expected a mapping")
        unknown = sorted(set(spec) - {"select", "owner", "question", "edges", "features", "required"})
        if unknown:
            raise ValueError(f"{where}: unknown setting {unknown[0]}")
        select = spec.get("select")
        if select not in SELECTORS:
            raise ValueError(f"{where}.select: expected one of {', '.join(SELECTORS)}")
        selector = SELECTORS[select]
        edges = spec.get("edges", list(selector.edges))
        if not isinstance(edges, list) or not edges or not set(edges) <= set(selector.edges):
            raise ValueError(f"{where}.edges: expected a list of {', '.join(selector.edges)}")
        for key in ("owner", "question", "features"):
            if key in spec and not (isinstance(spec[key], str) and spec[key].strip()):
                raise ValueError(f"{where}.{key}: expected text")
        if not isinstance(spec.get("required", False), bool):
            raise TypeError(f"{where}.required: expected true or false")
        if "owner" not in spec:
            raise ValueError(f"{where}.owner: give the namespace of the owning records")
        found.append(Preset(str(name), select, normalize(spec["owner"]),
                            spec.get("question", selector.question), tuple(edges),
                            normalize(spec.get("features", "feature")), spec.get("required", False)))
    return found

def _glossary(entries: list, default_field: list[str], root: Path) -> list[GlossaryRule]:
    rules: list[GlossaryRule] = []
    for i, entry in enumerate(entries):
        field = f"glossary[{i}]"
        if isinstance(entry, str):
            entry = {"glob": entry}
        if not isinstance(entry, dict):
            raise InvalidConfig(f"{field}: expected a glob string or mapping")
        _known(entry, field, ("glob", "term_field", "term_from", "ns"))
        pattern = _string(entry.get("glob"), f"{field}.glob")
        term_from = entry.get("term_from")
        if term_from is not None and term_from != "stem":
            raise InvalidConfig(f"{field}.term_from: expected stem")
        if term_from is not None and entry.get("term_field") is not None:
            raise InvalidConfig(f"{field} ({pattern}): term_from and term_field cannot both be set")
        term_field = _strings(entry.get("term_field", default_field), f"{field}.term_field", scalar=True)
        if not term_field:
            raise InvalidConfig(f"{field}.term_field: expected at least one field")
        if entry.get("ns") is not None:
            _string(entry["ns"], f"{field}.ns")
        rules.append(GlossaryRule(Glob.parse(pattern, root), tuple(term_field),
                                  entry.get("ns"), f"{field} ({pattern})", term_from))
    return rules


def _spec_kit(ignore: list[str], root: Path) -> list[GlossaryRule]:
    """Spec Kit feature artifacts are records even though they have no Ubiq frontmatter.

    Derive one namespaced stem rule per feature so ``spec`` in feature A cannot collide with
    ``spec`` in feature B. This is evaluated on every load, allowing a newly-created feature to
    work immediately. The configuration comes before the index that a command reads through, so
    this one listing of `specs/` is its own.
    """
    ignored = tuple(Glob.parse(pattern, root) for pattern in ignore)
    specs = root / "specs"
    features = [] if any(g.covers_dir(specs) for g in ignored) else sorted(
        d for d in specs.glob("*/") if not any(g.covers_dir(d) for g in ignored))
    rules: list[GlossaryRule] = []
    for name in ("spec", "plan", "tasks"):
        for path in (d / f"{name}.md" for d in features):
            if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
                continue
            pattern = escape(path.relative_to(root).as_posix())
            rules.append(GlossaryRule(Glob.parse(pattern, root), (), path.parent.name,
                                      f"spec_kit ({pattern})", "stem"))
    return rules


def _catalogs(entries: list, root: Path) -> tuple[CatalogSpec, ...]:
    catalogs: list[CatalogSpec] = []
    for i, spec in enumerate(entries):
        field = f"catalogs[{i}]"
        if not isinstance(spec, dict):
            raise InvalidConfig(f"{field}: expected a mapping")
        _known(spec, field, ("file", "items", "term", "cover", "glob"))
        file = spec.get("file")
        patterns = _strings(spec.get("glob", []), f"{field}.glob", scalar=True)
        if file is None and not patterns:
            raise InvalidConfig(f"{field}: expected a file or a glob")
        if patterns and spec.get("cover"):
            raise InvalidConfig(f"{field}.cover: a catalog with a glob lists every matched file, "
                                "so it takes no cover")
        if file is not None:
            file = _string(file, f"{field}.file")
        items = _string(spec.get("items") or "skills", f"{field}.items")
        try:
            parse_items(items)
        except ValueError:
            raise InvalidConfig(
                f"{field}.items: '{items}' is not a supported path for {file}; use dotted "
                "keys with [*], such as plugins[*].name or $.capabilities.skills[*].id") from None
        term = spec.get("term") or "basename"
        if term not in ("basename", "name", "literal", "path"):
            raise InvalidConfig(f"{field}.term: expected basename, name, literal, or path")
        cover = _strings(spec.get("cover", []), f"{field}.cover", scalar=True)
        catalogs.append(CatalogSpec(None if file is None else root / file, file or "ubiq.yaml",
                                    items, term, _globs(cover, root), _globs(patterns, root)))
    return tuple(catalogs)


def _schemas(entries: list, root: Path) -> tuple[SchemaSpec, ...]:
    schemas: list[SchemaSpec] = []
    for i, spec in enumerate(entries):
        field = f"schemas[{i}]"
        if not isinstance(spec, dict):
            raise InvalidConfig(f"{field}: expected a mapping")
        _known(spec, field, ("schema", "files", "format", "records"))
        schema = _string(spec.get("schema"), f"{field}.schema")
        filename = schema.split("#", 1)[0]
        if not filename or ":" in filename:
            raise InvalidConfig(f"{field}.schema: expected a local schema file path")
        patterns = _strings(spec.get("files"), f"{field}.files")
        if not patterns:
            raise InvalidConfig(f"{field}.files: expected at least one pattern")
        mode = spec.get("format", "document")
        if mode not in ("document", "frontmatter"):
            raise InvalidConfig(f"{field}.format: expected document or frontmatter")
        records = spec.get("records")
        if records is not None and (mode != "frontmatter" or not isinstance(records, str) or not records.strip()):
            raise InvalidConfig(f"{field}.records: expected a kind name, on a frontmatter binding")
        schemas.append(SchemaSpec(schema, _globs(patterns, root), mode, records))
    return tuple(schemas)


def _delimiters(entries: list) -> tuple[Delimiter, ...]:
    delimiters = []
    for i, spec in enumerate(entries):
        field = f"delimiters[{i}]"
        if isinstance(spec, str):
            pattern = _string(spec, field)
        elif isinstance(spec, dict):
            _known(spec, field, ("pattern", "prefix", "except", "only_known", "ns"))
            pattern = _string(spec.get("pattern") or spec.get("prefix"), field)
            if "ns" in spec and not _strings(spec["ns"], f"{field}.ns", scalar=True):
                raise InvalidConfig(f"{field}.ns: expected a string or a list of nonempty strings")
            _strings(spec.get("except", []), f"{field}.except")
            if not isinstance(spec.get("only_known", False), bool):
                raise InvalidConfig(f"{field}.only_known: expected a boolean")
        else:
            raise InvalidConfig(f"{field}: expected a string or mapping")
        if pattern.count("{term}") > 1:
            raise InvalidConfig(f"{field}: use at most one {{term}} placeholder")
        try:
            delimiters.append(compile_delimiter(spec))
        except (ValueError, re.error) as exc:
            raise InvalidConfig(f"{field}: {exc}") from exc
    return tuple(delimiters)


def _symbol_coverage(symbols, root: Path) -> tuple[Glob, ...]:
    if not isinstance(symbols, dict):
        raise InvalidConfig("symbols: expected a mapping")
    _known(symbols, "symbols", ("coverage",))
    return _globs([_relative(pattern, "symbols.coverage")
                   for pattern in _strings(symbols.get("coverage", []), "symbols.coverage")], root)


def _adoption(adoption) -> AdoptionSpec | None:
    if adoption is None:
        return None
    if not isinstance(adoption, dict):
        raise InvalidConfig("adoption: expected a mapping")
    _known(adoption, "adoption", ("readme", "goal", "finished"))
    paths = {}
    for field in ("readme", "goal"):
        if field in adoption:
            paths[field] = _relative(_string(adoption[field], f"adoption.{field}"), f"adoption.{field}")
    finished: tuple[str, ...] = ()
    if "finished" in adoption:
        listed = _strings(adoption["finished"], "adoption.finished")
        if not listed or set(listed) - {"observed", "partial", "unknown", "not applicable"}:
            raise InvalidConfig("adoption.finished: expected observed, partial, unknown, or not applicable")
        finished = tuple(listed)
    # An empty mapping configures nothing, as it did when the section stayed a raw dict.
    return AdoptionSpec(paths.get("readme"), paths.get("goal"), finished) if adoption else None


def _globs(patterns: list[str], root: Path) -> tuple[Glob, ...]:
    return tuple(Glob.parse(pattern, root) for pattern in patterns)


def load_config(root: Path) -> Config:
    cfg: dict = deepcopy(DEFAULT_CONFIG)
    path = root / "ubiq.yaml"
    if path.exists():
        try:
            user = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (yaml.YAMLError, OSError, UnicodeError) as exc:
            raise InvalidConfig(f"cannot read configuration: {exc}") from exc
        if user is None:
            user = {}
        if not isinstance(user, dict):
            raise InvalidConfig("expected a YAML mapping")
        _known(user, "", DEFAULT_CONFIG)
        cfg.update({k: v for k, v in user.items() if v is not None})

    if not isinstance(cfg["agent_imports"], bool):
        raise InvalidConfig("agent_imports: expected true or false")
    if not isinstance(cfg["spec_kit"], bool):
        raise InvalidConfig("spec_kit: expected true or false")
    try:
        maps = tuple(presets(cfg["maps"]))
    except (ValueError, TypeError) as exc:
        raise InvalidConfig(str(exc)) from None

    for key in ("docs", "ignore", "id_patterns", "ref_fields", "external_id_patterns",
                "unlinked_except", "restated_values", "candidate_except"):
        cfg[key] = _strings(cfg[key], key)
    for key in ("term_field", "overlays", "historical", "candidate_shapes"):
        cfg[key] = _strings(cfg[key], key, scalar=True)
    try:
        shapes = Shape.parse(cfg["candidate_shapes"])
    except ValueError as exc:
        raise InvalidConfig(f"candidate_shapes: {exc}") from None
    if not cfg["term_field"]:
        raise InvalidConfig("term_field: expected at least one field")
    if cfg["frontmatter"] not in ("strict", "lenient"):
        raise InvalidConfig("frontmatter: expected strict or lenient")
    for key in ("glossary", "catalogs", "delimiters", "schemas"):
        if not isinstance(cfg[key], list):
            raise InvalidConfig(f"{key}: expected a list")

    rules = _glossary(cfg["glossary"], cfg["term_field"], root)
    if cfg["spec_kit"]:
        rules += _spec_kit(cfg["ignore"], root)
    delimiters = _delimiters(cfg["delimiters"])

    config = Config(
        root=root,
        glossary=tuple(rules),
        docs=_globs(cfg["docs"], root),
        historical=_globs(cfg["historical"], root),
        ignore=_globs(cfg["ignore"], root),
        overlays=_globs(cfg["overlays"], root),
        term_field=tuple(cfg["term_field"]),
        lenient=cfg["frontmatter"] == "lenient",
        ref_fields=tuple(cfg["ref_fields"]),
        id_patterns=_regexes(cfg["id_patterns"], "id_patterns"),
        external_id_patterns=_regexes(cfg["external_id_patterns"], "external_id_patterns"),
        delimiters=delimiters,
        fences=_fences(cfg["fences"]),
        catalogs=_catalogs(cfg["catalogs"], root),
        schemas=_schemas(cfg["schemas"], root),
        policies=_policies(cfg["references"], cfg["unlinked_mentions"]),
        unlinked_except=tuple(cfg["unlinked_except"]),
        restated_values=tuple(cfg["restated_values"]),
        candidate_shapes=shapes,
        candidate_except=tuple(cfg["candidate_except"]),
        edges=_edges(cfg["edges"], tuple(cfg["ref_fields"]), root),
        adoption=_adoption(cfg["adoption"]),
        coverage=_coverage(cfg["coverage"], root),
        readme_field=_string(cfg["readme_field"], "readme_field"),
        sync=_sync(cfg["sync"], root),
        symbol_coverage=_symbol_coverage(cfg["symbols"], root),
        support=_support(cfg["support"], root),
        agent_imports=cfg["agent_imports"],
        spec_kit=cfg["spec_kit"],
        maps=maps,
    )
    broken = broken_guarantees(config)
    if broken:
        raise InvalidConfig("; ".join(broken))
    return config
