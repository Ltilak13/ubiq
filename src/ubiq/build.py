"""Build a repository and check it: the pipeline behind `ubiq check`.

`build` reads one repository and the dependencies it composes into a `Build`.
`check` runs every diagnostic over a build. A `Build` answers the questions the
commands ask of it: its composition, its composition edges (built once), the
record a name resolves to, and its reference diagnostics. The diagnostic codes
are listed in check.py.

A rule in `RULES` takes one build and returns its diagnostics; it reads its own
configuration and returns none when that is unset. Add a diagnostic by adding a
rule there.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from . import authored_mermaid, mermaid, readmes, record_maps, related, spec_kit
from .catalog import CatalogError, catalog_cover_gaps, catalog_refs
from .check import Diagnostic, at, restated_values, run_checks
from .config import EDGE_KINDS, Config, InvalidConfig, load_config
from .dependencies import validate_checkout
from .discovery import markdown_files
from .files import display_path
from .globs import Glob, GlobError, first_match
from .graph import (
    Edge,
    Layout,
    Repository,
    _include_cycles,
    across_repositories,
    build_edges,
    check_edges,
    cross_edges,
    owners,
    walk,
)
from .records import ConflictingGlossary, Glossary, Term, assemble_glossary, normalize
from .scan import Ref, file_link_targets, scan_docs
from .schemas import Binding, assess_schemas, declared_inputs


class UnknownEdgeKind(LookupError):
    """A graph selection requested an undeclared edge kind or field."""


class ScanTrace:
    """Discovery evidence collected only when requested by explain."""

    def __init__(self, root: Path):
        self.root = root
        self.files: dict[str, dict] = {}
        self.unmatched: list[dict] = []

    def record(self, path: Path, role: str, *, pattern: str | None = None,
               source: Path | None = None, ignored_by: str | None = None):
        name = display_path(path.resolve(), self.root)
        item = self.files.setdefault(name, {
            "file": name, "included": False, "historical": False,
            "exists": path.is_file(), "scanned": False, "reasons": []})
        reason = {"kind": role}
        if pattern is not None:
            reason["pattern"] = pattern
        if source is not None:
            reason["from"] = display_path(source.resolve(), self.root)
        if ignored_by is not None:
            reason["ignored_by"] = ignored_by
        else:
            item["included"] = True
            item["historical"] |= role == "historical"
        if reason not in item["reasons"]:
            item["reasons"].append(reason)

    def result(self) -> dict:
        files = sorted(self.files.values(), key=lambda item: item["file"])
        for item in files:
            item["reasons"].sort(key=lambda reason: json.dumps(reason, sort_keys=True))
        return {"files": files, "unmatched": sorted(
            self.unmatched, key=lambda item: (item["kind"], item["pattern"]))}


def _ignored(path: Path, ignore: tuple[Glob, ...]) -> str | None:
    rule = first_match(ignore, path)
    return rule.pattern if rule else None


def expand(globs: tuple[Glob, ...], ignore: tuple[Glob, ...],
           trace: ScanTrace | None = None, role: str = "docs") -> list[Path]:
    """The files `globs` match that `ignore` does not, recorded in `trace` when given."""
    out: set[Path] = set()
    for glob in globs:
        matched = False
        # explain reports every ignored candidate, so it walks ignored directories.
        for path in glob.walk(ignore, prune=trace is None):
            if not path.is_file():
                continue
            matched = True
            ignored = _ignored(path, ignore)
            if trace is not None:
                trace.record(path, role, pattern=glob.pattern, ignored_by=ignored)
            if ignored is None:
                out.add(path)
        if not matched and trace is not None:
            item = {"kind": role, "pattern": glob.pattern}
            if item not in trace.unmatched:
                trace.unmatched.append(item)
    return sorted(out)


def close_docs(root: Path, seeds: list[Path], ignore: tuple[Glob, ...],
               trace: ScanTrace | None = None, *, agent_imports: bool = False) -> list[Path]:
    """Follow existing in-repo links while recording all encountered reasons."""
    seen = {path.resolve() for path in seeds}
    queue = sorted(seen)
    while queue:
        path = queue.pop()
        try:
            linked = file_link_targets(path, root, agent_imports=agent_imports)
        except (OSError, UnicodeError):
            continue
        for target in linked:
            key = target.resolve()
            ignored = _ignored(target, ignore)
            if trace is not None:
                trace.record(target, "link", source=path, ignored_by=ignored)
            if ignored is not None or key in seen:
                continue
            seen.add(key)
            queue.append(target)
    return sorted(seen, key=str)


def installed(cfg: Config) -> list[Path]:
    """The files `edges.install` places once the repository is installed."""
    return expand(cfg.edges.install, cfg.ignore, None, "install")


def load_glossary(cfg: Config, trace: ScanTrace | None = None,
                  namespace: str | None = None) -> tuple[Glossary, list[Path]]:
    """The records that the glossary rules and overlays define, and the overlay files.

    Each record takes `namespace`, the name another repository gives this one.
    """
    overlay_files = expand(cfg.overlays, cfg.ignore, trace, "overlay")
    sources = [
        (path, rule.term_field, rule.ns, rule.label, rule.term_from)
        for rule in cfg.glossary
        for path in expand((rule.glob,), cfg.ignore, trace, "glossary")
    ]
    glossary = assemble_glossary(cfg.root, sources, overlay_files, cfg.term_field, cfg.lenient,
                                 ref_fields=cfg.ref_fields)
    for term in glossary.terms:
        term.repository = namespace
    return glossary, overlay_files


@dataclass
class Build:
    glossary: Glossary
    refs: list[Ref]
    config: Config
    diagnostics: list[Diagnostic]  # assembly errors: catalogs, unreadable files
    docs: list[Path]               # every scanned document, resolved
    historical: set[Path]          # the historical subset of `docs`
    layout: Layout
    dependencies: list[Build] = field(default_factory=list)
    namespace: str | None = None   # `b/c` for dependency `c` of dependency `b`; None at the top
    _edges: list[Edge] | None = field(default=None, init=False, repr=False, compare=False)

    def composition(self) -> list[Build]:
        """This build and every build it composes, each once."""
        found: dict[Path, Build] = {}
        pending = [self]
        while pending:
            item = pending.pop()
            if item.config.root not in found:
                found[item.config.root] = item
                pending.extend(reversed(item.dependencies))
        return list(found.values())

    def edges(self) -> list[Edge]:
        """The composition edges of this build and its dependencies, built once.

        Read it after `build` returns; callers must not change the list.
        """
        if self._edges is None:
            edges: list[Edge] = []
            for item in self.composition():
                layout, cfg = item.layout, item.config
                live = [path for path in item.docs if path not in item.historical]
                edges.extend(build_edges(item.glossary, item.refs, cfg.edges, cfg.root, layout.local))
                edges.extend(cross_edges(live, layout, owners(item.glossary, cfg.root, layout.local)))
            self._edges = edges
        return self._edges

    def composition_path(self, path: Path) -> str:
        """`path` as `<namespace>/<relative path>` within the composition."""
        for item in self.composition():
            if path.is_relative_to(item.config.root):
                relative = path.relative_to(item.config.root).as_posix()
                return f"{item.namespace}/{relative}" if item.namespace else relative
        return str(path)

    def assembly_errors(self) -> list[Diagnostic]:
        """The errors that stop commands which only need the glossary."""
        return [*(d for d in self.diagnostics if d.is_error), *(Diagnostic("E005", message, path)
                          for path, message in self.glossary.invalid)]

    def checked_refs(self) -> list[Ref]:
        """The references `ubiq check` reports on: across repositories, minus covered missing links."""
        layout, cfg = self.layout, self.config
        return [r for r in across_repositories(self.refs, layout,
                                               tuple(r.glob for r in cfg.part_rules))
                if not (r.kind == "link" and layout.covers_missing_link(r.file, r.target))]

    def reference_diagnostics(self) -> list[Diagnostic]:
        """The checked references' diagnostics; `ubiq adoption` counts these warnings too."""
        glossary, cfg = self.glossary, self.config
        skip_mentions = {path.resolve() for path in
                         [*glossary.overlay_sources.values(), *glossary.section_overlays]}
        # A consuming repository does not own dependency prose reached through links.
        # Keep explicit references checked; only plain-mention suggestions stay local.
        skip_mentions.update(path.resolve() for path in self.docs
                             if not path.resolve().is_relative_to(cfg.root))
        diags = run_checks(
            glossary, self.checked_refs(), cfg.external_id_patterns,
            skip_unlinked=skip_mentions, unlinked_except=cfg.unlinked_except, lenient=cfg.lenient)
        diags.extend(restated_values(glossary, cfg.restated_values, cfg.lenient))
        return diags

    def resolve(self, query: str) -> Term:
        """The one record `query` names. A name defined here wins, as its directory
        does once installed; `<repository>/<name>` names another repository's record."""
        others: Sequence[Repository] = self.layout.repositories

        def find(g: Glossary, q: str) -> list:
            ns, name = g.split(q)
            return g.resolve(name, ns)
        prefixed = [(r.glossary, query[len(r.name) + 1:]) for r in others
                    if query.startswith(f"{r.name}/")]
        matches = find(*prefixed[0]) if prefixed else (
            find(self.glossary, query) or [t for r in others if not r.named for t in find(r.glossary, query)])
        matches = list({id(t): t for t in matches}.values())
        if len(matches) != 1:
            found = ", ".join(t.qualified for t in matches) or "no record"
            raise LookupError(f"{query!r} must name one record ({found})")
        return matches[0]

    def select_edges(self, target: str | None, kinds, callers: bool,
                     depth: int | None) -> tuple[Term | None, list[Edge]]:
        """The walk's start record and the composition edges it shows."""
        edges = self.edges()
        if kinds:
            from .schemas import edge_names
            known = {*EDGE_KINDS, *self.config.ref_fields, *edge_names(self.config),
                     *(e.kind for e in edges), *(e.name for e in edges if e.name)}
            unknown = sorted(set(kinds) - known)
            if unknown:
                raise UnknownEdgeKind(f"unknown edge kind {', '.join(unknown)}; expected one of "
                                      f"{', '.join(sorted(known))}")
            # A kind selects its edges, and a field name selects the edges that field declares.
            edges = [e for e in edges if e.kind in kinds
                     or (e.name in kinds and e.name not in EDGE_KINDS)]
        start = self.resolve(target) if target else None
        return start, walk(edges, start, callers, depth)

    def related(self, target: str, edge: str, forward: bool = False) -> tuple[Term, list[Edge]]:
        """The record `target` names and its forward or inverse lookup over `edge`."""
        record = self.resolve(target)
        return record, related.lookup(self.edges(), edge, record, forward)


