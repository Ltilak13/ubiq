"""Read complete records from schema-declared collections without interpreting prose."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from .base import Diagnostic, display_path
from .config import Config
from .coverage import _assessed, _integrity
from .dependencies import LOAD_ERRORS, Loads, UnavailableDependency, load_dependency
from .glossary import read_glossary
from .index import Index
from .records import Glossary
from .revision import RevisionError, git
from .schemas import (
    Binding,
    Details,
    Target,
    _pointer,
    assess_schemas,
    binding_diagnostics,
    target_diagnostics,
)

VERSION = 1


@dataclass
class Filters:
    """What a query selects: records by kind, domain, ID and document, and the relationships
    of the one record it names. A relation without a direction follows outgoing ones."""
    kind: str | None = None
    domain: str | None = None
    ident: str | None = None
    document: str | None = None
    direction: str | None = None
    relation: str | None = None

    def __post_init__(self) -> None:
        if self.direction is None and self.relation is not None:
            self.direction = 'outgoing'

    def matches(self, item: dict) -> bool:
        return ((self.kind is None or item['record'].get('kind') == self.kind)
                and (self.domain is None or item['record'].get('domain') == self.domain))


def _repository(root: Path) -> dict:
    try:
        revision = git(root, 'rev-parse', '--verify', 'HEAD').strip()
    except (RevisionError, OSError):
        revision = None
    return {'root': str(root), 'revision': revision, 'state': 'working_tree'}


def unavailable(root: Path, message: str) -> dict:
    """Keep query failures in the same envelope as successful selections."""
    return {'version': VERSION, 'status': 'unavailable', 'complete': False,
            'scope': {'repository': str(root), 'documents': [], 'collections': 0},
            'selection': {'status': 'unresolved'}, 'results': [],
            'diagnostics': [{'code': 'Q001', 'file': 'ubiq.yaml', 'message': message}]}


def _diagnostic(d: Diagnostic, details: Details, binding: Binding, root: Path) -> dict:
    """A schema diagnostic as query output names it: by file and binding, with its details."""
    return {'code': d.code, 'file': display_path(d.file, root), 'binding': binding.index,
            **details, 'message': d.message}


def _conformance(target: Target) -> str:
    shape = any(f.category == 'shape' for f in target.integrity or [])
    return 'invalid' if target.errors or shape else 'valid'


def _assessment(binding: Binding, target: Target, ident: str, file: str) -> dict:
    found = _assessed(target, binding)
    mine = None if found is None else [f for f in found if ident in f.records]
    evidence, _, findings = _integrity([(file, mine)])
    return {'binding': binding.index, 'schema': binding.spec.schema,
            'conformance': _conformance(target),
            'evidence_status': 'fresh' if evidence == 'ok' else evidence,
            'findings': findings}


def _wrap(record: dict, file: str, pointer: str, repository: dict) -> dict:
    return {'identity': {'repository': repository['root'], 'document': file, 'id': record.get('id')},
            'repository': repository, 'metadata': {'file': file, 'pointer': pointer}, 'record': record}


def _annotate(item: dict, bindings: list[tuple[Binding, Target]], owner: str, file: str) -> None:
    checked = [_assessment(b, t, owner, file) for b, t in bindings]
    item['assessments'] = checked
    item['conformance'] = ('invalid' if any(a['conformance'] == 'invalid' for a in checked)
                           else 'valid')
    evidence = {a['evidence_status'] for a, (b, _) in zip(checked, bindings)
                if b.extension is not None}
    item['evidence_status'] = ('not_assessed' if item['conformance'] == 'invalid' else
                               next((s for s in ('not_assessed', 'invalid', 'missing', 'stale')
                                     if s in evidence), 'fresh'))


def _resolve(records: list[dict], complete: bool, filters: Filters) -> tuple[list[dict], dict]:
    ident, document = filters.ident, filters.document
    available = [item for item in records if document is None or item['metadata']['file'] == document]
    selection: dict = {'kind': filters.kind, 'domain': filters.domain, 'id': ident, 'document': document,
                      'status': 'matched'}
    if ident is not None:
        available = [item for item in available if item['identity']['id'] == ident]
        if not available:
            selection['status'] = 'not_found' if complete else 'unresolved'
        elif len(available) > 1:
            selection['status'] = 'ambiguous'
            selection['candidates'] = [{**item['identity'], 'pointer': item['metadata']['pointer']}
                                       for item in available]
            available = []
    return available, selection


def _endpoint(declared_id, candidates: list[dict], owners: set[int],
              record_bindings: dict[tuple[str, str], set[int]]) -> dict:
    endpoint: dict = {'declared_id': declared_id}
    if not isinstance(declared_id, str) or not declared_id.strip():
        return {**endpoint, 'status': 'invalid'}
    candidates = [item for item in candidates if owners & record_bindings[
        (item['metadata']['file'], item['metadata']['pointer'])]]
    if len(candidates) == 1:
        item = candidates[0]
        if owners <= record_bindings[(item['metadata']['file'], item['metadata']['pointer'])]:
            return {**endpoint, 'status': 'resolved', 'identity': item['identity'],
                    'metadata': item['metadata']}
    endpoint['status'] = 'ambiguous' if len(candidates) > 1 else 'missing'
    if candidates:
        endpoint['candidates'] = [{'identity': item['identity'], 'metadata': item['metadata']}
                                  for item in candidates]
    return endpoint


def _follow(seed: dict, filters: Filters, records: dict[tuple[str, str], dict],
            edges: dict[tuple[str, str], dict], record_bindings: dict[tuple[str, str], set[int]],
            edge_bindings: dict[tuple[str, str], set[int]],
            assessments: dict[str, list[tuple[Binding, Target]]]) -> tuple[list[dict], list[dict], list[dict]]:
    relation = filters.relation
    source, neighbor_end = ('to', 'from') if filters.direction == 'incoming' else ('from', 'to')
    file = seed['metadata']['file']
    indexed: dict[str, list[dict]] = {}
    for (document, _), item in sorted(records.items()):
        if document == file:
            indexed.setdefault(item['identity']['id'], []).append(item)
    neighbors: dict[tuple[str, str], dict] = {}
    relationships, diagnostics = [], []
    for key, edge in sorted(edges.items()):
        declaration = edge['record']
        if key[0] != file or declaration.get(source) != seed['identity']['id']:
            continue
        if relation is not None and declaration.get('kind') != relation:
            continue
        endpoints = {}
        for end in ('from', 'to'):
            ident = declaration.get(end)
            candidates = indexed.get(ident, []) if isinstance(ident, str) else []
            endpoints[end] = _endpoint(ident, candidates, edge_bindings[key], record_bindings)
        edge['endpoints'] = endpoints
        owner = declaration.get('from')
        _annotate(edge, assessments[file], owner if isinstance(owner, str) else '', file)
        edge['evidence_scope'] = 'source_record'
        statuses = {endpoint['status'] for endpoint in endpoints.values()}
        edge['resolution'] = next((state for state in ('invalid', 'ambiguous', 'missing')
                                   if state in statuses), 'resolved')
        if edge['conformance'] == 'invalid':
            edge['resolution'] = 'invalid'
        if edge['resolution'] == 'resolved':
            for binding, _ in assessments[file]:
                if binding.index not in edge_bindings[key] or binding.extension is None:
                    continue
                role = (binding.extension['roles'].get(declaration.get('kind'))
                        if isinstance(declaration.get('kind'), str) else None)
                if role is None or any(records[(file, endpoints[end]['metadata']['pointer'])]['record'].get('kind')
                                       not in role[end] for end in ('from', 'to')):
                    edge['resolution'] = 'invalid'
                    break
        endpoint = endpoints[neighbor_end]
        neighbor = (records[(file, endpoint['metadata']['pointer'])]
                    if endpoint['status'] == 'resolved' else None)
        if edge['resolution'] != 'resolved':
            diagnostics.append({'code': 'Q002', 'file': file, 'pointer': key[1],
                                'message': f"relationship {key[1]} has {edge['resolution']} endpoints or types"})
        elif neighbor is not None and not filters.matches(neighbor):
            continue
        relationships.append(edge)
        if neighbor is not None and filters.matches(neighbor):
            neighbors[(file, neighbor['metadata']['pointer'])] = neighbor
    return [item for _, item in sorted(neighbors.items())], relationships, diagnostics


def _answer(records: list[dict], complete: bool, filters: Filters, diagnostics: list[dict],
            traverse: Callable[[dict], tuple], scope: dict, incomplete: str = 'partial') -> dict:
    """Resolve `filters` over `records`, and follow the relationships of the one seed with `traverse`,
    which returns the seed, the records and relationships it reaches, its diagnostics, and whether it is complete."""
    available, selection = _resolve(records, complete, filters)
    results = [item for item in available if filters.matches(item)]
    relationships: list[dict] = []
    if filters.direction is not None:
        selection.update(direction=filters.direction, relation=filters.relation)
        results = []
        if len(available) == 1:
            selection['seed'], results, relationships, found, followed = traverse(available[0])
            diagnostics.extend(found)
            complete = complete and followed
    status = incomplete if not complete else (
        selection['status'] if selection['status'] in ('not_found', 'ambiguous') else 'ok')
    report = {'version': VERSION, 'status': status, 'complete': complete, 'scope': scope,
              'selection': selection, 'results': results, 'diagnostics': diagnostics}
    if filters.direction is not None:
        report['relationships'] = relationships
    return report


@dataclass
class _Collected:
    """What the bindings select: their records and relationships, and how far each reaches."""
    repository: dict
    diagnostics: list[dict] = field(default_factory=list)
    complete: bool = True
    documents: set[str] = field(default_factory=set)
    collections: set[tuple[str, str]] = field(default_factory=set)
    records: dict[tuple[str, str], dict] = field(default_factory=dict)
    edges: dict[tuple[str, str], dict] = field(default_factory=dict)
    record_bindings: dict[tuple[str, str], set[int]] = field(default_factory=dict)
    edge_bindings: dict[tuple[str, str], set[int]] = field(default_factory=dict)
    assessments: dict[str, list[tuple[Binding, Target]]] = field(default_factory=dict)

    def add(self, binding: Binding, cfg: Config, relationships: bool) -> None:
        """Assess every overlapping binding, including ordinary structural schemas.
        A broken schema has unknown scope and therefore cannot yield a complete answer."""
        # E008 and E005 leave every binding's scope unknown. A pattern that matched
        # nothing (E009) leaves out query inputs only when the binding has collections.
        found = [(d, details) for d, details in binding_diagnostics(cfg, binding)
                 if d.code != 'E009' or binding.extension is not None]
        if found:
            self.complete = False
        self.diagnostics += [_diagnostic(d, details, binding, cfg.root) for d, details in found]
        for target in binding.targets:
            file = display_path(target.path, cfg.root)
            self.assessments.setdefault(file, []).append((binding, target))
        if binding.extension is None:
            return
        for target in binding.targets:
            file = display_path(target.path, cfg.root)
            self.documents.add(file)
            if not target.loaded or not isinstance(target.data, dict):
                continue
            for collection in sorted(binding.extension['collections']):
                self.collections.add((file, collection))
                self._wrap_items(target.data.get(collection), collection, file, binding,
                                 self.records, self.record_bindings, needs_id=True)
            if relationships:
                self._wrap_items(target.data.get(binding.extension['relationships']),
                                 binding.extension['relationships'], file, binding,
                                 self.edges, self.edge_bindings, needs_id=False)

    def _wrap_items(self, items, collection: str, file: str, binding: Binding, into: dict,
                    bound: dict, *, needs_id: bool) -> None:
        if not isinstance(items, list):
            return
        for position, item in enumerate(items):
            if not isinstance(item, dict) or needs_id and not isinstance(item.get('id'), str):
                continue
            pointer = _pointer((collection, position))
            into.setdefault((file, pointer), _wrap(item, file, pointer, self.repository))
            bound.setdefault((file, pointer), set()).add(binding.index)


def select(index: Index, glossary: Glossary, filters: Filters | None = None, *,
           bindings: list[Binding] | None = None) -> dict:
    """Select the declarations of the repository of `index`. Integrity diagnostics do not assert
    semantic truth."""
    cfg = index.config
    filters = filters or Filters()
    direction = filters.direction
    if direction not in (None, 'incoming', 'outgoing') or direction is not None and filters.ident is None:
        raise ValueError('relationship queries require an ID and an incoming or outgoing direction')
    if bindings is None:
        bindings = assess_schemas(index, glossary)
    found = _Collected(_repository(cfg.root))
    for binding in bindings:
        found.add(binding, cfg, direction is not None)
    diagnostics, complete, documents, collections = (found.diagnostics, found.complete, found.documents,
                                                     found.collections)
    records, edges, assessments = found.records, found.edges, found.assessments
    record_bindings, edge_bindings = found.record_bindings, found.edge_bindings

    # Non-collection documents are not query inputs. A non-collection schema that
    # also selects a queried document still contributes its conformance result.
    for file in sorted(documents):
        for binding, target in assessments[file]:
            if not target.loaded or _conformance(target) == 'invalid':
                complete = False
            diagnostics += [_diagnostic(d, details, binding, cfg.root)
                            for d, details in target_diagnostics(target)]

    for (file, _), item in sorted(records.items()):
        _annotate(item, assessments[file], item['identity']['id'], file)

    def traverse(seed):
        results, relationships, failures = _follow(seed, filters, records, edges, record_bindings,
                                                   edge_bindings, assessments)
        return ({'identity': seed['identity'], 'metadata': seed['metadata']}, results, relationships,
                failures, not failures)

    report = _answer([item for _, item in sorted(records.items())], complete, filters, diagnostics, traverse,
                     {'repository': str(cfg.root), 'documents': sorted(documents),
                      'collections': len(collections)})
    # Identical overlapping bindings can produce identical findings apart from the
    # binding index. Retain both so each schema assessment stays attributable.
    report['diagnostics'].sort(key=lambda d: json.dumps(d, sort_keys=True))
    return report


@dataclass
class Corpus:
    """One checkout's index, the glossary read through it, and its schema assessment."""
    index: Index
    glossary: Glossary
    bindings: list[Binding]

    @property
    def config(self) -> Config:
        return self.index.config


