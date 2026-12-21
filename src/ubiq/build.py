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

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

from . import (
    authored_mermaid,
    coverage,
    mermaid,
    readmes,
    record_maps,
    reference_blocks,
    related,
    repeated_steps,
    spec_kit,
)
from .advances import advances_diagnostics
from .base import Diagnostic, GherkinMissing, display_path
from .catalog import (
    CatalogError,
    catalog_cover_gaps,
    catalog_glob_refs,
    catalog_path_gaps,
    catalog_refs,
)
from .catalog import anchor as catalog_anchor
from .catalog import glob_matches as catalog_glob_matches
from .check import at, restated_values, run_checks
from .checked import lists, outlines, table_keys, tables, task_lists
from .config import EDGE_KINDS, Config, InvalidConfig, load_config
from .cycles import check_criterion_cycles, check_cycles, check_symmetric
from .decisions import cited_proposed_diagnostics, decision_diagnostics
from .dependencies import UnavailableDependency, load_dependency
from .discovery import markdown_files
from .files import ScanTrace, close_docs, expand, installed
from .globs import GlobError
from .glossary import glossary_sources, read_glossary
from .goal_index import goal_index_diagnostics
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
from .identifiers import identifier_diagnostics
from .index import Index
from .interactions import KIND as INTERACTS
from .interactions import derive, feature_facts, touching
from .moves import move_diagnostics
from .plan_index import plan_index_diagnostics
from .proof import diagnostics as proof_diagnostics
from .proof import (
    judged_diagnostics,
    unproved_diagnostics,
    unrouted_diagnostics,
    unrouted_step_diagnostics,
)
from .records import ConflictingGlossary, Glossary, Term, normalize
from .scan import Ref, scan_docs
from .schema_diagram import check_tables
from .schema_diagram import render as render_schema
from .schemas import (
    RecordFile,
    check_schemas,
    constant_field_diagnostics,
    edge_inverses,
    edge_names,
    edge_providers,
    field_reader_diagnostics,
    record_files,
    single_diagnostics,
    xref_refs,
)
from .state_diagram import facts
from .state_diagram import render as render_states
from .step_refs import step_cycle_diagnostics, within_diagnostics
from .support_check import check_support
from .symbols import load_symbols
from .tracking.sync import SyncError
from .trial_results import diagnostics as trial_result_diagnostics
from .trial_results import with_trials
from .trials import diagnostics as trial_diagnostics
from .workflow_diagram import render as render_workflows

if TYPE_CHECKING:
    from .symbols import SymbolRegistry


class UnknownEdgeKind(LookupError):
    """A graph selection requested an undeclared edge kind or field."""


@dataclass
class Build:
    glossary: Glossary
    refs: list[Ref]
    config: Config
    diagnostics: list[Diagnostic]  # assembly errors: catalogs, unreadable files
    docs: list[Path]               # every scanned document, resolved
    historical: set[Path]          # the historical subset of `docs`
    layout: Layout
    index: Index                   # this repository's one record index for the command
    dependencies: list[Build] = field(default_factory=list)
    namespace: str | None = None   # `b/c` for dependency `c` of dependency `b`; None at the top
    _edges: list[Edge] | None = field(default=None, init=False, repr=False, compare=False)
    _symbols: SymbolRegistry | None = field(default=None, init=False, repr=False, compare=False)

    def symbols(self) -> SymbolRegistry:
        """The symbol registry of this build, with W020 over its documents, analysed once."""
        if self._symbols is None:
            self._symbols = load_symbols(self.index, self.docs)
        return self._symbols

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

    def edges(self) -> Sequence[Edge]:
        """The composition edges of this build and its dependencies, built once.

        Read it after `build` returns.
        """
        if self._edges is None:
            edges: list[Edge] = []
            for item in self.composition():
                layout, cfg = item.layout, item.config
                live = [path for path in item.docs if path not in item.historical]
                edges.extend(build_edges(item.glossary, item.refs, cfg.edges, cfg.root, layout.local))
                edges.extend(cross_edges(live, layout, owners(item.glossary, cfg.root, layout.local),
                                         item.index))
            self._edges = edges
        return self._edges

    def composition_path(self, path: Path) -> str:
        """`path` as `<namespace>/<relative path>` within the composition."""
        for item in self.composition():
            if path.is_relative_to(item.config.root):
                relative = display_path(path, item.config.root)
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
            skip_unlinked=skip_mentions, unlinked_except=cfg.unlinked_except)
        diags.extend(restated_values(glossary, cfg.restated_values))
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
            known = {*EDGE_KINDS, INTERACTS, *self.config.ref_fields, *edge_names(self.index),
                     *(e.kind for e in edges), *(e.name for e in edges if e.name)}
            unknown = sorted(set(kinds) - known)
            if unknown:
                raise UnknownEdgeKind(f"unknown edge kind {', '.join(unknown)}; expected one of "
                                      f"{', '.join(sorted(known))}")
            # A kind selects its edges, and a field name selects the edges that field declares.
            edges = [e for e in edges if e.kind in kinds
                     or (e.name in kinds and e.name not in EDGE_KINDS)]
        start = self.resolve(target) if target else None
        shown = walk(edges, start, callers, depth)
        # Interactions are derived only on request: they read every covered Python module.
        if kinds and INTERACTS in kinds:
            derived = self.interactions()
            shown += derived if start is None else touching(derived, start, callers)
        return start, shown

    def interactions(self) -> list[Edge]:
        """The derived `interacts` edges between this repository's feature records."""
        return derive(feature_facts(self.glossary, self.index), self.symbols())

    def related(self, target: str, edge: str, forward: bool = False) -> tuple[Term, list[Edge]]:
        """The record `target` names and its forward or inverse lookup over `edge`."""
        record = self.resolve(target)
        return record, related.lookup(self.edges(), edge, record, forward)