def pinned_inputs(cfg: Config, glossary: Glossary, bindings: list[Binding] | None = None) -> list[Path]:
    """The files that `ubiq check` and `ubiq query` read from a dependency checkout.

    `validate_checkout` adds the files that the dependency's globs match. This lists the
    rest: the files that its docs, historical docs, overlays, and README membership files
    link to, its installed files, record and overlay files, and the sources and evidence
    that its schema targets declare. Pass `bindings` to reuse an assessment of its schemas.
    """
    readme_files = [membership.readme for membership in readmes.declarations(cfg, glossary)[0]]
    seeds = [*expand((*cfg.docs, *cfg.historical, *cfg.overlays), cfg.ignore), *readme_files]
    docs = close_docs(cfg.root, seeds, cfg.ignore, agent_imports=cfg.agent_imports)
    if bindings is None:
        bindings = assess_schemas(cfg, glossary, retain_scan_errors=True)
    return [*docs, *readme_files, *installed(cfg), *(t.file for t in glossary.terms),
            *glossary.overlay_sources, *glossary.overlay_sources.values(),
            *declared_inputs(cfg.root, bindings)]


def assemble_layout(cfg: Config, load: Callable[[Config, str], Glossary] | None = None,
                    configs: dict[Path, Config] | None = None) -> Layout:
    """Assemble installed files and records, using the composition loader for named dependencies."""
    external, unread = [], []
    names = Counter(dep.path.resolve().name for dep in cfg.edges.external)
    for dependency in cfg.edges.external:
        repo = dependency.path
        name = dependency.name or repo.resolve().name
        name = name if dependency.name or names[name] == 1 else str(repo.resolve())
        if not repo.is_dir():
            if dependency.name is not None:
                if dependency.required or repo.exists():
                    raise InvalidConfig(f"dependency {dependency.name!r} at {repo}: checkout directory not found")
                continue
            unread.append((repo, "was not found"))
            continue
        try:
            other = (configs or {}).get(repo.resolve()) or load_config(repo.resolve())
            glossary = load(other, name) if load and dependency.name else load_glossary(other, namespace=name)[0]
            if dependency.name is not None and glossary.invalid:
                raise InvalidConfig(f"dependency {dependency.name!r}: {glossary.invalid}")
            files = installed(other)
            if dependency.revision:
                validate_checkout(dependency, other, pinned_inputs(other, glossary))
        except GlobError as exc:
            if dependency.name is not None:
                raise InvalidConfig(f"dependency {dependency.name!r} at {repo}: {exc}") from exc
            unread.append((repo, f"cannot be scanned ({exc})"))
            continue
        except (InvalidConfig, ConflictingGlossary) as exc:
            if dependency.name is not None:
                raise InvalidConfig(f"dependency {dependency.name!r} at {repo}: {exc}") from exc
            unread.append((repo, f"has invalid configuration ({exc})"))
            continue
        if not files and dependency.name is None:
            unread.append((repo, "installs nothing (no edges.install match)"))
        # Records take the directory name, or the full path when two repositories share it.
        external.append(Repository(name, repo, files, glossary, dependency.name is not None,
                                   other.edges))
    return Layout.build(installed(cfg), external, unread)


