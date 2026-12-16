"""ubiq CLI.

`ubiq --help` lists the subcommands, and `ubiq COMMAND --help` their options. The
command reference in docs/guide.md is generated from `parser()` (`ubiq maps`).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, replace
from pathlib import Path

import yaml

from . import (
    __version__,
    codes,
    coverage,
    decisions,
    goal_index,
    mermaid,
    new,
    plan_index,
    query,
    readmes,
    record_maps,
    reference_blocks,
    related,
    review,
    scope_review,
)
from .base import Diagnostic, GherkinMissing, display_path
from .build import (
    Build,
    UnknownEdgeKind,
    build,
    check,
    load_check_results,
)
from .candidates import find_candidates
from .check import render_grouped
from .collisions import cmd_collisions
from .config import Config, InvalidConfig, load_config
from .dependencies import (
    LOAD_ERRORS,
    Loads,
    Snapshots,
    UnavailableDependency,
    load_dependency,
)
from .discovery import discover, init_assets, markdown_files, starter_sources
from .files import ScanTrace, fail, installed
from .globs import GlobError
from .glossary import read_glossary
from .graph import build_edges, owners
from .index import Index
from .interactions import derive, feature_facts
from .kinds import KINDS
from .overlap import find_overlap
from .plan import cmd_plan
from .ready import cmd_next
from .records import ConflictingGlossary, InvalidRecord, normalize
from .revision import Baseline, RevisionError, checkout, resolve_baseline
from .schema_diagram import generated_tables, render_tables
from .schema_diagram import render as render_schema
from .schemas import assess_schemas, edge_inverses
from .state_diagram import Problem, facts
from .state_diagram import render as render_states
from .support_check import load_entries, render_table, rewrite_table
from .symbols import load_symbols
from .sync import SyncError, cmd_sync, unrecorded_pr_diagnostics
from .view_edits import cmd_view_sync
from .workflow_diagram import render as render_workflows
from .writes import Change, OutsideRoot, finish, inside

INIT_CONFIG = """\
# ubiq — a linker for prose. Docs: https://github.com/Ltilak13/ubiq
# Consuming repos keep linker files under .ubiq/ so they don't clutter the tree.
glossary:
  - ".ubiq/glossary/**/*.md"
# Patterns start at the repo root; `**/` also ignores nested copies.
ignore:
  - "**/.git/**"
  - "**/node_modules/**"
  - "**/.venv/**"
id_patterns: []
ref_fields: []
overlays:
  - ".ubiq/overlays/**/*.md"