def assemble_layout(index: Index, load: Callable[[Config, str], Glossary] | None = None,
                    configs: dict[Path, Config] | None = None) -> Layout:
    """Assemble installed files and records of the repository of `index`, using the composition
    loader for named dependencies. This repository's files are walked through `index`, a
    dependency's through its glossary's."""
    cfg = index.config
    external, unread = [], []
    names = Counter(dep.path.resolve().name for dep in cfg.edges.external)
    for dependency in cfg.edges.external:
        repo = dependency.path
        name = dependency.name or repo.resolve().name
        name = name if dependency.name or names[name] == 1 else str(repo.resolve())
        loaded = load_dependency(dependency, name, configs=configs,
                                 glossary=load if dependency.name else None)
        if isinstance(loaded, UnavailableDependency):
            exc = loaded.error
            if loaded.missing:
                if dependency.name is None:
                    unread.append((repo, "was not found"))
                elif dependency.required or repo.exists():
                    raise InvalidConfig(f"dependency {dependency.name!r} at {repo}: checkout directory not found")
                continue
            if not isinstance(exc, (GlobError, InvalidConfig, ConflictingGlossary)):
                raise exc
            if dependency.name is not None:
                raise InvalidConfig(f"dependency {dependency.name!r} at {repo}: {exc}") from exc
            problem = "cannot be scanned" if isinstance(exc, GlobError) else "has invalid configuration"
            unread.append((repo, f"{problem} ({exc})"))
            continue
        # An unnamed dependency with an invalid glossary is still read; query marks it unavailable.
        other, glossary = loaded.config, loaded.glossary
        try:
            files = installed(glossary.index)
        except GlobError as exc:
            if dependency.name is not None:
                raise InvalidConfig(f"dependency {dependency.name!r} at {repo}: {exc}") from exc
            unread.append((repo, f"cannot be scanned ({exc})"))
            continue
        if not files and dependency.name is None:
            unread.append((repo, "installs nothing (no edges.install match)"))
        # Records take the directory name, or the full path when two repositories share it.
        external.append(Repository(name, repo, files, glossary, dependency.name is not None,
                                   other.edges))
    return Layout.build(installed(index), external, unread)