def _corpora(cfg: Config, requested: str | None) -> tuple[dict[Path, Corpus], list[dict], list[dict]]:
    """Each checkout a query reads by its root, an entry for every checkout, and a Q001 failure for each unread one."""
    accepted: dict[Path, Corpus] = {}
    entries: list[dict] = []
    failures: list[dict] = []
    loads: Loads = {}  # each checkout loads once, however many dependencies name it

    def unavailable(entry: dict, message: str) -> None:
        entry.update(status='unavailable', reason=message)
        failures.append({'code': 'Q001', 'repository': entry['root'], 'file': 'ubiq.yaml',
                         'name': entry['name'], 'message': message})

    declarations = list(cfg.edges.external)
    if requested is not None:
        declarations = [dep for dep in declarations if dep.name == requested]
        if not declarations:
            failures.append({'code': 'Q001', 'repository': str(cfg.root), 'file': 'ubiq.yaml',
                             'message': f'unknown configured repository: {requested}'})
    else:
        entry = {'name': None, 'root': str(cfg.root), 'local': True, 'required': True,
                 'revision': None, 'observed_revision': _repository(cfg.root)['revision'],
                 'status': 'available'}
        entries.append(entry)
        index = Index(cfg)
        try:
            glossary, _ = read_glossary(index)
            bindings = assess_schemas(index, glossary)
        except LOAD_ERRORS as exc:
            loads[cfg.root, None] = exc
            unavailable(entry, str(exc))
        else:
            loads[cfg.root, None] = (index, glossary, bindings)
            accepted[cfg.root] = Corpus(index, glossary, bindings)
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
                    and requested is None):
                entry.update(status='skipped_optional', reason='optional checkout is absent')
                continue
            if not loaded.missing:
                entry['observed_revision'] = _repository(root)['revision']
            unavailable(entry, loaded.reason)
            continue
        entry['observed_revision'] = _repository(root)['revision']
        if loaded.glossary.invalid:
            # A legacy unnamed dependency loads with an invalid glossary; query does not use it.
            unavailable(entry, f'dependency {dependency.name!r}: {loaded.glossary.invalid}')
            continue
        assert loaded.bindings is not None
        accepted[root] = Corpus(loaded.index, loaded.glossary, loaded.bindings)
    entries.sort(key=lambda e: (not e['local'], e['name'] or '', e['root']))
    return accepted, entries, failures


