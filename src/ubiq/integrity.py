"""Check schema-declared record graphs, source coverage, and evidence snapshots."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from jsonschema import Draft202012Validator

from .base import LoadError
from .globs import Glob
from .records import Glossary

_TEXT = {'type': 'string', 'minLength': 1, 'pattern': r'\S'}
_TEXTS = {'type': 'array', 'items': _TEXT, 'minItems': 1, 'uniqueItems': True}


def _object(properties, required=None):
    return {'type': 'object', 'properties': properties,
            'required': list(properties) if required is None else required,
            'additionalProperties': False}


_SPEC = _object({
    'collections': {'type': 'object', 'minProperties': 1, 'propertyNames': _TEXT,
                    'additionalProperties': _TEXT},
    'domains': _TEXT, 'relationships': _TEXT, 'interactions': _TEXT,
    'roles': {'type': 'object', 'propertyNames': _TEXT,
              'additionalProperties': _object({'from': _TEXTS, 'to': _TEXTS})},
    'references': {'type': 'array', 'uniqueItems': True, 'items': _object({
        'kind': _TEXT, 'field': _TEXT, 'target_kind': _TEXT, 'relationship': _TEXT})},
    'coverage': _object({'glossary': {'const': True}, 'exclude': {
        'type': 'array', 'uniqueItems': True,
        'items': {'oneOf': [_object({'source': _TEXT, 'reason': _TEXT}),
                            _object({'glob': _TEXT, 'reason': _TEXT})]}}}),
    'evidence': {'const': True},
})
_EVIDENCE = _object({'path': _TEXT, 'sha256': {'type': 'string', 'pattern': '^[a-f0-9]{64}$'},
                     'anchor': _TEXT})


def anchored_paragraph(text: str, anchor: str) -> str | None:
    """The paragraph of `text` that holds the first occurrence of `anchor`, or None when none does.

    A paragraph is a run of lines that are not blank, so in a file with no blank lines it is
    the whole file. An anchor that spans lines takes every paragraph it touches. Lines are
    joined with `\\n`, so line endings do not change the paragraph.
    """
    at = text.find(anchor)
    if at < 0:
        return None
    lines = text.splitlines()
    first = text.count("\n", 0, at)
    last = first + anchor.count("\n")
    while first > 0 and lines[first - 1].strip():
        first -= 1
    while last + 1 < len(lines) and lines[last + 1].strip():
        last += 1
    return "\n".join(lines[first:last + 1])


def evidence_digest(text: str, anchor: str) -> str | None:
    """The `sha256` an evidence snapshot records: the SHA-256 of its anchored paragraph, as UTF-8."""
    paragraph = anchored_paragraph(text, anchor)
    return None if paragraph is None else hashlib.sha256(paragraph.encode("utf-8")).hexdigest()


def validate_spec(spec) -> None:
    """Reject malformed or contradictory x-ubiq graph declarations."""
    errors = list(Draft202012Validator(_SPEC).iter_errors(spec))
    if errors:
        raise ValueError(f"x-ubiq: {errors[0].message}")
    selectors = [*spec['collections'], spec['domains'], spec['relationships'], spec['interactions']]
    if len(set(selectors)) != len(selectors):
        raise ValueError('x-ubiq: collection selectors must be distinct')
    kinds = set(spec['collections'].values())
    for role in spec['roles'].values():
        if not {*role['from'], *role['to']} <= kinds:
            raise ValueError('x-ubiq.roles: all endpoint kinds must have a collection')
    for ref in spec['references']:
        role = spec['roles'].get(ref['relationship'])
        if role is None or ref['kind'] not in role['from'] or ref['target_kind'] not in role['to']:
            raise ValueError('x-ubiq.references: reference types must match the declared relationship role')
    exclusions = [item.get('source', item.get('glob')) for item in spec['coverage']['exclude']]
    if len(set(exclusions)) != len(exclusions):
        raise ValueError('x-ubiq.coverage: duplicate exclusion source')
    for source in exclusions:
        if Path(source).is_absolute() or '..' in Path(source).parts:
            raise ValueError('x-ubiq.coverage: exclusion paths must be repository-relative')


def _shape(spec):
    """Require graph fields even when the caller's JSON Schema omits them."""
    def records(properties):
        item = _object(properties)
        item['additionalProperties'] = True
        return {'type': 'array', 'items': item}
    evidence = {'type': 'array', 'items': _EVIDENCE, 'minItems': 1}
    properties = {name: records({'id': _TEXT, 'kind': {'const': kind}, 'domain': _TEXT,
                                 'source': _TEXT, 'evidence': evidence})
                  for name, kind in spec['collections'].items()}
    properties[spec['domains']] = {**records({'id': _TEXT, 'evidence': evidence}), 'minItems': 1}
    properties[spec['relationships']] = records({'id': _TEXT, 'from': _TEXT, 'to': _TEXT,
                                                  'kind': _TEXT, 'evidence': _EVIDENCE})
    properties[spec['interactions']] = records({'from': _TEXT, 'to': _TEXT, 'via': _TEXTS})
    return {**_object(properties), 'additionalProperties': True}