def build(root: Path, trace: ScanTrace | None = None, cfg: Config | None = None, *,
          _loaded: dict[Path, Build] | None = None, _namespace: str | None = None,
          configs: dict[Path, Config] | None = None, index: Index | None = None) -> Build:
    """Build the repository at `root` and its dependencies, each with its own `Index`;
    `index` is the top repository's, when the caller shares one."""
    root = root.resolve()
    loaded = {} if _loaded is None else _loaded
    if root in loaded:
        return loaded[root]
    cfg = cfg or load_config(root)
    index = index or Index(cfg)
    glossary, overlay_files = read_glossary(index, _namespace)
    if trace is not None:
        glossary_sources(index, trace)
    result = Build(glossary, [], cfg, [], [], set(), Layout([]), index, namespace=_namespace)
    loaded[root] = result

    def compose(other: Config, name: str) -> Glossary:
        namespace = f"{_namespace}/{name}" if _namespace else name
        child = build(other.root, cfg=other, _loaded=loaded, _namespace=namespace, configs=configs)
        result.dependencies.append(child)
        return child.glossary

    layout = assemble_layout(index, compose, configs)
    result.layout = layout
    for repository in layout.repositories:
        glossary.add_external(repository.name, repository.glossary)

    if trace is not None:
        for term in glossary.terms:
            trace.record(term.file, "record")
        for source, overlay in glossary.overlay_sources.items():
            trace.record(source, "overlay-source", source=overlay)

    memberships, extra = readmes.declarations(cfg, glossary)
    doc_files = expand(cfg.docs, cfg.ignore, trace, "docs", index=index)
    for membership in memberships:
        doc_files.append(membership.readme)
        if trace is not None:
            trace.record(membership.readme, "readme", source=membership.source)
    hist_files = expand(cfg.historical, cfg.ignore, trace, "historical", index=index)
    hist_set = {p.resolve() for p in hist_files}
    # Sidecars are docs too, so their ref_fields (uses: [...]) participate.
    for p in [*overlay_files, *hist_files]:
        if p not in doc_files:
            doc_files.append(p)
    doc_files = close_docs(doc_files, index, trace)
    if trace is not None:
        for path in doc_files:
            trace.files[display_path(path, root)]["scanned"] = True
    refs = scan_docs(doc_files, glossary, cfg, historical=hist_set, invalid=glossary.invalid)

    extra.extend(readmes.check_membership(cfg, glossary, memberships, refs, hist_set))
    catalog = cfg.policies["catalog"]
    for spec in cfg.catalogs:
        if spec.file is not None:
            if trace is not None:
                trace.record(spec.file, "catalog")
            if not spec.file.is_file():
                extra.append(Diagnostic("E005", f"catalog file not found: {spec.path}", spec.file))
                continue
        where = catalog_anchor(spec, cfg.root)
        try:
            entry_errors: list[str] = []
            matched, unmatched = catalog_glob_matches(spec, cfg.ignore, trace, index)
            extra.extend(unmatched)
            cover = expand(spec.cover, cfg.ignore, trace, "cover", index=index)
            if spec.term == "path":
                extra.extend(catalog_path_gaps(spec, set(cover), catalog, entry_errors,
                                               index, matched))
            else:
                catalog_entries = catalog_refs(spec, catalog, index, entry_errors)
                derived, no_record = catalog_glob_refs(spec, matched, cfg.root, glossary, catalog)
                refs.extend(catalog_entries)
                refs.extend(derived)
                extra.extend(no_record)
                extra.extend(catalog_cover_gaps(catalog_entries, where, glossary,
                                                set(cover), catalog))
            extra.extend(Diagnostic("E005", msg, where) for msg in entry_errors)
        except CatalogError as e:
            extra.append(Diagnostic("E005", str(e), where))

    extra.extend(plan_index_diagnostics(index))
    extra.extend(goal_index_diagnostics(index))
    if cfg.schemas:
        refs.extend(xref_refs(index))
        extra.extend(within_diagnostics(index))
        extra.extend(advances_diagnostics(index))
        if _namespace is None:
            extra.extend(trial_diagnostics(index))
        extra.extend(step_cycle_diagnostics(index))
        extra.extend(decision_diagnostics(index))
        extra.extend(cited_proposed_diagnostics(index, doc_files))
        extra.extend(move_diagnostics(index))
        extra.extend(single_diagnostics(index))
    # Tracking records belong to their own repository's sync: a dependency's are checked
    # by its own `ubiq check`, not by each repository that composes it.
    if cfg.sync is not None and _namespace is None:
        # scenarios loads gherkin (about 80 ms), which most commands do not need
        from .scenarios import diagnostics as scenario_diagnostics

        def records_of(kind: str) -> list[RecordFile]:
            # Unreadable records are skipped: their schema binding reports them (E009).
            return list(record_files(index, kind, skip_unreadable=True))
        goals = records_of("goal")
        missing: list[Diagnostic] = []

        def scenarios_of(find, *args):
            # An install without the gherkin extra reports one error where it needs the parser.
            try:
                return find(*args)
            except GherkinMissing as exc:
                if not missing:
                    missing.append(Diagnostic("E016", str(exc), cfg.root))
                return []
        extra.extend(scenarios_of(scenario_diagnostics, goals, index))
        from .scenarios import proposed_goal_diagnostics
        extra.extend(scenarios_of(proposed_goal_diagnostics, goals, records_of("plan")))
        extra.extend(unrouted_diagnostics(goals, cfg.sync.create))
        extra.extend(judged_diagnostics(goals))
        extra.extend(proof_diagnostics("goal", goals, index))
        from .scenarios import record_diagnostics
        for kind in ("feature", "plan"):
            records = records_of(kind)
            extra.extend(scenarios_of(record_diagnostics, kind, records, index))
            extra.extend(unproved_diagnostics(kind, records))
            extra.extend(proof_diagnostics(kind, records, index))
            if kind == "plan":
                extra.extend(unrouted_step_diagnostics(records))
        extra.extend(missing)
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