# catalogs:
#   - file: ".claude-plugin/plugin.json"
#     items: skills
#     term: basename
#     cover:
#       - "skills/engineering/**/SKILL.md"
#   - glob: "skills/*/SKILL.md"   # lists every matched record, so it needs no file or cover
# delimiters:
#   - pattern: "/"
#     only_known: true
#     ns: skill               # namespace of an unqualified /x
#     except: [plugin]
# unlinked_mentions: warn     # W002: a section mentions a term but never links it
# unlinked_except: [pr]       # terms that are ordinary words in this repo
# restated_values: [pct]      # W008: record prose repeats one of these frontmatter values
# references:                 # per-kind overrides: severity error|warn|off, scans
#   id: {severity: warn}      # report unknown ids without failing the check
#   wiki: {scans: [comment]}  # regions: inline_code, address, comment
"""

def _root(args) -> Path:
    return Path(args.root).resolve()


def _assembled(root: Path, as_json: bool) -> tuple[Build, int | None]:
    """The build, and the exit code of reporting its assembly errors (None when there are none)."""
    built = build(root)
    errors = built.assembly_errors()
    return built, (_report(errors, root, as_json) if errors else None)


def cmd_init(args) -> int:
    root = _root(args)
    cfg = root / "ubiq.yaml"
    gdir = root / ".ubiq" / "glossary"
    if cfg.exists() or cfg.is_symlink():
        print(f"{cfg} already exists — not touching it", file=sys.stderr)
        return 1
    try:
        root.mkdir(parents=True, exist_ok=True)
        index = Index(load_config(root))
        report = discover(root, index)
        config = yaml.safe_load(INIT_CONFIG)
        config['docs'], historical = starter_sources(root)
        if historical:
            config['historical'] = historical
        writes = init_assets(root, report, config, index)
        if args.preset == 'spec-kit':
            config['spec_kit'] = True
            config['docs'].append('specs/**/*.md')
        if args.preset == 'agent-config':
            config['agent_imports'] = True
            config['references'] = {'link': {'severity': 'error'}}
            config['docs'] = list(dict.fromkeys([*config['docs'], 'AGENTS.md', 'CLAUDE.md',
                '.claude/**/*.md', '.cursor/rules/**/*.mdc', '.agents/**/*.md', 'skills/**/*.md',
                'memory/**/*.md']))
        for path in writes:
            if path.exists() or path.is_symlink():
                print(f"{path} already exists — not touching it", file=sys.stderr)
                return 1
            if any(parent.is_symlink() for parent in path.parents if parent != root and parent.is_relative_to(root)):
                print(f"{path} has a symlink parent — not touching it", file=sys.stderr)
                return 1
        if gdir.is_symlink() or (root / ".ubiq").is_symlink():
            print("glossary path is a symlink — not touching it", file=sys.stderr)
            return 1
        if args.preset or report['groups'] or report['glossaries']:
            writes[cfg] = yaml.safe_dump(config, sort_keys=False)
        else:
            writes[cfg] = _starter_text({key: config[key] for key in ('docs', 'historical') if key in config})
        for path, content in writes.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        gdir.mkdir(parents=True, exist_ok=True)
    except (OSError, InvalidRecord) as exc:
        print(f"cannot initialize: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {cfg.relative_to(root)} and glossary metadata")
    if report['contexts']:
        print("review .ubiq/discovery.json: directory groups are candidate contexts, not confirmed domain boundaries")
    built = build(root)
    print(_scan_text(sum(path.suffix in {".md", ".mdc"} for path in built.docs),
                     len(markdown_files(root, built.config.ignore, built.index))))
    print(_candidate_summary(built))
    print("next: `ubiq check` — then add one record per term your docs rely on")
    return 0


def _live_candidates(built: Build, min_files: int) -> list[dict]:
    """Candidate terms in the live docs; historical docs keep retired names on purpose."""
    docs = [path for path in built.docs if path not in built.historical]
    return find_candidates(docs, built.glossary, min_files, built.config.candidate_shapes,
                           built.config.candidate_except)


def _candidate_summary(built: Build) -> str:
    """What `init` tells the user about their own files: the candidate terms, or why there are none."""
    found = _live_candidates(built, 2)
    if not found:
        return ("no candidate terms: none of your docs has a hyphenated name in backticks, such as "
                "`line-item`, in two or more files; run `ubiq terms --candidates --min-files 1` to see "
                "names that one file marks")
    names = ", ".join(c["name"] for c in found[:10])
    more = f" and {len(found) - 10} more" if len(found) > 10 else ""
    return f"{len(found)} candidate term{'s' if len(found) != 1 else ''}: {names}{more} (see `ubiq terms --candidates`)"


def _starter_text(sources: dict) -> str:
    """The starter template with its `docs:` and `historical:` entries filled in."""
    head, tail = INIT_CONFIG.split("# Patterns start at the repo root", 1)
    return head + yaml.safe_dump(sources, sort_keys=False) + "# Patterns start at the repo root" + tail


def cmd_discover(args) -> int:
    root = _root(args)
    if not root.is_dir():
        print(f"repository directory does not exist: {root}", file=sys.stderr)
        return 1
    try:
        report = discover(root, Index(load_config(root)))
    except (OSError, InvalidRecord) as exc:
        print(f"cannot discover repository: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for path, families in report['groups'].items():
            print(f"{path}/")
            for family, sources in families.items():
                for source in sources:
                    print(f"  {family}: {source}")
        for schema in report['schemas']:
            field = schema["term_field"] or "review required"
            print(f"schema: {schema['path']} ({schema['storage']}, term_field={field}, ns={schema['ns']})")
        for context in report['contexts']:
            print(f"context candidate: {context['path']} ({context['evidence']})")
        print("Review candidates against domain language and ownership before assigning namespaces.")
    return 0


def _report(diags: list[Diagnostic], root: Path, as_json: bool,
            terms: int = 0, refs: int = 0, group: bool = False) -> int:
    errors = sum(d.is_error for d in diags)
    if as_json:
        print(json.dumps({
            "terms": terms, "refs": refs, "errors": errors,
            "warnings": len(diags) - errors,
            "diagnostics": [d.as_json(root) for d in diags],
        }, indent=2))
    else:
        for line in render_grouped(diags) if group else (d.render() for d in diags):
            print(line)
        print(f"{'FAIL' if errors else 'OK'}: {terms} terms, {refs} refs, "
              f"{errors} errors, {len(diags) - errors} warnings")
    return 1 if errors else 0


def _scan_text(scanned: int, total: int) -> str:
    return f"scanned {scanned} of {total} Markdown files"


def cmd_check(args) -> int:
    root = _root(args)
    try:
        results = load_check_results(Path(args.results), root) if getattr(args, "results", None) else None
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"error: --results not read: {exc}", file=sys.stderr)
        return 2
    result = check(root, results=results)
    if getattr(args, "results", None) or getattr(args, "github", False):
        try:
            result.diagnostics.extend(unrecorded_pr_diagnostics(root, args.results, args.github))
        except (OSError, ValueError, KeyError, TypeError, SyncError) as exc:
            print(f"error: W019 not checked: {exc}", file=sys.stderr)
            return 2
    # JSON stays a single document on stdout, so the scan line goes to stderr there.
    print(_scan_text(result.scanned, result.markdown), file=sys.stderr if args.json else sys.stdout)
    return _report(result.diagnostics, root, args.json, result.terms, result.refs,
                   group=not args.no_group)


def _generated(built: Build, write: bool) -> tuple[list[tuple[Path, Callable[[str], str | None]]], int, bool]:
    """The generated blocks besides the record maps: the decision, plan and goal lists, the support table,
    the reference blocks, and the schema tables. Returns (file, rewrite of its text) for each, the exit
    status of what cannot be generated, and whether anything applies to this repository."""
    cfg, index = built.config, built.index
    live = [p for p in built.docs if p not in built.historical and p.is_relative_to(cfg.root.resolve())]
    found: list[tuple[Path, Callable[[str], str | None]]] = [
        *decisions.generated(index), *plan_index.generated(index), *goal_index.generated(index), *reference_blocks.generated(live, index),
        *generated_tables(live, index), *readmes.generated(cfg, built.glossary, built.historical)]
    status, applies = 0, bool(found)
    if cfg.support is not None:
        applies = True
        entries, problems = load_entries(cfg, cfg.support, index)
        for d in problems:
            print(d.render(), file=sys.stderr)
        if problems:
            status = 1
        elif cfg.support.table is None:
            if not write:  # no file to write, so the preview is the table
                print(render_table(entries))
        else:
            table = cfg.root / cfg.support.table
            found.append((table, lambda text: rewrite_table(text, table, entries)))
    return found, status, applies


def cmd_maps(args) -> int:
    root = _root(args)
    built = build(root)
    # Only configuration errors stop it: a view that cannot be selected reports its own problem.
    if errors := [d for d in built.diagnostics if d.code == "E008"]:
        return _report(errors, root, False)
    if args.release:
        if not built.config.maps:
            print("no `maps:` presets in ubiq.yaml; see docs/spec.md#record-maps", file=sys.stderr)
            return 2
        try:
            print("\n".join(record_maps.releases(built, args.release)))
        except ValueError as exc:  # no tag has that name
            print(f"error: {exc}", file=sys.stderr)
            return 1
        return 0
    texts: dict[Path, tuple[str, str]] = {}  # file -> (its text, the text with every block generated)
    failed = _record_maps(built, root, texts) if built.config.maps else 0
    others, status, applies = _generated(built, args.write)
    if not built.config.maps and not applies:
        print("no `maps:` presets in ubiq.yaml and nothing else to generate: no decision or plan list, "
              "`support:` section, or reference block; see docs/spec.md#record-maps", file=sys.stderr)
        return 2
    failed = max(failed, status)
    for path, rewrite in others:
        try:
            inside(path, root)
            old, current = texts[path] if path in texts else (path.read_text(encoding="utf-8"),) * 2
            new = rewrite(current)
        except OutsideRoot as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        except (OSError, ValueError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            failed = max(failed, 1)
            continue
        if new is None:
            print(f"error: {display_path(path, root)} needs exactly one generated block", file=sys.stderr)
            failed = max(failed, 1)
            continue
        texts[path] = (old, new)
    sys.stdout.flush()
    changes = [Change(path, old, new) for path, (old, new) in sorted(texts.items())]
    try:
        return max(finish(changes, root, args.write), failed)
    except OutsideRoot as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def _record_maps(built: Build, root: Path, texts: dict[Path, tuple[str, str]]) -> int:
    """List each record map that the `maps:` presets select and put its file's rewrite in `texts`;
    1 when a map cannot be generated."""
    found, stray = record_maps.candidates(built)
    failed = bool(stray)
    for path, block, problem in stray:
        print(f"{display_path(path, root)}:{block.line}: {problem}", file=sys.stderr)
    empty: dict[tuple[str, str], list[str]] = {}
    for c in found:
        where = display_path(c.owner.file, root)
        if c.view is None:
            if c.blocks:
                failed = True
                print(f"{where}:{c.blocks[0].line}: {c.problem}; not generated", file=sys.stderr)
            elif c.empty:
                empty.setdefault((c.preset.name, c.owner.qualified), []).append(c.key or "")
            else:
                print(f"{c.preset.name} {c.name}: {c.problem}")
            continue
        if c.missing:
            failed = True
            state = f"missing; add {c.marker}"
        elif not c.blocks:
            state = f"prospective; add {c.marker}"
        else:
            state = "stale" if any(record_maps.stale(c, b) for b in c.blocks) else "current"
        print(f"{c.preset.name} {c.name}: {record_maps.question(c.view, c.preset.question)} -> {where} "
              f"({len(c.view.nodes)} nodes, {len(c.view.edges)} edges, {state})")
    for (preset, owner), keys in empty.items():
        named = f" for {', '.join(keys)}" if any(keys) else ""
        print(f"{preset} {owner}: nothing selected{named}; not generated")
    for path, text in record_maps.rewrite(found).items():
        texts[path] = (path.read_text(encoding="utf-8"), text)
    return int(failed)


def _related(args) -> int:
    """`ubiq graph TARGET --edge EDGE`: the records one edge away, as a flat list."""
    root = _root(args)
    built, failed = _assembled(root, args.json)
    if failed is not None:
        return failed
    try:
        record, found = built.related(args.target, args.edge, args.forward)
    except LookupError as exc:
        return fail(str(exc), args.json)
    label = args.edge if args.forward else related.phrase(args.edge, edge_inverses(built.index))
    if args.json:
        print(json.dumps({"target": record.qualified, "relationship": label,
                          "related": [{"record": (e.target if args.forward else e.source).qualified,
                                       "file": built.composition_path(e.file), "line": e.line}
                                      for e in found]}, indent=2))
    else:
        print(f"{record.qualified} {label}:")
        print("\n".join(related.table(found, root, args.forward)))
    return 0


def cmd_schema_diagram(args) -> int:
    index = Index(load_config(_root(args)))
    print("\n".join(render_tables(index) if args.format == "table" else render_schema(index)))
    return 0


def cmd_workflow_diagram(args) -> int:
    try:
        print("\n".join(render_workflows(Index(load_config(_root(args))))))
    except InvalidConfig as exc:
        return fail(str(exc))
    return 0


def cmd_state_diagram(args) -> int:
    root = _root(args)
    built, failed = _assembled(root, False)
    if failed is not None:
        return failed
    try:
        term = built.resolve(args.target)
        problems = facts(term.file, built.index)[2]
    except Problem as exc:
        problems = [exc]
    except LookupError as exc:
        return fail(str(exc))
    if not problems:
        print("\n".join(render_states(term.file, term.qualified, built.index)))
        return 0
    for problem in problems:
        fail(f"{display_path(problem.file, root)}:{problem.line}: {problem.message}")
    return 1


# The options of the edge graph that `--edge` does not take: (attribute, flag, its default).
EDGE_GRAPH_OPTIONS = (("callers", "--callers", False), ("kind", "--kind", None),
                      ("depth", "--depth", None), ("format", "--format", "text"))


def cmd_graph(args) -> int:
    if args.edge is not None:
        given = [flag for name, flag, default in EDGE_GRAPH_OPTIONS if getattr(args, name) != default]
        problem = (f"{given[0]} cannot be combined with --edge" if given
                   else "--edge needs a TARGET" if args.target is None else None)
        if problem is None:
            return _related(args)
    else:
        problem = "--forward needs --edge" if args.forward else None
    if problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2
    root = _root(args)
    built, failed = _assembled(root, args.json)
    if failed is not None:
        return failed
    try:
        start, shown = built.select_edges(args.target, args.kind, args.callers, args.depth)
    except UnknownEdgeKind as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except LookupError as exc:
        return fail(str(exc), args.json)
    if args.format == "mermaid":
        if args.json:
            print("error: --format mermaid cannot be combined with --json", file=sys.stderr)
            return 2
        print("\n".join(mermaid.render(shown, start, args.callers)))
        return 0
    if args.json:
        print(json.dumps({"target": start.qualified if start else None,
                          "view": "callers" if args.callers else "dependencies",
                          "count": len(shown), "edges": [
            {"kind": e.kind, "source": e.source.qualified, "target": e.target.qualified,
             "file": built.composition_path(e.file), "line": e.line,
             **({"reason": e.reason} if e.reason else {})} for e in shown]}, indent=2))
    else:
        for e in shown:
            reason = f"  shares {e.reason}" if e.reason else ""
            print(f"{e.source.qualified} -{e.kind}-> {e.target.qualified}"
                  f"  {built.composition_path(e.file)}:{e.line}{reason}")
        print(f"{len(shown)} edge{'s' if len(shown) != 1 else ''}")
    return 0


def _side(name: str, built: Build) -> review.Side:
    """One side of a change review: its records, dependency edges, and gaps."""
    root = built.config.root.resolve()
    layout = built.layout
    owner = owners(built.glossary, root, layout.local)
    edges = built.edges()
    composition = built.composition()
    side = review.Side(name, root, {t.qualified: t for item in composition for t in item.glossary.terms},
                       owner, edges, {}, [gap for item in composition for gap in item.layout.unread])
    for item in composition:
        if item.namespace:
            side.locations[item.config.root] = item.namespace
        for dependency in item.config.edges.external:
            if dependency.name:
                key = f"{item.namespace}/{dependency.name}" if item.namespace else dependency.name
                side.dependencies[key] = dependency.revision
    for item in composition:
        for diag in item.assembly_errors():
            side.invalid.setdefault(side.rel(diag.file), diag.message)
    return side


def _baseline_config(base_root: Path, head_root: Path) -> Config:
    """Locate baseline dependency declarations relative to the original checkout.

    Historical review replaces named dependencies with snapshots after this step.
    """
    try:
        cfg = load_config(base_root)
    except (InvalidConfig, ConflictingGlossary) as exc:
        raise RevisionError(f"baseline configuration cannot load: {exc}") from exc
    external = tuple(replace(dep, path=head_root / dep.path.relative_to(base_root))
                     if dep.path.is_relative_to(base_root) else dep for dep in cfg.edges.external)
    return replace(cfg, edges=replace(cfg.edges, external=external))


LOAD_FAILURES = (InvalidConfig, ConflictingGlossary, GlobError)


@contextmanager
def _unbuildable(side: str, verb: str) -> Iterator[None]:
    """Report a configuration or scan failure on one side of a comparison as a RevisionError."""
    try:
        yield
    except LOAD_FAILURES as exc:
        raise RevisionError(f"{side} cannot be {verb}: {exc}") from exc


@dataclass
class _Base:
    baseline: Baseline
    root: Path  # the checkout of the baseline revision
    stack: ExitStack

    def prepared(self, head_root: Path) -> tuple[Config, Snapshots]:
        """The baseline configuration with its named dependencies replaced by snapshots."""
        snapshots = Snapshots(self.stack)
        return snapshots.prepare(_baseline_config(self.root, head_root), head_root), snapshots


@contextmanager
def _baseline(root: Path, rev: str) -> Iterator[_Base]:
    """Resolve the baseline of REV and check it out for the duration of the block."""
    baseline = resolve_baseline(root, rev)
    with ExitStack() as stack:
        yield _Base(baseline, stack.enter_context(checkout(baseline)), stack)


def _feature_impact(args, root: Path) -> int:
    """`ubiq impact --features`: the features a change involves, and what to run."""
    # scenarios loads gherkin (about 80 ms), which most commands do not need
    from . import breakage, feature_impact
    from .scenarios import load_results
    try:
        results = load_results(Path(args.results), root, plan_tags=True) if args.results else None
    except (OSError, ValueError) as exc:
        return fail(f"--results: {exc}", args.json, 2)
    try:
        with _baseline(root, args.since) as base:
            baseline, base_root = base.baseline, base.root
            lines = review.changed_lines(baseline)
            with _unbuildable("baseline", "built"):
                base_config = _baseline_config(base_root, root)
                base_index = Index(base_config)
                base_symbols = load_symbols(base_config, base_index)
                base_contracts = breakage.contracts(base_symbols, base_index)
            with _unbuildable("head", "built"):
                head = build(root)
            facts = feature_facts(head.glossary, head.index)
            symbols = head.symbols()
            interactions = derive(facts, symbols)
            items = feature_impact.involved(
                facts, interactions, symbols, base_symbols, lines.head, lines.baseline,
                lambda p: display_path(p, root), lambda p: display_path(p, base_root), args.depth)
            rel = (lambda p: display_path(p, root))
            clashes = feature_impact.conflicts(items, rel)
            reach = feature_impact.dependents(facts)
            broken = breakage.breaking(base_contracts, breakage.contracts(symbols, head.index), facts, reach)
            failed = breakage.failing(results, facts, symbols, reach, root, rel) if results is not None else []
    except RevisionError as exc:
        return fail(str(exc), args.json, 2)
    if args.json:
        print(json.dumps({"baseline": baseline.as_json(),
                          "features": [item.as_json(rel) for item in items],
                          "conflicts": [c.as_json() for c in clashes],
                          "breaking": [b.as_json() for b in broken],
                          "failing": [f.as_json() for f in failed]}, indent=2))
    elif args.markdown:
        print("\n".join([*feature_impact.markdown(items, args.since, clashes), "",
                         *breakage.markdown(broken, failed)]).rstrip("\n"))
    else:
        print(f"baseline {args.since} ({baseline.commit[:12]})")
        for c in clashes:
            print(f"conflict {c.first} {c.second}  {c.file}:{c.line}")
        for b in broken:
            print(f"breaking {b.feature} {b.symbol} {b.change}{' ' + b.detail if b.detail else ''}"
                  f"  dependents: {', '.join(f for f, _ in b.dependents) or 'none'}")
        for f in failed:
            print(f"failing {f.feature} {f.kind} {f.item}  dependents: {', '.join(d for d, _ in f.dependents) or 'none'}")
        for item in items:
            print(f"{'direct' if item.direct else 'indirect'} {item.record}  {feature_impact.describe(item)}")
        for test in sorted({t for item in items for t in item.tests}):
            print(f"test {test}")
        for case in sorted({(c["file"], c["line"], c["name"]) for item in items for c in item.scenarios}):
            print(f"scenario {case[2]}  {case[0]}:{case[1]}")
        direct = sum(item.direct for item in items)
        print(f"{direct} feature{'s' * (direct != 1)} involved directly, {len(items) - direct} indirectly")
    return 0


def cmd_impact(args) -> int:
    root = _root(args)
    if args.markdown and not (args.features or args.collisions):
        print("error: --markdown needs --features or --collisions", file=sys.stderr)
        return 2
    if (args.repo or args.fetch or args.jobs != 1) and not args.collisions:
        print("error: --repo, --fetch and --jobs need --collisions", file=sys.stderr)
        return 2
    if args.collisions:
        return cmd_collisions(args)
    if args.results and not args.features:
        print("error: --results needs --features", file=sys.stderr)
        return 2
    if args.since is None:
        print("error: --since is required", file=sys.stderr)
        return 2
    if args.features:
        return _feature_impact(args, root)
    try:
        with _baseline(root, args.since) as checked:
            baseline = checked.baseline
            files = review.changed_files(baseline)
            with _unbuildable("baseline", "built"):
                cfg, snapshots = checked.prepared(root)
                base = _side("baseline", build(checked.root, cfg=cfg, configs=snapshots.configs))
                base.unread.extend(snapshots.unread)
            with _unbuildable("head", "built"):
                head = _side("head", build(root))
            changes = review.classify(files, base, head)
            affected = review.affected(changes, base, head, args.depth)
            gaps = review.incomplete(base, head)
    except RevisionError as exc:
        return fail(str(exc), args.json, 2)
    if args.json:
        print(json.dumps({"baseline": baseline.as_json(), "complete": not gaps,
                          "incomplete": gaps,
                          "changed_files": [c.as_json() for c in files],
                          "changed": [c.as_json() for c in changes],
                          "affected": affected}, indent=2))
        return 0
    print(f"baseline {args.since} ({baseline.commit[:12]})")
    for c in changes:
        note = f" (from {c.source})" if c.source else ""
        print(f"{c.change} {c.record}{note}  {', '.join(c.files)}")
    for a in affected:
        chain = " ".join(f"-{e['kind']}-> {e['target']}" for e in a["via"])
        where = ", ".join(f"{e['file']}:{e['line']}" for e in a["via"])
        side = " (baseline)" if a["via"][0]["side"] == "baseline" else ""
        print(f"affected {a['record']} {chain}{side}  {where}")
    for gap in gaps:
        print(f"incomplete ({gap['side']}) {gap['file']}: {gap['reason']}")
    print(f"{len(files)} files, {len(changes)} records changed, {len(affected)} affected"
          + ("" if not gaps else f", INCOMPLETE: {len(gaps)} gap{'s' * (len(gaps) != 1)}"))
    return 0


def _findings(diags: list[Diagnostic], root: Path) -> list[dict]:
    return [coverage.finding(d, root) for d in diags]


def _as_head(findings: list[dict], base_root: Path, baseline: Baseline,
             root: Path, renamed: dict[str, str]) -> list[dict]:
    """Baseline findings named as the head names them. The temporary checkout
    stands for the real repository: its root and top level (reached through
    in-repo links) take the real paths, and renamed files take their head path."""
    tree = str(base_root)[:-len(baseline.prefix) - 1] if baseline.prefix else str(base_root)
    for f in findings:
        for temp, real in ((str(base_root), str(root)), (tree, str(baseline.toplevel))):
            f["message"] = f["message"].replace(temp, real)
            if f["file"].startswith(temp + "/"):
                f["file"] = display_path(Path(real + f["file"][len(temp):]), root)
        f["file"] = renamed.get(f["file"], f["file"])
    return findings


def cmd_compare(args) -> int:
    root = _root(args)
    try:
        with _baseline(root, args.since) as checked:
            baseline, base_root = checked.baseline, checked.root
            renamed = {c.source: c.file for c in review.changed_files(baseline) if c.source}
            with _unbuildable("baseline", "checked"):
                cfg, snapshots = checked.prepared(root)
                if snapshots.unread:
                    raise RevisionError("; ".join(reason for _, reason in snapshots.unread))
                base_diags = check(base_root, cfg, snapshots.configs).diagnostics
            findings = _findings(base_diags, base_root)
            for finding in findings:
                for temporary, original in snapshots.originals.items():
                    finding["file"] = finding["file"].replace(str(temporary), str(original))
                    finding["message"] = finding["message"].replace(str(temporary), str(original))
            base = _as_head(findings, base_root, baseline, root, renamed)
        with _unbuildable("head", "checked"):
            head = _findings(check(root).diagnostics, root)
    except RevisionError as exc:
        result = {"status": "unavailable", "reason": str(exc)}
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"{'**ubiq:** ' if args.markdown else ''}comparison unavailable: {exc}")
        return 2
    new, resolved, unchanged = review.compare_findings(base, head)
    if args.json:
        print(json.dumps({"baseline": baseline.as_json(), "status": "ok",
                          "counts": {"new": len(new), "resolved": len(resolved),
                                     "unchanged": len(unchanged)},
                          "new": new, "resolved": resolved, "unchanged": unchanged}, indent=2))
    else:
        print(review.summary(new, resolved, unchanged, markdown=args.markdown))
    return 1 if any(f["severity"] == "error" for f in new) else 0


def _coverage_baseline(root: Path, rev: str) -> tuple[dict, dict | None]:
    """(baseline summary, baseline report). The report is None when the baseline
    has no coverage section; each side uses its own configuration."""
    with _baseline(root, rev) as base:
        baseline, base_root = base.baseline, base.root
        renamed = {c.source: c.file for c in review.changed_files(baseline) if c.source}
        summary = baseline.as_json()
        cfg = _baseline_config(base_root, root)
        if cfg.coverage is None:
            return {**summary, "status": "unconfigured"}, None
        try:
            built = build(base_root, cfg=replace(cfg, edges=replace(cfg.edges, external=())))
            report = coverage.measure(built.config, built.glossary, git=False, suggest=False, index=built.index)
        except (*LOAD_FAILURES, coverage.MeasurementError) as exc:
            raise RevisionError(f"baseline cannot be measured: {exc}") from exc
        _as_head(report["diagnostics"], base_root, baseline, root, renamed)
        for f in report["files"]:
            f["file"] = renamed.get(f["file"], f["file"])
        for gap in report["incomplete"]:
            gap["file"] = renamed.get(gap["file"], gap["file"])
            gap["reason"] = gap["reason"].replace(str(base_root), str(root))
    return {**summary, "status": report["status"]}, report


def cmd_coverage(args) -> int:
    root = _root(args)
    code = 2
    try:
        cfg = load_config(root)
        if cfg.coverage is None:
            report = coverage.unavailable("coverage is not configured", coverage.GUIDANCE)
        else:
            built = build(root, cfg=replace(cfg, edges=replace(cfg.edges, external=())))
            report = coverage.measure(built.config, built.glossary, index=built.index)
            if args.since:
                summary, base = _coverage_baseline(root, args.since)
                coverage.attach_baseline(report, summary, base)
            code = coverage.evaluate(report, cfg.coverage, args.since)
    except (*LOAD_FAILURES, coverage.MeasurementError) as exc:
        report = coverage.unavailable(f"{exc}")
    except RevisionError as exc:
        report = coverage.unavailable(f"baseline unavailable: {exc}")
    print(json.dumps(report, indent=2) if args.json
          else coverage.render(report, markdown=args.markdown))
    return code


PLAN_OPTIONS = (("next", "--next"), ("used", "--used"), ("features", "--features"))
REPORT_OPTIONS = (("since", "--since"), ("results", "--results"), ("write", "--write"))


def cmd_adoption(args) -> int:
    given = [flag for name, flag in (REPORT_OPTIONS if args.plan else PLAN_OPTIONS) if getattr(args, name)]
    if given:
        need = "cannot be combined with --plan" if args.plan else "needs --plan"
        print(f"error: {given[0]} {need}", file=sys.stderr)
        return 2
    if args.plan:
        return cmd_plan(args)
    # adoption imports scenarios, which loads gherkin (about 80 ms) that other commands need not pay for
    from .adoption import changes, measure, render, replace_block, scope_word
    root = _root(args)
    try:
        cfg = load_config(root)
        built = build(root, cfg=cfg)
        report = measure(built, results=Path(args.results).resolve() if args.results else None)
        if args.since:
            with _baseline(root, args.since) as checked:
                base_cfg, snapshots = checked.prepared(root)
                if snapshots.unread:
                    raise RevisionError("; ".join(reason for _, reason in snapshots.unread))
                base = measure(build(checked.root, cfg=base_cfg, configs=snapshots.configs))
            report["baseline"] = checked.baseline.as_json()
            report["changes"] = changes(base, report)
        readme = cfg.adoption.readme if cfg.adoption else None
        if args.write and not readme:
            raise ValueError("adoption.readme is not configured")
        reporting = args.json or args.since or args.results
        if readme and (args.write or not reporting):
            path = root / readme
            inside(path, root)
            text = path.read_text(encoding="utf-8")
            # A report without results or a baseline is the one the README shows.
            shown = measure(built) if args.results or args.since else report
            status = finish([Change(path, text, replace_block(text, render(shown, root, readme)))],
                            root, args.write)
            if not reporting:
                for error in report["errors"]:
                    print(f"adoption: {error}", file=sys.stderr)
                return 1 if report["errors"] else status
        if args.json:
            print(json.dumps(report, indent=2))
        elif args.since:
            print(f"Changes since {args.since} ({report['baseline']['commit'][:12]}):")
            for item in report["changes"]:
                old = item["before"]
                before_status = old["status"] if old else "new"
                after = item["after"]
                line = (f"- {item['feature']}: {before_status} -> {after['status'] if after else 'removed'}; "
                        f"scope {scope_word(old['scope']) if old else None} -> "
                        f"{scope_word(after['scope']) if after else None}")
                if old and after and old["configured"] != after["configured"]:
                    line += f"; configured {old['configured']} -> {after['configured']}"
                if old and after and sorted(old["warnings"] or {}) != sorted(after["warnings"] or {}):
                    line += f"; warnings {sorted(old['warnings'] or {})} -> {sorted(after['warnings'] or {})}"
                print(line)
            if not report["changes"]:
                print("No adoption changes.")
        else:
            print(render(report, root, cfg.adoption.readme or "README.md" if cfg.adoption else "README.md"))
            if args.results:
                print("\nProof results:")
                for row in report["features"]:
                    print(f"- {row['feature']}: {row['proof']}")
        if not args.json:
            for error in report["errors"]:
                print(f"adoption: {error}", file=sys.stderr)
        return 1 if report["errors"] else 0
    except (*LOAD_FAILURES, ValueError, OSError, RevisionError, coverage.MeasurementError) as exc:
        if args.json:
            print(json.dumps({"status": "unavailable", "reason": str(exc)}))
        else:
            print(f"adoption unavailable: {exc}", file=sys.stderr)
        return 2


def _query_repositories(cfg: Config, args) -> dict:
    accepted: dict[Path, query.Corpus] = {}
    entries: list[dict] = []
    failures: list[dict] = []
    loads: Loads = {}  # each checkout loads once, however many dependencies name it

    def unavailable(entry: dict, message: str) -> None:
        entry.update(status='unavailable', reason=message)
        failures.append({'code': 'Q001', 'repository': entry['root'], 'file': 'ubiq.yaml',
                         'name': entry['name'], 'message': message})

    declarations = list(cfg.edges.external)
    if args.repository is not None:
        declarations = [dep for dep in declarations if dep.name == args.repository]
        if not declarations:
            failures.append({'code': 'Q001', 'repository': str(cfg.root), 'file': 'ubiq.yaml',
                             'message': f'unknown configured repository: {args.repository}'})
    else:
        entry = {'name': None, 'root': str(cfg.root), 'local': True, 'required': True,
                 'revision': None, 'observed_revision': query._repository(cfg.root)['revision'],
                 'status': 'available'}
        entries.append(entry)
        index = Index(cfg)
        try:
            glossary, _ = read_glossary(index)
            bindings = assess_schemas(index, glossary, retain_scan_errors=True)
        except LOAD_ERRORS as exc:
            loads[cfg.root, None] = exc
            unavailable(entry, str(exc))
        else:
            loads[cfg.root, None] = (index, glossary, bindings)
            accepted[cfg.root] = query.Corpus(index, glossary, bindings)
    for dependency in declarations:
        entry = {'name': dependency.name, 'root': str(dependency.path), 'local': False,
                 'required': dependency.required, 'revision': dependency.revision,
                 'observed_revision': None, 'status': 'available'}
        entries.append(entry)
        loaded = load_dependency(dependency, configs={cfg.root: cfg}, assess=True,
                                 loads=loads)
        root = dependency.path.resolve()
        entry['root'] = str(root)
        if isinstance(loaded, UnavailableDependency):
            # Only a genuinely absent optional named checkout can be skipped.
            # Existing files, broken symlinks, and unreadable paths remain failures.
            if (loaded.absent and dependency.name is not None and not dependency.required
                    and args.repository is None):
                entry.update(status='skipped_optional', reason='optional checkout is absent')
                continue
            if not loaded.missing:
                entry['observed_revision'] = query._repository(root)['revision']
            unavailable(entry, loaded.reason)
            continue
        entry['observed_revision'] = query._repository(root)['revision']
        if loaded.glossary.invalid:
            # A legacy unnamed dependency loads with an invalid glossary; query does not use it.
            unavailable(entry, f'dependency {dependency.name!r}: {loaded.glossary.invalid}')
            continue
        assert loaded.bindings is not None
        accepted[root] = query.Corpus(loaded.index, loaded.glossary, loaded.bindings)
    entries.sort(key=lambda e: (not e['local'], e['name'] or '', e['root']))
    return query.select_repositories(cfg.root, accepted, entries, failures,
                                     requested_repository=args.repository, kind=args.kind,
                                     domain=args.domain, ident=args.id, document=args.document,
                                     direction=args.direction, relation=args.relation)


def cmd_query(args) -> int:
    root = _root(args)
    try:
        cfg = load_config(root)
        if args.repository is not None or args.all_repositories:
            report = _query_repositories(cfg, args)
        else:
            index = Index(cfg)
            glossary, _ = read_glossary(index)
            report = query.select(cfg, glossary, kind=args.kind, domain=args.domain,
                                  ident=args.id, document=args.document,
                                  direction=args.direction, relation=args.relation, index=index)
    except (*LOAD_FAILURES, OSError, UnicodeError) as exc:
        report = query.unavailable(root, str(exc))
        if args.repository is not None or args.all_repositories:
            report['scope'].update(mode='repository' if args.repository is not None else 'all_repositories',
                                   requested_repository=args.repository, repositories=[])
            for diagnostic in report['diagnostics']:
                diagnostic['repository'] = str(root)
    if args.direction is not None or args.relation is not None:
        report.setdefault("relationships", [])
    print(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False)
          if args.json else query.render(report))
    return query.exit_code(report)


def _overlap_clusters(built: Build, root: Path, similarity: float, unit: str) -> tuple[list[dict], str | None]:
    """The overlap clusters of the live docs, with each block's file still a path, and the `blocked_by` field."""
    # Tracked records follow ubiq's templates and overlays are linker metadata, so
    # neither is prose that a shared part could replace.
    templated = [*built.config.overlays,
                 *(r.glob for r in (built.config.sync.records if built.config.sync else ()))]
    docs = [path for path in built.docs if path not in built.historical
            and not any(glob.matches(path) for glob in templated)]
    install_files = installed(built.config, built.index)
    edges = build_edges(built.glossary, built.refs, built.config.edges, root, install_files)
    parts = {t.file.resolve() for t in built.glossary.terms
             if t.ns in built.config.edges.include_ns}
    blocked_by = built.config.edges.blocked_by
    found = find_overlap(docs, owners(built.glossary, root, install_files), edges,
                         similarity, unit, parts=parts, blocked_by=blocked_by,
                         index=built.index)
    return found, blocked_by


