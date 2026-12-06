"""Infer asset groups and candidate domain contexts from repository paths."""

from __future__ import annotations

import json
import os
from glob import escape
from pathlib import Path, PurePosixPath

import yaml

from .config import load_config
from .globs import Glob, first_match
from .records import (
    InvalidRecord,
    Term,
    normalize,
    overlay_onto,
    parse_frontmatter,
    parse_record,
)

FAMILIES = ('skills', 'commands', 'rules', 'scripts', 'hooks')
EXCLUDED = ('.git', 'node_modules', '.venv', 'venv', '__pycache__',
            '.pytest_cache', '.ruff_cache', 'dist', 'build', 'vendor')
CONTAINERS = {'src', 'packages', 'services', 'apps', 'domains', 'contexts', 'glossary'}
TECHNICAL = {'src', 'lib', 'utils', 'util', 'shared', 'common', 'types', 'tests',
             'test', 'scripts', 'hooks', 'rules', 'skills', 'components'}
SCRIPT_SUFFIXES = {'.sh', '.bash', '.zsh', '.py', '.js', '.mjs', '.cjs', '.ts', '.ps1'}


def discover(root: Path) -> dict:
    """Return path groups, glossary locations, and unconfirmed context candidates.

    Directory names are evidence to review, not inferred business semantics.
    Never follow symlinks or inspect dependency/build directories.
    """
    ignore = tuple(Glob.parse(f'**/{name}/**', root) for name in EXCLUDED)
    if (root / 'ubiq.yaml').exists():
        ignore += load_config(root).ignore
    groups: dict[str, dict[str, list[str]]] = {}
    contexts: dict[str, str] = {}
    glossaries: list[str] = []
    schema_inputs: list[tuple[str, str | None, dict]] = []

    def walk_error(error: OSError):
        raise error

    for directory, dirs, files in os.walk(root, followlinks=False, onerror=walk_error):
        parent = Path(directory)
        if parent == root / '.ubiq':
            dirs[:] = [d for d in dirs if d == 'glossary']
            files = []
        dirs[:] = sorted(d for d in dirs if not (parent / d).is_symlink()
                         and not any(g.covers_dir(parent / d) for g in ignore))
        for filename in sorted(files):
            path = parent / filename
            if path.is_symlink() or not path.is_file() or first_match(ignore, path):
                continue
            relative = path.relative_to(root)
            source = relative.as_posix()
            parts = relative.parts
            group = relative.parent.as_posix()
            if filename in {'GLOSSARY.md', 'GLOSSARY-MAP.md', 'CONTEXT.md'}:
                glossaries.append(source)
                if filename == 'GLOSSARY.md':
                    contexts[group] = 'glossary'
            for index, part in enumerate(parts[:-2]):
                candidate = parts[index + 1]
                if part in CONTAINERS and candidate not in TECHNICAL and not candidate.startswith('.'):
                    context = '/'.join(parts[:index + 2])
                    contexts.setdefault(context, 'directory')
            family = None
            in_tests = any(p in {'tests', 'test'} for p in parts[:-1])  # a hook's test is not a hook
            if filename == 'SKILL.md':
                family = 'skills'
            elif parts[-2:-1] == ('commands',) and path.suffix == '.md':
                family = 'commands'
            elif not in_tests and any(p in {'hooks', '.githooks', '.husky'} for p in parts[:-1]):
                family = 'hooks'
            elif 'rules' in parts[:-1] and path.suffix in {'.mdc', '.md'}:
                family = 'rules'
            elif not in_tests and any(p in {'scripts', 'bin'} for p in parts[:-1]) and (
                    path.suffix in SCRIPT_SUFFIXES or not path.suffix and os.access(path, os.X_OK)):
                family = 'scripts'
            if 'glossary' in parts[:-1]:
                family = None
            metadata: dict = {}
            if path.suffix in {'.md', '.mdc'}:
                try:
                    metadata, _ = parse_frontmatter(path)
                except InvalidRecord as exc:
                    raise InvalidRecord(f'{source}: {exc}') from exc
            if family or metadata:
                schema_inputs.append((source, family, metadata))
            if family:
                groups.setdefault(group, {kind: [] for kind in FAMILIES})[family].append(source)
    schemas: dict[str, dict] = {}
    for source, family, metadata in schema_inputs:
        group = Path(source).parent.as_posix()
        fields = ('name', 'term') if family == 'skills' else ('term', 'name', 'title')
        term_field = next((f for f in fields if isinstance(metadata.get(f), str) and metadata[f].strip()), None)
        storage = 'frontmatter' if term_field or not family else 'overlay'
        if family == 'commands':  # a command is named by its file, as its harness invokes it
            term_field, storage = None, 'stem'
        if isinstance(metadata.get('ns'), str) and metadata['ns'].strip():
            ns, evidence = metadata['ns'], 'frontmatter'
        elif family:
            ns, evidence = family[:-1], 'asset-kind'
        else:
            ancestors = [p for p in contexts if p != '.' and (group == p or group.startswith(p + '/'))]
            ancestor = max(ancestors, key=len) if ancestors else None
            ns = normalize(Path(ancestor).name) if ancestor else 'repo'
            evidence = 'directory-candidate' if ancestor else 'default'
        schema = {'path': group, 'storage': storage,
                  'term_field': term_field if storage == 'frontmatter' else 'term',
                  'name_source': ('stem' if storage == 'stem' else 'frontmatter' if term_field
                                  else 'relative_path' if family else 'review_required'),
                  'ns': ns, 'namespace_evidence': evidence,
                  'fields': sorted(str(key) for key in metadata),
                  'requires_review': family not in FAMILIES or family == 'skills' and term_field is None}
        key = json.dumps(schema, sort_keys=True)
        schemas.setdefault(key, {**schema, 'files': []})['files'].append(source)
    return {'groups': dict(sorted(groups.items())),
            'schemas': list(schemas.values()),
            'contexts': [{'path': path, 'evidence': evidence} for path, evidence in sorted(contexts.items())],
            'glossaries': sorted(glossaries)}