SCHEMA_ERRORS = ("E005", "E009")


def schema_clean(root: Path) -> bool:
    """Whether `ubiq check` reports no schema error (E005, E009) for the repository at `root`.
    A trial's `check` grader uses it."""
    return not any(d.code in SCHEMA_ERRORS for d in check(root).diagnostics)


def _trial_results(built: Build) -> list[Diagnostic]:
    """E023 and W029 for the committed trial results of the repository (decision 0023)."""
    return trial_result_diagnostics(built.index, schema_clean) if built.config.schemas else []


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

    @cache
    def symbols() -> set[str]:
        return {record.id for record in item.symbols().records}
    return [*check_schemas(item.index, item.glossary), *check_cycles(item.index, item.glossary),
            *check_symmetric(item.index, item.glossary), *check_criterion_cycles(item.index),
            *constant_field_diagnostics(item.index), *field_reader_diagnostics(item.index, symbols)]


def _symbol_rule(item: Build) -> list[Diagnostic]:
    if not item.config.symbol_coverage:
        return []
    registry = item.symbols()
    return [*registry.diagnostics, *identifier_diagnostics(item.index, registry, item.glossary)]


def _support_rule(item: Build) -> list[Diagnostic]:
    if not item.config.support:
        return []
    return check_support(item.index)


def _adoption_rule(item: Build) -> list[Diagnostic]:
    cfg = item.config
    # A dependency's scorecard belongs to its own `ubiq check`, like its tracking records.
    if not cfg.adoption or item.namespace is not None:
        return []
    # adoption imports scenarios, which loads gherkin (about 80 ms) that other commands need not pay for
    from .adoption import measure, render, replace_block, stable
    diags: list[Diagnostic] = []
    path = cfg.root / (cfg.adoption.readme or "ubiq.yaml")
    try:
        report = measure(item)
        if cfg.adoption.readme:
            text = item.index.entry(path).text
            if isinstance(text, Exception):
                raise OSError(str(text))
            expected = replace_block(text, render(report, cfg.root, cfg.adoption.readme))
            if stable(expected) != stable(text):
                diags.append(Diagnostic("E018", "adoption block is stale; run ubiq adoption --write", path, 1))
        for error in report["errors"]:
            diags.append(Diagnostic("E018", error, path, 1))
        if cfg.adoption.finished:
            for row in report["features"]:
                if row["status"] not in cfg.adoption.finished:
                    diags.append(Diagnostic("E018", f"{row['feature']}: {row['status']} is unfinished", path, 1))
    except (OSError, ValueError, coverage.MeasurementError, SyncError) as exc:
        diags.append(Diagnostic("E018", f"adoption unavailable: {exc}", path, 1))
    return diags


def _edge_rule(item: Build) -> list[Diagnostic]:
    cfg = item.config
    live = [path for path in item.docs if path not in item.historical]
    return check_edges(item.glossary, item.checked_refs(), cfg.edges, cfg.root, live, item.layout,
                       edge_providers(item.index))


RULES: tuple[Callable[[Build], list[Diagnostic]], ...] = (
    _reference_rule, _delimiter_rule, _schema_rule, _symbol_rule, _support_rule, _adoption_rule, _edge_rule)


def _live_docs(built: Build) -> list[Path]:
    """This repository's own live docs, without dependency or historical files."""
    return [p for p in built.docs if p not in built.historical and p.is_relative_to(built.config.root)]