def cmd_overlap(args) -> int:
    root = _root(args)
    built, failed = _assembled(root, args.json)
    if failed is not None:
        return failed
    found, blocked_by = _overlap_clusters(built, root, args.min_similarity, args.unit)
    for c in found:
        for b in c["blocks"]:
            b["file"] = display_path(b["file"], root)
    if args.json:
        print(json.dumps({"unit": args.unit, "min_similarity": args.min_similarity,
                          "count": len(found), "clusters": found}, indent=2))
    else:
        for c in found:
            note = " (restates an included part)" if c["restates_include"] else ""
            for r in c["restates_composite"]:
                why = f", but it sets {blocked_by}: true (W003)" if r["blocked"] else ""
                note += f" ({', '.join(r['records'])} could invoke {r['composite']}{why})"
            print(f"== {len(c['records'])} records: {', '.join(c['records'])}{note}")
            for b in c["blocks"]:
                print(f"   {b['file']}:{b['line']}  {b['text'][:120]}")
        print(f"{len(found)} cluster{'s' if len(found) != 1 else ''}")
    return 0


def cmd_explain(args) -> int:
    root = _root(args)
    trace = ScanTrace(root)
    built = build(root, trace)
    diags = built.assembly_errors()
    result = trace.result()
    result["diagnostics"] = [d.as_json(root) for d in diags]
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for item in result["files"]:
            state = "included" if item["included"] else "ignored"
            if item["historical"]:
                state += ", historical"
            print(f"{item['file']}: {state}")
            for reason in item["reasons"]:
                detail = reason.get("pattern") or reason.get("from") or ""
                ignored = f" (ignored by {reason['ignored_by']})" if "ignored_by" in reason else ""
                print(f"  {reason['kind']}: {detail}{ignored}")
        for item in result["unmatched"]:
            print(f"unmatched {item['kind']}: {item['pattern']}")
        for diag in diags:
            print(diag.render())
    return int(any(d.is_error for d in diags))