def select_repositories(cfg: Config, filters: Filters, requested_repository: str | None = None) -> dict:
    """Resolve identities over accepted checkouts before filtering or traversal: the configured
    repository named `requested_repository`, or this one and every configured repository."""
    corpora, entries, failures = _corpora(cfg, requested_repository)
    reports = {str(path): select(c.index, c.glossary, bindings=c.bindings)
               for path, c in sorted(corpora.items())}
    diagnostics = list(failures)
    for path, report in reports.items():
        diagnostics.extend({**d, 'repository': path} for d in report['diagnostics'])
    for entry in entries:
        if entry['status'] != 'available':
            continue
        report = reports[entry['root']]
        entry.update(documents=report['scope']['documents'], collections=report['scope']['collections'])
        if not report['complete']:
            entry['status'] = 'partial'
    complete = all(e['status'] in ('available', 'skipped_optional') for e in entries) and not failures

    def traverse(seed):
        path = seed['identity']['repository']
        corpus = corpora[Path(path)]
        traversed = select(corpus.index, corpus.glossary, replace(filters, document=seed['metadata']['file']),
                           bindings=corpus.bindings)
        return (traversed['selection']['seed'], traversed['results'], traversed['relationships'],
                [{**d, 'repository': path} for d in traversed['diagnostics']], traversed['complete'])

    report = _answer([item for report in reports.values() for item in report['results']], complete, filters,
                     diagnostics, traverse,
                     {'repository': str(cfg.root),
                      'mode': 'repository' if requested_repository is not None else 'all_repositories',
                      'requested_repository': requested_repository,
                      'repositories': entries,
                      'documents': sorted(str(Path(path) / file) for path, r in reports.items()
                                          for file in r['scope']['documents']),
                      'collections': sum(r['scope']['collections'] for r in reports.values())},
                     'unavailable' if not reports else 'partial')
    report['diagnostics'] = [value for _, value in sorted({json.dumps(d, sort_keys=True): d
                                                          for d in report['diagnostics']}.items())]
    return report