ROOT_GUIDES = ('README.md', 'AGENTS.md', 'CLAUDE.md', 'GEMINI.md', 'CONTEXT.md', 'CONCEPTS.md')
HISTORY_FILES = ('CHANGELOG.md', 'RELEASE-NOTES.md')


def starter_sources(root: Path) -> tuple[list[str], list[str]]:
    """The `docs:` and `historical:` globs for a new config, limited to what exists.

    `.ubiq/` is always listed because init writes its glossary record there.
    """
    def is_file(name: str) -> bool:
        return (root / name).is_file() and not (root / name).is_symlink()

    def is_dir(name: str) -> bool:
        return (root / name).is_dir() and not (root / name).is_symlink()

    docs = [name for name in ROOT_GUIDES if is_file(name)]
    docs.append('.ubiq/**/*.md')
    docs.extend(f'{name}/**/*.md' for name in ('docs', '.agents') if is_dir(name))
    return docs, [name for name in HISTORY_FILES if is_file(name)]


def skill_root(source: str) -> str:
    """The directory that holds a skill: up to its first `skills` segment, else its grandparent."""
    parts = PurePosixPath(source).parts[:-2]
    if 'skills' in parts:
        return '/'.join(parts[:parts.index('skills') + 1])
    return '/'.join(parts) or '.'


def skill_rules(root: Path, skills: list[str]) -> list[tuple[str, list[str]]]:
    """One glob per skill root that matches exactly that root's skills, with those skills.

    A glob that also matches a skill outside its root, or misses one, is not used; those
    skills keep one rule each.
    """
    by_root: dict[str, list[str]] = {}
    for source in skills:
        by_root.setdefault(skill_root(source), []).append(source)
    rules = []
    for directory, sources in sorted(by_root.items()):
        prefix = '' if directory == '.' else escape(directory) + '/'
        depths = {len(PurePosixPath(source).parts) for source in sources}
        candidates = ([prefix + '*/SKILL.md'] if len(depths) == 1 else []) + [prefix + '**/SKILL.md']
        for glob in candidates:
            matched = {s for s in skills if Glob.parse(glob, root).matches(root / s)}
            if matched == set(sources):
                rules.append((glob, sources))
                break
    return rules