# The options that belong to one mode of `ubiq terms`: (attribute, flag, the modes that take it).
TERMS_OPTIONS = (("json", "--json", ("refs", "candidates")), ("kind", "--kind", ("refs",)),
                 ("min_files", "--min-files", ("candidates",)), ("scope", "--scope", ("candidates",)),
                 ("format", "--format", ("list",)),
                 ("ns", "--ns", ("list",)))


def cmd_terms(args) -> int:
    if args.refs is not None and args.candidates:
        print("error: --refs cannot be combined with --candidates", file=sys.stderr)
        return 2
    mode = "refs" if args.refs is not None else "candidates" if args.candidates else "list"
    for name, flag, modes in TERMS_OPTIONS:
        if mode not in modes and getattr(args, name) not in (None, False):
            needs = " or ".join(f"--{m}" for m in modes if m != "list") or "the glossary list"
            print(f"error: {flag} needs {needs}", file=sys.stderr)
            return 2
    if mode == "refs":
        return cmd_refs(argparse.Namespace(**{**vars(args), "term": args.refs}))
    if mode == "candidates":
        args.min_files = 2 if args.min_files is None else args.min_files
        return cmd_candidates(args)
    args.format = args.format or "list"
    root = _root(args)
    built, failed = _assembled(root, False)
    if failed is not None:
        return failed
    glossary = built.glossary
    terms = glossary.terms
    if args.ns:
        terms = [t for t in terms if t.ns == normalize(args.ns)]
    terms = sorted(terms, key=lambda t: t.qualified)
    if args.format == "context":
        print("## Language\n")
        for t in terms:
            label = t.qualified if len(glossary.resolve(t.term)) > 1 else t.term
            print(f"**[[{label}]]**:")
            para = (t.definition.split("\n\n")[0] if t.definition else "").strip()
            print(para or "_No definition._")
            print()
        return 0
    for t in terms:
        id_ = f" [{t.id}]" if t.id else ""
        aliases = f" (aliases: {', '.join(t.aliases)})" if t.aliases else ""
        print(f"{t.qualified}{id_}{aliases} — {t.file}")
    return 0