def build(root: Path, trace: ScanTrace | None = None, cfg: Config | None = None, *,
          _loaded: dict[Path, Build] | None = None, _namespace: str | None = None,
          configs: dict[Path, Config] | None = None) -> Build:
    root = root.resolve()
    loaded = {} if _loaded is None else _loaded
    if root in loaded:
        return loaded[root]
    cfg = cfg or load_config(root)
    glossary, overlay_files = load_glossary(cfg, trace, _namespace)
    result = Build(glossary, [], cfg, [], [], set(), Layout([]), namespace=_namespace)
    loaded[root] = result

    def load_dependency(other: Config, name: str) -> Glossary:
        namespace = f"{_namespace}/{name}" if _namespace else name
        child = build(other.root, cfg=other, _loaded=loaded, _namespace=namespace, configs=configs)
        result.dependencies.append(child)
        return child.glossary

    layout = assemble_layout(cfg, load_dependency, configs)
    result.layout = layout
    for repository in layout.repositories:
        glossary.add_external(repository.name, repository.glossary)

    if trace is not None:
        for term in glossary.terms:
            trace.record(term.file, "record")
        for source, overlay in glossary.overlay_sources.items():
            trace.record(source, "overlay-source", source=overlay)

    memberships, extra = readmes.declarations(cfg, glossary)
    doc_files = expand(cfg.docs, cfg.ignore, trace, "docs")
    for membership in memberships:
        doc_files.append(membership.readme)
        if trace is not None:
            trace.record(membership.readme, "readme", source=membership.source)
    hist_files = expand(cfg.historical, cfg.ignore, trace, "historical")
    hist_set = {p.resolve() for p in hist_files}
    # Sidecars are docs too, so their ref_fields (uses: [...]) participate.
    for p in [*overlay_files, *hist_files]:
        if p not in doc_files:
            doc_files.append(p)
    doc_files = close_docs(root, doc_files, cfg.ignore, trace, agent_imports=cfg.agent_imports)
    if trace is not None:
        for path in doc_files:
            trace.files[display_path(path, root)]["scanned"] = True
    refs = scan_docs(doc_files, glossary, cfg, historical=hist_set, invalid=glossary.invalid)

    extra.extend(readmes.check_membership(cfg, glossary, memberships, refs, hist_set))
    catalog = cfg.policies["catalog"]
    for spec in cfg.catalogs:
        if trace is not None:
            trace.record(spec.file, "catalog")
        if not spec.file.is_file():
            extra.append(Diagnostic("E005", f"catalog file not found: {spec.path}", spec.file))
            continue
        try:
            entry_errors: list[str] = []
            catalog_entries = catalog_refs(spec, catalog, entry_errors)
            extra.extend(Diagnostic("E005", msg, spec.file) for msg in entry_errors)
            refs.extend(catalog_entries)
            cover = expand(spec.cover, cfg.ignore, trace, "cover")
            extra.extend(catalog_cover_gaps(catalog_entries, spec.file, glossary,
                                            set(cover), catalog))
        except CatalogError as e:
            extra.append(Diagnostic("E005", str(e), spec.file))

    if cfg.schemas:
        from .schemas import single_diagnostics, xref_refs
        refs.extend(xref_refs(cfg))
        from .step_refs import step_cycle_diagnostics, within_diagnostics
        extra.extend(within_diagnostics(cfg))
        from .advances import advances_diagnostics
        extra.extend(advances_diagnostics(cfg))
        extra.extend(step_cycle_diagnostics(cfg))
        from .decisions import decision_diagnostics
        extra.extend(decision_diagnostics(cfg))
        extra.extend(single_diagnostics(cfg))
    if cfg.sync is not None:
        from .scenarios import diagnostics as scenario_diagnostics
        from .schemas import record_files

        def records_of(kind: str) -> list[tuple[Path, dict]]:
            # Unreadable records are skipped: their schema binding reports them (E009).
            return [(file.path, file.data) for file in record_files(cfg, kind, skip_unreadable=True)]
        goals = records_of("goal")
        extra.extend(scenario_diagnostics(goals))
        from .scenarios import judged_diagnostics, unrouted_diagnostics
        extra.extend(unrouted_diagnostics(goals, cfg.sync.create))
        extra.extend(judged_diagnostics(goals))
        from .proof import diagnostics as proof_diagnostics
        extra.extend(proof_diagnostics(cfg.root, "goal", goals))
        from .scenarios import record_diagnostics, unproved_diagnostics
        for kind in ("feature", "plan"):
            records = records_of(kind)
            extra.extend(record_diagnostics(kind, records))
            extra.extend(unproved_diagnostics(kind, records))
            extra.extend(proof_diagnostics(cfg.root, kind, records))
    result.refs.extend(refs)
    result.diagnostics.extend(extra)
    result.docs.extend(doc_files)
    result.historical.update(hist_set)
    if _loaded is None:
        configurations = {id(t): item.config.edges for item in loaded.values()
                          for t in item.glossary.terms}
        for item in loaded.values():
            item.layout.configurations = configurations
    return result