@dataclass(frozen=True)
class Finding:
    """One E010 failure, categorized so callers never parse its message.

    category: shape, graph, source, relationship, evidence, or coverage.
    kind: what failed within the category, such as unresolved or stale.
    records: ids of the source records the failure concerns, if any.
    """
    category: str
    kind: str
    message: str
    records: tuple[str, ...] = ()


def _excluded(spec, root: Path, registered: set[Path], sources: set[Path], error) -> set[Path]:
    """The registered files the coverage exclusions cover, with a finding for each bad entry."""
    excluded = set()
    globs = [(item['glob'], Glob.parse(item['glob'], root.resolve()))
             for item in spec['coverage']['exclude'] if 'glob' in item]
    for pattern, glob in globs:
        matched = {path for path in registered if glob.matches(path)}
        if not matched:
            error('coverage', 'stale', f'coverage: stale exclusion glob {pattern}')
        excluded |= matched - sources  # a typed record wins over a glob
    for exclusion in spec['coverage']['exclude']:
        if 'source' not in exclusion:
            continue
        try:
            path = (root / exclusion['source']).resolve()
        except (OSError, ValueError, RuntimeError) as exc:
            error('coverage', 'invalid', f"coverage: invalid exclusion {exclusion['source']}: {exc}")
            continue
        if path not in registered:
            error('coverage', 'stale', f"coverage: stale exclusion {exclusion['source']}")
        if path in sources:
            error('coverage', 'conflict',
                  f"coverage: represented source is also excluded: {exclusion['source']}")
        repeated = next((pattern for pattern, glob in globs if glob.matches(path)), None)
        if repeated is not None:
            error('coverage', 'redundant',
                  f"coverage: exclusion {exclusion['source']} repeats glob {repeated}")
        excluded.add(path)
    return excluded