def cmd_refs(args) -> int:
    root = _root(args)
    built, failed = _assembled(root, args.json)
    if failed is not None:
        return failed
    glossary = built.glossary
    wanted = glossary.resolve(args.term) or glossary.by_id.get(args.term, [])
    wanted_ids = {id(term) for term in wanted}
    # `--kind explicit` selects wiki-links and delimiters; `--kind wiki` one of them.
    hits = sorted(
        (ref for item in built.composition() for ref in item.refs
         if (not args.kind or ref.kind in args.kind or ref.policy.name in args.kind)
         and any(id(term) in wanted_ids for term in ref.resolve(item.glossary))),
        key=lambda ref: (str(ref.file), ref.line))
    if args.json:
        result = {
            "query": args.term,
            "definitions": [
                {"term": term.term, "namespace": term.ns, "qualified": term.qualified,
                 "id": term.id, "aliases": term.aliases,
                 "file": display_path(term.file, root)}
                for term in sorted(wanted, key=lambda term: (term.qualified, str(term.file)))],
            "references": [
                {"kind": ref.kind, "policy": ref.policy.name,
                 "file": built.composition_path(ref.file),
                 "line": ref.line, "raw": ref.raw, "target": ref.target,
                 "destination": display_path(ref.destination, root) if ref.destination else None,
                 "historical": ref.historical} for ref in hits],
            "count": len(hits),
        }
        if not wanted:
            result["error"] = f"no record defines '{args.term}'"
        print(json.dumps(result, indent=2))
    elif not wanted:
        print(f"no record defines '{args.term}'", file=sys.stderr)
    else:
        for term in wanted:
            print(f"defined: {term.qualified} — {term.file}")
        for ref in hits:
            print(f"{ref.file}:{ref.line}: {ref.kind} '{ref.raw}'")
        print(f"{len(hits)} references")
    return 0 if wanted else 1