# Rules: one build in, its diagnostics out. Each reads its own configuration.

def _reference_rule(item: Build) -> list[Diagnostic]:
    return item.reference_diagnostics()


def _delimiter_rule(item: Build) -> list[Diagnostic]:
    """A delimiter `ns` that names no namespace would resolve nothing, silently under
    `only_known`, so it is a configuration error."""
    return [Diagnostic("E008", f"delimiters[{i}].ns: {ns!r} names no namespace in the glossary",
                       item.config.root / "ubiq.yaml")
            for i, d in enumerate(item.config.delimiters) for ns in d.ns
            if normalize(ns) not in item.glossary.namespaces]


def _schema_rule(item: Build) -> list[Diagnostic]:
    if not item.config.schemas:
        return []
    from .cycles import check_cycles
    from .schemas import check_schemas
    return [*check_schemas(item.config, item.glossary), *check_cycles(item.config, item.glossary)]


def _symbol_rule(item: Build) -> list[Diagnostic]:
    if not item.config.symbol_coverage:
        return []
    from .symbols import load_symbols
    return list(load_symbols(item.config).diagnostics)


def _support_rule(item: Build) -> list[Diagnostic]:
    if not item.config.support:
        return []
    from .support_check import check_support
    return check_support(item.config)


def _adoption_rule(item: Build) -> list[Diagnostic]:
    cfg = item.config
    if not cfg.adoption:
        return []
    from . import coverage
    from .adoption import measure, render, replace_block, stable
    from .sync import SyncError
    diags: list[Diagnostic] = []
    path = cfg.root / cfg.adoption.get("readme", "ubiq.yaml")
    try:
        report = measure(item)
        if cfg.adoption.get("readme"):
            expected = replace_block(path.read_text(), render(report, cfg.root, cfg.adoption["readme"]))
            if stable(expected) != stable(path.read_text()):
                diags.append(Diagnostic("E018", "adoption block is stale; run ubiq adoption --write", path, 1))
        for error in report["errors"]:
            diags.append(Diagnostic("E018", error, path, 1))
        if cfg.adoption.get("finished"):
            for row in report["features"]:
                if row["status"] not in cfg.adoption["finished"]:
                    diags.append(Diagnostic("E018", f"{row['feature']}: {row['status']} is unfinished", path, 1))
    except (OSError, ValueError, coverage.MeasurementError, SyncError) as exc:
        diags.append(Diagnostic("E018", f"adoption unavailable: {exc}", path, 1))
    return diags