def init_assets(root: Path, report: dict, config: dict) -> dict[Path, str]:
    """Prepare linker files without writing or editing source files."""
    writes: dict[Path, str] = {}
    catalog: dict[str, list[str]] = {kind: [] for kind in FAMILIES}
    covers: dict[str, list[str]] = {kind: [] for kind in FAMILIES}
    schemas = {source: schema for schema in report['schemas'] for source in schema['files']}
    skills = [source for group in report['groups'].values() for source in group.get('skills', [])]
    globbed: dict[str, str] = {}
    for glob, members in skill_rules(root, skills):
        terms = {tuple([schemas[s]['term_field']] if schemas[s]['term_field'] else ['name', 'term'])
                 for s in members}
        if len(terms) == 1:
            config['glossary'].append({'glob': glob, 'term_field': list(terms.pop()), 'ns': 'skill'})
            globbed.update(dict.fromkeys(members, glob))
    command_docs = []
    for folder, group in report['groups'].items():
        if group.get('commands'):
            glob = escape(folder) + '/*.md'
            config['glossary'].append({'glob': glob, 'term_from': 'stem', 'ns': 'command'})
            globbed.update(dict.fromkeys(group['commands'], glob))
            command_docs.append(glob)
    for group in report['groups'].values():
        for family, sources in group.items():
            ns = family[:-1]
            for source in sources:
                schema = schemas[source]
                if family == 'commands':
                    record = parse_record(root / source, default_ns=ns, term_from='stem')
                    assert record is not None
                    qualified = f'{record.ns}:{record.term}'
                elif family == 'skills' or schema['storage'] == 'frontmatter':
                    fields = [schema['term_field']] if schema['term_field'] else ['name', 'term']
                    record = parse_record(root / source, tuple(fields), default_ns=ns)
                    if record is None:
                        raise InvalidRecord(f'{source}: a skill needs name or term frontmatter')
                    if source not in globbed:
                        config['glossary'].append({'glob': escape(source), 'term_field': fields, 'ns': ns})
                    qualified = f'{record.ns}:{record.term}'
                else:
                    # The full relative path is stable when another group adds the same filename.
                    existing, _ = parse_frontmatter(root / source)
                    metadata = {key: existing[key] for key in ('aliases', 'id') if key in existing}
                    metadata.update({'source': source, 'term': source, 'ns': schema['ns']})
                    record = overlay_onto(Term(normalize(source), ns, root / source), metadata)
                    overlay = root / '.ubiq/overlays/assets' / family / (source + '.md')
                    writes[overlay] = '---\n' + yaml.safe_dump(metadata, sort_keys=False) + '---\n'
                    qualified = record.qualified
                catalog[family].append(qualified)
                if source not in globbed:
                    covers[family].append(escape(source))
    covers['skills'].extend(dict.fromkeys(globbed[s] for s in skills if s in globbed))
    covers['commands'].extend(command_docs)
    if skills or command_docs:
        config['delimiters'] = [{'pattern': '/', 'only_known': True}]
    if any(catalog.values()):
        catalog_path = '.ubiq/catalogs/assets.json'
        writes[root / catalog_path] = json.dumps({k: v for k, v in catalog.items() if v}, indent=2) + '\n'
        config['catalogs'] = [
            {'file': catalog_path, 'items': family, 'term': 'literal', 'cover': covers[family]}
            for family in FAMILIES if covers[family]
        ]
    # A skill at the repository top level scans only its own file or folder, never the whole tree.
    skill_docs = [escape(root_dir) + '/**/*.md'
                  for root_dir in sorted({skill_root(s) for s in skills} - {'.'})]
    for source in skills:
        if skill_root(source) == '.':
            folder = PurePosixPath(source).parent.as_posix()
            skill_docs.append('SKILL.md' if folder == '.' else escape(folder) + '/**/*.md')
    config['docs'] = list(dict.fromkeys([*config['docs'], *(escape(path) for path in report['glossaries']),
                                         *skill_docs, *command_docs]))
    if report['groups'] or report['contexts'] or report['glossaries'] or report['schemas']:
        writes[root / '.ubiq/discovery.json'] = json.dumps(report, indent=2) + '\n'
    return writes


def markdown_files(root: Path, ignore: tuple[Glob, ...]) -> list[Path]:
    """Every Markdown file under root that the configured ignore patterns do not exclude."""
    found: list[Path] = []
    for directory, dirs, files in os.walk(root, followlinks=False):
        parent = Path(directory)
        dirs[:] = sorted(d for d in dirs if not (parent / d).is_symlink()
                         and not any(g.covers_dir(parent / d) for g in ignore))
        for filename in files:
            path = parent / filename
            if (path.suffix in {'.md', '.mdc'} and path.is_file() and not path.is_symlink()
                    and not first_match(ignore, path)):
                found.append(path)
    return found