def _print_scope_review(built: Build, root: Path, found: list[dict], args) -> int:
    """`terms --candidates --scope`: each candidate with its owners, similar terms, and overlapping text."""
    clusters, _ = _overlap_clusters(built, root, 0.5, "paragraph")
    for cluster in clusters:
        for block in cluster["blocks"]:
            block["file"] = display_path(block["file"], root)
    owner = owners(built.glossary, root, installed(built.config, built.index))
    report = scope_review.review(found, built.glossary, clusters, owner, lambda path: display_path(path, root))
    if args.json:
        print(json.dumps({"min_files": args.min_files, "count": len(report), "candidates": report}, indent=2))
    else:
        print("\n".join(scope_review.render(report)))
    return 0


def cmd_candidates(args) -> int:
    root = _root(args)
    built, failed = _assembled(root, args.json)
    if failed is not None:
        return failed
    found = _live_candidates(built, args.min_files)
    if args.scope:
        return _print_scope_review(built, root, found, args)
    if args.json:
        print(json.dumps({"min_files": args.min_files, "count": len(found), "candidates": [
            {"name": c["name"], "files": c["files"], "occurrences": c["occurrences"],
             "locations": [{"file": display_path(path, root), "line": line}
                           for path, line in c["locations"]]}
            for c in found]}, indent=2))
    else:
        for c in found:
            where = ", ".join(f"{display_path(path, root)}:{line}"
                              for path, line in c["locations"])
            files = f"{c['files']} file{'s' if c['files'] != 1 else ''}"
            uses = f"{c['occurrences']} use{'s' if c['occurrences'] != 1 else ''}"
            print(f"{c['name']} — {files}, {uses}: {where}")
        print(f"{len(found)} candidate{'s' if len(found) != 1 else ''}")
    return 0


def cmd_new(args) -> int:
    root = _root(args)
    path = (root / args.path).resolve()
    try:
        todo = new.write(Index(load_config(root)), path)
    except (new.NewError, ValueError) as exc:
        print(f"ubiq new: {exc}", file=sys.stderr)
        return 1
    print(f"created {path.relative_to(root).as_posix()}")
    for item in todo:
        print(f"  fill in {item}")
    return 0


def _positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("expected 1 or more")
    return number


def _fraction(value: str) -> float:
    number = float(value)
    if not 0 < number <= 1:
        raise argparse.ArgumentTypeError("expected a number in (0, 1]")
    return number


JSON_HELP = "print JSON instead of text"