def _edge_rule(item: Build) -> list[Diagnostic]:
    cfg = item.config
    live = [path for path in item.docs if path not in item.historical]
    return check_edges(item.glossary, item.checked_refs(), cfg.edges, cfg.root, live, item.layout)


RULES: tuple[Callable[[Build], list[Diagnostic]], ...] = (
    _reference_rule, _delimiter_rule, _schema_rule, _symbol_rule, _support_rule, _adoption_rule, _edge_rule)


def _live_docs(built: Build) -> list[Path]:
    """This repository's own live docs, without dependency or historical files."""
    return [p for p in built.docs if p not in built.historical and p.is_relative_to(built.config.root)]


def _graph_blocks(built: Build) -> list[Diagnostic]:
    """W009: marked mermaid blocks in this repository's live docs that differ from its graph."""
    from functools import cache

    from .schema_diagram import render as render_schema
    from .state_diagram import facts
    from .state_diagram import render as render_states

    @cache
    def schema_lines() -> list[str]:
        try:
            return render_schema(built.config)
        except InvalidConfig as exc:
            raise LookupError(str(exc)) from exc

    problems: dict[tuple[Path, int, str], None] = {}

    def generate(attrs: dict[str, str]) -> list[str]:
        if attrs.get("view") == "schema":
            return schema_lines()
        if attrs.get("view") == "states":
            term = built.resolve(attrs["target"])
            found = facts(term.file)[2]
            problems.update(dict.fromkeys((p.file, p.line, p.message) for p in found))
            if found:
                raise LookupError(f"{term.qualified} has state facts that cannot be drawn")
            return render_states(term.file, term.qualified)
        kinds = [k for k in attrs.get("kind", "").split(",") if k]
        callers = "callers" in attrs
        depth = int(attrs["depth"]) if "depth" in attrs else None
        start, edges = built.select_edges(attrs.get("target"), kinds, callers, depth)
        return mermaid.render(edges, start, callers)
    diags = mermaid.check(_live_docs(built), generate)
    return diags + [Diagnostic("W009", f"state diagram: {message}", file, line)
                    for file, line, message in problems]