class _Assessment:
    """The state one assessment of a graph shares across its passes: findings, indexes, and sources."""

    def __init__(self, data, spec, root: Path):
        self.spec = spec
        self.root = root.resolve()
        self.found: list[Finding] = []
        self.records = [record for name in spec['collections'] for record in data[name]]
        self.domains = data[spec['domains']]
        self.relationships = data[spec['relationships']]
        self.interactions = data[spec['interactions']]
        self.nodes = self.index(self.records, 'records')
        self.domain_ids = self.index(self.domains, 'domains')
        self.edges = self.index(self.relationships, 'relationships')
        self.sources: dict[Path, dict] = {}

    def error(self, category, kind, message, *records):
        self.found.append(Finding(category, kind, message, tuple(r for r in records if isinstance(r, str))))

    def index(self, items, label):
        result = {}
        for item in items:
            if item['id'] in result:
                self.error('graph', 'duplicate', f"{label}: duplicate identity {item['id']}",
                           item['id'] if label == 'records' else None)
            result[item['id']] = item
        return result

    def source_path(self, value, label, category, owner=None):
        path = Path(value)
        if path.is_absolute() or '..' in path.parts:
            self.error(category, 'invalid', f'{label}: source path must be repository-relative: {value}', owner)
            return None
        try:
            path = (self.root / path).resolve()
            if not path.is_relative_to(self.root) or not path.is_file():
                self.error(category, 'missing', f'{label}: missing or external source {value}', owner)
                return None
        except (OSError, ValueError, RuntimeError) as exc:
            self.error(category, 'invalid', f'{label}: invalid source {value}: {exc}', owner)
            return None
        return path

    def check_records(self):
        for record in self.records:
            if record['domain'] not in self.domain_ids:
                self.error('graph', 'unknown-domain', f"{record['id']}: unknown domain {record['domain']}",
                           record['id'])
            path = self.source_path(record['source'], record['id'], 'source', record['id'])
            if path is not None:
                if path in self.sources:
                    self.error('graph', 'duplicate-source',
                               f"{record['id']}: duplicate source {record['source']}", record['id'])
                self.sources[path] = record
            if record['source'] not in {item['path'] for item in record['evidence']}:
                self.error('evidence', 'missing', f"{record['id']}: primary source has no evidence snapshot",
                           record['id'])

    def check_relationships(self):
        nodes = self.nodes
        for edge in self.relationships:
            source, target = nodes.get(edge['from']), nodes.get(edge['to'])
            role = self.spec['roles'].get(edge['kind'])
            if source is None or target is None:
                self.error('relationship', 'unresolved', f"{edge['id']}: unresolved relationship endpoint",
                           *(edge[end] for end in ('from', 'to') if edge[end] in nodes))
            elif role is None or source['kind'] not in role['from'] or target['kind'] not in role['to']:
                self.error('relationship', 'incompatible', f"{edge['id']}: incompatible relationship types",
                           edge['from'], edge['to'])

    def check_references(self):
        for ref in self.spec['references']:
            for record in self.records:
                if record['kind'] != ref['kind']:
                    continue
                value = record.get(ref['field'])
                target = self.nodes.get(value) if isinstance(value, str) else None
                if target is None or target['kind'] != ref['target_kind']:
                    self.error('relationship', 'unresolved' if target is None else 'incompatible',
                               f"{record['id']}: {ref['field']} must resolve to {ref['target_kind']}",
                               record['id'])
                matching = [edge for edge in self.relationships if
                            (edge['from'], edge['kind'], edge['to']) ==
                            (record['id'], ref['relationship'], value)]
                if len(matching) != 1:
                    self.error('relationship', 'undeclared',
                               f"{record['id']}: expected exactly one {ref['field']} relationship",
                               record['id'])

    def check_interactions(self):
        nodes = self.nodes
        represented = set()
        for interaction in self.interactions:
            if interaction['from'] not in self.domain_ids or interaction['to'] not in self.domain_ids:
                self.error('graph', 'interaction', 'interaction: unknown domain')
            for edge_id in interaction['via']:
                edge = self.edges.get(edge_id)
                if edge is None:
                    self.error('graph', 'interaction', f'interaction: unknown relationship {edge_id}')
                elif edge['from'] in nodes and edge['to'] in nodes:
                    pair = (nodes[edge['from']]['domain'], nodes[edge['to']]['domain'])
                    if pair != (interaction['from'], interaction['to']):
                        self.error('graph', 'interaction', f'{edge_id}: interaction contradicts endpoint domains',
                                   edge['from'], edge['to'])
                    else:
                        represented.add(edge_id)
        for edge in self.relationships:
            source, target = nodes.get(edge['from']), nodes.get(edge['to'])
            if (source and target and source['domain'] != target['domain']
                    and edge['id'] not in represented):
                self.error('graph', 'interaction',
                           f"{edge['id']}: cross-domain relationship has no interaction",
                           edge['from'], edge['to'])

    def check_coverage(self, glossary: Glossary):
        # Imported records support link resolution, not local coverage obligations.
        registered = {term.file.resolve() for term in glossary.terms}
        sources = set(self.sources)
        excluded = _excluded(self.spec, self.root, registered, sources, self.error)
        for path in sorted(registered - excluded - sources):
            self.error('coverage', 'untyped', f'coverage: registered source has no typed record: {path}')

    def check_snapshots(self, glossary: Glossary):
        # Each snapshot belongs to the record that carries it; domain snapshots to none.
        evidence = [(item, record['id']) for record in self.records for item in record['evidence']]
        evidence += [(item, None) for domain in self.domains for item in domain['evidence']]
        evidence += [(edge['evidence'], edge['from']) for edge in self.relationships]
        snapshots = {}
        for item, owner in evidence:
            path = self.source_path(item['path'], 'evidence', 'evidence', owner)
            if path is None:
                continue
            try:
                if path not in snapshots:
                    raw = glossary.index.entry(path).raw
                    if isinstance(raw, Exception):
                        raise LoadError(str(raw))
                    snapshots[path] = raw.decode('utf-8')
                text = snapshots[path]
            except (OSError, LoadError, UnicodeError) as exc:
                self.error('evidence', 'invalid', f"evidence: cannot read {item['path']}: {exc}", owner)
                continue
            # Only the anchored paragraph is hashed, so an edit elsewhere in the file is no drift.
            digest = evidence_digest(text, item['anchor'])
            if digest is None:
                self.error('evidence', 'stale', f"evidence anchor missing: {item['path']}", owner)
            elif digest != item['sha256']:
                self.error('evidence', 'stale', f"evidence drift: {item['path']}: the paragraph that holds "
                           f"{item['anchor']!r} changed; review it, then record sha256 {digest}", owner)


def assess_integrity(data, spec, root: Path, glossary: Glossary) -> list[Finding]:
    """Every integrity failure of a structurally valid instance, categorized."""
    shape: list[Finding] = []
    for invalid in Draft202012Validator(_shape(spec)).iter_errors(data):
        location = '/' + '/'.join(map(str, invalid.absolute_path))
        shape.append(Finding('shape', 'invalid', f'graph {location}: {invalid.message}', ()))
    if shape:
        return shape
    assessment = _Assessment(data, spec, root)
    assessment.check_records()
    assessment.check_relationships()
    assessment.check_references()
    assessment.check_interactions()
    assessment.check_coverage(glossary)
    assessment.check_snapshots(glossary)
    return assessment.found