# `ubiq --help` lists the commands under these headings; a test requires each command in one group.
COMMAND_GROUPS: dict[str, tuple[str, ...]] = {
    "Check a repository": ("init", "discover", "check", "terms", "explain", "new", "coverage", "overlap"),
    "Explore records": ("query", "graph", "impact", "compare", "maps", "diagram"),
    "Adopt ubiq": ("adoption",),
    "Track work on GitHub": ("sync", "next"),
}


# Decision 0024: a removed name stays for one minor release, then goes. `--help` does not list it,
# and it runs nothing: it prints the command that replaced it and exits 2, whatever its options.
REMOVED: dict[str, str] = {
    "refs": "terms --refs TERM",
    "candidates": "terms --candidates",
    "related": "graph TARGET --edge EDGE",
    "plan": "adoption --plan",
    "decisions": "maps",
    "plans": "maps",
    "support": "maps",
    "reference": "maps",
    "state-diagram": "diagram state TARGET",
    "schema-diagram": "diagram schema",
}


def _removed(name: str) -> int:
    print(f"error: `ubiq {name}` was removed; run `ubiq {REMOVED[name]}` with the same options",
          file=sys.stderr)
    return 2


class _GroupedHelp(argparse.HelpFormatter):
    """Print the subcommands under COMMAND_GROUPS headings instead of one flat list."""

    def _format_action(self, action: argparse.Action) -> str:
        if not isinstance(action, argparse._SubParsersAction):
            return super()._format_action(action)
        helps = {choice.dest: choice for choice in action._choices_actions}
        parts = []
        for heading, names in COMMAND_GROUPS.items():
            parts.append(f"{heading}:\n")
            for name in names:
                parts.append(super()._format_action(helps[name]))
            parts.append("\n")
        return "".join(parts)