def _graph_blocks(built: Build) -> list[Diagnostic]:
    """W009: marked mermaid blocks in this repository's live docs that differ from its graph."""

    @cache
    def schema_lines() -> list[str]:
        try:
            return render_schema(built.index)
        except InvalidConfig as exc:
            raise LookupError(str(exc)) from exc

    problems: dict[tuple[Path, int, str], None] = {}

    def generate(attrs: dict[str, str]) -> list[str]:
        if attrs.get("view") == "schema":
            return schema_lines()
        if attrs.get("view") == "workflows":
            try:
                return render_workflows(built.index)
            except InvalidConfig as exc:
                raise LookupError(str(exc)) from exc
        if attrs.get("view") == "states":
            term = built.resolve(attrs["target"])
            states, transitions, found = facts(term.file, built.index)
            problems.update(dict.fromkeys((p.file, p.line, p.message) for p in found))
            if found:
                raise LookupError(f"{term.qualified} has state facts that cannot be drawn")
            return render_states(states, transitions, term.qualified)
        kinds = [k for k in attrs.get("kind", "").split(",") if k]
        callers = "callers" in attrs
        depth = int(attrs["depth"]) if "depth" in attrs else None
        start, edges = built.select_edges(attrs.get("target"), kinds, callers, depth)
        return mermaid.render(edges, start, callers)
    diags = mermaid.check(_live_docs(built), generate, built.index)
    return diags + [Diagnostic("W009", f"state diagram: {message}", file, line)
                    for file, line, message in problems]


def _related_views(built: Build) -> list[Diagnostic]:
    """W013: marked relationship tables in this repository's live docs that differ from its records."""
    return related.check(_live_docs(built), built.related, edge_inverses(built.index),
                         built.index)


class Checked(NamedTuple):
    diagnostics: list[Diagnostic]
    terms: int
    refs: int
    scanned: int = 0    # Markdown documents in the top-level build's `docs`
    markdown: int = 0   # Markdown files under the root that `ignore` does not exclude


def load_check_results(path: Path, root: Path) -> dict[tuple[str, str], str]:
    """The outcomes in a results file, with those of fresh trial results, for the boxes of a `done=proved` task list."""
    # scenarios loads gherkin (about 80 ms), which most commands do not need
    from .scenarios import load_results
    return with_trials(load_results(path, root), Index(load_config(root))) or {}


def check(root: Path, cfg: Config | None = None,
          configs: dict[Path, Config] | None = None, index: Index | None = None,
          results: Mapping[tuple[str, str], str] | None = None) -> Checked:
    """Every check diagnostic, with the term and reference counts; `index` is a shared index of `root`.
    `results`, the outcomes of a test run, decides the boxes of a `done=proved` task list."""
    result = build(root, cfg=cfg, configs=configs, index=index)
    composition = result.composition()
    diags = [diag for item in composition
             for diag in [*item.diagnostics, *(d for rule in RULES for d in rule(item))]]
    cycles = _include_cycles(result.edges())
    cycles = [diag for item in composition for diag in at(item.config.edges.severity.get("include"),
              [d for d in cycles if d.file in item.docs])]
    diags.extend(_trial_results(result))
    diags.extend(_graph_blocks(result))
    diags.extend(_related_views(result))
    diags.extend(reference_blocks.check(_live_docs(result), result.index))
    diags.extend(check_tables(_live_docs(result), result.index))
    diags.extend(record_maps.check(result))
    diags.extend(authored_mermaid.check(_live_docs(result), result.resolve, result.edges(), result.index))
    diags.extend(tables.check(_live_docs(result), result.resolve, result.glossary, result.edges(),
                                      result.index))
    diags.extend(lists.check(_live_docs(result), result.resolve, result.glossary, result.edges(),
                                     result.index))
    diags.extend(task_lists.check(_live_docs(result), result.resolve, result.glossary, result.index,
                                          results))
    diags.extend(outlines.check(_live_docs(result), result.index))
    diags.extend(table_keys.check(_live_docs(result), result.index))
    diags.extend(repeated_steps.check(_live_docs(result), result.index))
    if result.config.spec_kit:
        diags.extend(spec_kit.check(result.glossary.by_file, result.index))
    existing = {(d.code, d.message, d.file, d.line) for d in diags}
    diags.extend(d for d in cycles if (d.code, d.message, d.file, d.line) not in existing)
    scanned = sum(path.suffix in {".md", ".mdc"} for path in result.docs)
    markdown = len(markdown_files(result.index))
    return Checked(diags, len(result.glossary.terms), len(result.refs), scanned, markdown)