def exit_code(report: dict) -> int:
    return {'ok': 0, 'partial': 1, 'unavailable': 1, 'not_found': 3, 'ambiguous': 4}[report['status']]


def render(report: dict) -> str:
    """Show complete records and their provenance in readable output."""
    lines = [f"query: {report['status']} ({len(report['results'])} records)"]
    for item in report['results']:
        lines.append(f"\n{item['identity']['id']} — {item['metadata']['file']}#{item['metadata']['pointer']}")
        lines.append(json.dumps(item, indent=2, sort_keys=True, ensure_ascii=False))
    for edge in report.get('relationships', []):
        lines.append(f"\nrelationship {edge['identity']['id']} — "
                     f"{edge['metadata']['file']}#{edge['metadata']['pointer']}")
        lines.append(json.dumps(edge, indent=2, sort_keys=True, ensure_ascii=False))
    if report['selection'].get('candidates'):
        lines.append(json.dumps(report['selection'], indent=2, sort_keys=True, ensure_ascii=False))
    for entry in report['scope'].get('repositories', []):
        label = entry['name'] if entry['name'] is not None else entry['root']
        lines.append(f"repository {label}: {entry['status']}" +
                     (f" ({entry['reason']})" if entry.get('reason') else ''))
    for diagnostic in report['diagnostics']:
        repository = f" [{diagnostic['repository']}]" if 'repository' in diagnostic else ''
        lines.append(f"{diagnostic['code']}{repository} {diagnostic['file']}: {diagnostic['message']}")
    if not report['scope']['collections']:
        lines.append('No schema-declared record collections are available.')
    return '\n'.join(lines)