def parser() -> argparse.ArgumentParser:
    """The `ubiq` command line: one subcommand for each `cmd_` function."""
    p = argparse.ArgumentParser(prog="ubiq", description="A linker for prose.", formatter_class=_GroupedHelp)
    p.add_argument("--version", action="version", version=f"ubiq {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True, metavar="command")
    root_option = argparse.ArgumentParser(add_help=False)
    root_option.add_argument("--root", default=".", help="the repository directory (default: .)")
    json_option = argparse.ArgumentParser(add_help=False)
    json_option.add_argument("--json", action="store_true", help=JSON_HELP)

    i = sub.add_parser("init", help="infer asset schemas and scaffold grouped glossary metadata", parents=[root_option])
    i.add_argument("--preset", choices=["agent-config", "spec-kit"], default=None)
    i.set_defaults(fn=cmd_init)

    d = sub.add_parser("discover", help="group assets and propose contexts from repository structure", parents=[root_option, json_option])
    d.set_defaults(fn=cmd_discover)

    c = sub.add_parser("check", help="lint the vocabulary", parents=[root_option, json_option],
                       formatter_class=argparse.RawDescriptionHelpFormatter,
                       epilog="\n".join(["diagnostics:", *codes.help_lines()]))
    c.add_argument("--no-group", action="store_true",
                   help="print each diagnostic on its own line instead of folding repeats")
    c.add_argument("--results", metavar="FILE",
                   help="outcomes from `pytest -p ubiq.pytest_plugin --ubiq-results FILE`: W019 reports each plan "
                        "step they prove that names no pr, and W026 checks the boxes of `done=proved` task lists")
    c.add_argument("--github", action="store_true",
                   help="read the issues of plan steps without a pr (GITHUB_TOKEN, sync.repo): W019 reports each "
                        "step whose issue is closed")
    c.set_defaults(fn=cmd_check)

    t = sub.add_parser("terms", help="list the glossary, every use of a term (--refs), or names marked as "
                                     "vocabulary with no record (--candidates)", parents=[root_option, json_option])
    t.add_argument("--format", choices=["list", "context"], default=None, help="the glossary list's format (default: list)")
    t.add_argument("--ns", default=None, help="restrict the glossary list to one namespace")
    t.add_argument("--refs", metavar="TERM", help="find every use of TERM")
    t.add_argument("--kind", action="append", choices=KINDS,
                   help="with --refs, include this reference kind (repeat to select several)")
    t.add_argument("--candidates", action="store_true",
                   help="list names marked as vocabulary across docs with no record")
    t.add_argument("--min-files", type=_positive, default=None,
                   help="with --candidates, report names used in at least this many docs (default 2)")
    t.add_argument("--scope", action="store_true",
                   help="with --candidates, add each name's owners, similar terms, and overlapping text")
    t.set_defaults(fn=cmd_terms)

    e = sub.add_parser("explain", help="explain discovered files and their inclusion rules", parents=[root_option, json_option])
    e.set_defaults(fn=cmd_explain)

    dg = sub.add_parser("diagram", help="print a Mermaid diagram: one record's states, the bound schemas, or the workflows")
    diagrams = dg.add_subparsers(dest="view", required=True, metavar="view")
    st = diagrams.add_parser("state", help="print a Mermaid state diagram of one record's states and transitions",
                             parents=[root_option])
    st.add_argument("target", help="the record whose frontmatter declares states and transitions")
    st.set_defaults(fn=cmd_state_diagram)
    sd = diagrams.add_parser("schema", help="print a Mermaid class diagram of the bound schemas", parents=[root_option])
    sd.add_argument("--format", choices=["mermaid", "table"], default="mermaid",
                    help="table prints one Markdown table of fields per bound schema")
    sd.set_defaults(fn=cmd_schema_diagram)
    wd = diagrams.add_parser("workflows", help="print a Mermaid flowchart of the features, workflow files, and records "
                                               "in the path catalog", parents=[root_option])
    wd.set_defaults(fn=cmd_workflow_diagram)

    g = sub.add_parser("graph", help="show composition edges: invoke, include, route, and reference, "
                                     "derived feature interactions with --kind interacts, "
                                     "or with --edge the records one edge away", parents=[root_option, json_option])
    g.add_argument("target", nargs="?", help="start from this record (default: all edges)")
    g.add_argument("--callers", action="store_true", help="follow incoming edges")
    g.add_argument("--kind", action="append", metavar="KIND",
                   help="include this edge kind, a ref_fields field, an x-ubiq-ref edge name, "
                        "or interacts for derived feature interactions (repeat to select several)")
    g.add_argument("--depth", type=_positive, default=None,
                   help="stop after this many hops from the target (default: no limit)")
    g.add_argument("--format", choices=["text", "mermaid"], default="text",
                   help="mermaid prints a flowchart for `<!-- ubiq:graph -->` blocks")
    g.add_argument("--edge", metavar="EDGE",
                   help="list the records that declare this x-ubiq-ref edge to TARGET, one per line")
    g.add_argument("--forward", action="store_true",
                   help="with --edge, list what TARGET declares, not what declares it")
    g.set_defaults(fn=cmd_graph)

    ad = sub.add_parser("adoption", help="derive a feature adoption scorecard, or with --plan list ubiq's "
                                         "features in adoption order", parents=[root_option, json_option])
    ad.add_argument("--plan", action="store_true",
                    help="list ubiq's features in adoption order, or with --next the next ones to adopt")
    ad.add_argument("--next", action="store_true",
                    help="with --plan, only features not yet used whose requirements are met")
    ad.add_argument("--used", action="append", metavar="FEATURE",
                    help="with --plan, count this feature as used (repeat); ubiq.yaml is read as well")
    ad.add_argument("--features", metavar="DIR", help="with --plan, feature records (default: ubiq's own)")
    ad.add_argument("--since", metavar="REV")
    ad.add_argument("--results", metavar="FILE")
    ad.add_argument("--write", action="store_true",
                    help="rewrite the block in adoption.readme (default: print the diff it would make)")
    ad.set_defaults(fn=cmd_adoption)

    sy = sub.add_parser("sync", help="carry edited views back to frontmatter, or mirror records to a tracker", parents=[root_option])
    sy.add_argument("--write", action="store_true",
                    help="write the adopted frontmatter and the regenerated views (default: print the diff)")
    sy.set_defaults(fn=cmd_view_sync)
    targets = sy.add_subparsers(dest="target")
    gh = targets.add_parser("github", help="mirror records to GitHub issues, or check that they match")
    gh.add_argument("--root", default=argparse.SUPPRESS)
    mode = gh.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="print the plan as JSON (default)")
    mode.add_argument("--apply", action="store_true", help="perform the plan (needs GITHUB_TOKEN)")
    mode.add_argument("--check", action="store_true",
                      help="exit 1 when GitHub differs from the records; skips without GITHUB_TOKEN")
    mode.add_argument("--record-prs", action="store_true",
                      help="write `pr:` into each plan step that landed (proved, or its issue closed) with no pr, "
                           "from the merged pull requests that cover it, and the status the proof decides: `done` for an "
                           "active plan whose every step is proved, `shipped` for a planned feature whose proof "
                           "passed; edits the plan and feature files, never GitHub")
    gh.add_argument("--ref", metavar="REV",
                    help="read the records and ubiq.yaml as they are at REV (a pull request's base)")
    gh.add_argument("--ignore-derived", action="store_true",
                    help="with --check, do not count what waits only for the next sync of main: "
                         "the derived `status: in review`/`status: in progress` labels and "
                         "\"met at\" comments owed to issues closed by keyword")
    gh.add_argument("--baseline", metavar="FILE",
                    help="with --check, the output of the base revision's --check: exit 1 only for new "
                         "differences that --apply cannot fix")
    gh.add_argument("--repo", metavar="OWNER/NAME",
                    help="issue repository (default: sync.repo, then $GITHUB_REPOSITORY)")
    gh.add_argument("--results", metavar="FILE",
                    help="scenario outcomes from `pytest -p ubiq.pytest_plugin --ubiq-results FILE`; a criterion with "
                         "`scenario: true` is met when its tagged scenarios passed")
    gh.set_defaults(fn=cmd_sync)

    nx = sub.add_parser("next", help="report the plan steps that can start, unverified without pull requests; never fails", parents=[root_option, json_option])
    nx.add_argument("--repo", metavar="OWNER/NAME",
                    help="repository whose open pull requests cover steps (default: sync.repo, then $GITHUB_REPOSITORY)")
    nx.add_argument("--results", metavar="FILE",
                    help="outcomes from `pytest -p ubiq.pytest_plugin --ubiq-results FILE`; without it a step "
                         "that declares tests or scenarios is undecided")
    nx.set_defaults(fn=cmd_next)



    im = sub.add_parser("impact", help="records a change touches and the callers it affects", parents=[root_option, json_option])
    im.add_argument("--since", metavar="REV",
                    help="baseline: the merge base of REV and HEAD (required unless --collisions)")
    im.add_argument("--depth", type=_positive, default=None,
                    help="stop after this many caller hops, or feature hops with --features (default: no limit)")
    im.add_argument("--features", action="store_true",
                    help="report the features the change involves, directly and through requires and "
                         "interactions, with the tests and scenarios to run")
    im.add_argument("--markdown", action="store_true",
                    help="with --features or --collisions, print a Markdown section for a CI step summary")
    im.add_argument("--results", metavar="FILE",
                    help="with --features, outcomes from `pytest -p ubiq.pytest_plugin --ubiq-results FILE`; "
                         "the failing scenarios and cited tests are reported under their features")
    im.add_argument("--collisions", action="store_true",
                    help="instead of a change, report the open pull requests that touch the same feature, symbol, "
                         "or diagnostic code; reads GitHub, never fails")
    im.add_argument("--repo", metavar="OWNER/NAME",
                    help="with --collisions, the repository whose open pull requests are compared "
                         "(default: sync.repo, then $GITHUB_REPOSITORY)")
    im.add_argument("--fetch", action="store_true",
                    help="with --collisions, first fetch from origin the commits of the open pull requests "
                         "that the repository lacks")
    im.add_argument("--jobs", type=int, default=1, metavar="N",
                    help="with --collisions, compare the pull requests of N merge bases at once (default: 1)")
    im.set_defaults(fn=cmd_impact)

    cp = sub.add_parser("compare", help="new, resolved, and unchanged findings since a baseline", parents=[root_option])
    cp.add_argument("--since", required=True, metavar="REV",
                    help="baseline: the merge base of REV and HEAD")
    out = cp.add_mutually_exclusive_group()
    out.add_argument("--json", action="store_true", help=JSON_HELP)
    out.add_argument("--markdown", action="store_true", help="a PR-ready summary")
    cp.set_defaults(fn=cmd_compare)

    mp = sub.add_parser("maps", help="preview or write the generated blocks: the record maps that the maps: presets "
                                     "select, the decision, plan and goal lists, the support table, and the "
                                     "reference blocks", parents=[root_option])
    mp.add_argument("--write", action="store_true",
                    help="rewrite the stale generated blocks (default: print the diff it would make)")
    mp.add_argument("--release", metavar="TAG",
                    help="list each plan step with a pr and whether TAG contains its merge")
    mp.set_defaults(fn=cmd_maps)


    cv = sub.add_parser("coverage", help="how much selected repository content has typed metadata", parents=[root_option])
    cv.add_argument("--since", metavar="REV", default=None,
                    help="compare with the merge base of REV and HEAD")
    cv_out = cv.add_mutually_exclusive_group()
    cv_out.add_argument("--json", action="store_true", help=JSON_HELP)
    cv_out.add_argument("--markdown", action="store_true", help="a PR-ready summary")
    cv.set_defaults(fn=cmd_coverage)

    q = sub.add_parser("query", help="select complete records from declared metadata collections", parents=[root_option, json_option])
    repositories = q.add_mutually_exclusive_group()
    repositories.add_argument("--repository", help="select a configured dependency by its declared name")
    repositories.add_argument("--all-repositories", action="store_true",
                              help="select local records and available direct dependencies")
    q.add_argument("--kind", help="match the exact declared record kind")
    q.add_argument("--domain", help="match the exact declared domain")
    q.add_argument("--id", help="resolve an exact record identity before applying other filters")
    q.add_argument("--document", help="match the exact repository-relative metadata document")
    direction = q.add_mutually_exclusive_group()
    direction.add_argument("--incoming", dest="direction", action="store_const", const="incoming",
                           help="return records with declared edges to the selected ID")
    direction.add_argument("--outgoing", dest="direction", action="store_const", const="outgoing",
                           help="return records with declared edges from the selected ID")
    q.add_argument("--relation", help="match an exact edge kind (default direction: outgoing)")
    q.set_defaults(fn=cmd_query)

    o = sub.add_parser("overlap", help="list near-duplicate prose shared across records", parents=[root_option, json_option])
    o.add_argument("--unit", choices=["paragraph", "line"], default="paragraph",
                   help="compare paragraphs, or single lines for one-sentence-per-line prose")
    o.add_argument("--min-similarity", type=_fraction, default=0.5,
                   help="word-shingle Jaccard similarity to join a cluster (default 0.5)")
    o.set_defaults(fn=cmd_overlap)

    n = sub.add_parser("new", help="write a stub record from the schema bound to a path", parents=[root_option])
    n.add_argument("path", help="where the record goes, relative to --root")
    n.set_defaults(fn=cmd_new)


    return p


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in REMOVED:
        return _removed(argv[0])
    p = parser()
    args = p.parse_args(argv)
    if args.cmd == "query" and (args.direction is not None or args.relation is not None) and args.id is None:
        p.error("relationship queries require --id")
    if args.cmd == "sync" and getattr(args, "target", None) == "github" and args.write:
        p.error("--write does not apply to `sync github`")
    try:
        return args.fn(args)
    except GlobError as exc:
        root = _root(args)
        return _report([Diagnostic("E005", f"cannot scan directory: {exc}",
                                   Path(exc.filename) if exc.filename else root)],
                       root, getattr(args, "json", False))
    except GherkinMissing as exc:
        root = _root(args)
        return _report([Diagnostic("E016", str(exc), root)], root, getattr(args, "json", False))
    except (InvalidConfig, ConflictingGlossary) as exc:
        root = _root(args)
        return _report([Diagnostic("E008", str(exc), root / "ubiq.yaml")],
                       root, getattr(args, "json", False))


if __name__ == "__main__":
    sys.exit(main())