def _related_views(built: Build) -> list[Diagnostic]:
    """W013: marked relationship tables in this repository's live docs that differ from its records."""
    from .schemas import edge_inverses
    return related.check(_live_docs(built), built.config.root, built.related, edge_inverses(built.config))


class Checked(NamedTuple):
    diagnostics: list[Diagnostic]
    terms: int
    refs: int
    scanned: int = 0    # Markdown documents in the top-level build's `docs`
    markdown: int = 0   # Markdown files under the root that `ignore` does not exclude


def check(root: Path, cfg: Config | None = None,
          configs: dict[Path, Config] | None = None) -> Checked:
    """Every check diagnostic, with the term and reference counts."""
    result = build(root, cfg=cfg, configs=configs)
    composition = result.composition()
    diags = [diag for item in composition
             for diag in [*item.diagnostics, *(d for rule in RULES for d in rule(item))]]
    cycles = _include_cycles(result.edges())
    cycles = [diag for item in composition for diag in at(item.config.edges.severity.get("include"),
              [d for d in cycles if d.file in item.docs])]
    diags.extend(_graph_blocks(result))
    diags.extend(_related_views(result))
    diags.extend(record_maps.check(result))
    diags.extend(authored_mermaid.check(_live_docs(result), result.resolve, result.edges()))
    if result.config.spec_kit:
        diags.extend(spec_kit.check(result.config.root, result.glossary.by_file))
    existing = {(d.code, d.message, d.file, d.line) for d in diags}
    diags.extend(d for d in cycles if (d.code, d.message, d.file, d.line) not in existing)
    scanned = sum(path.suffix in {".md", ".mdc"} for path in result.docs)
    markdown = len(markdown_files(result.config.root, result.config.ignore))
    return Checked(diags, len(result.glossary.terms), len(result.refs), scanned, markdown)
