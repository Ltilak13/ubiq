"""Infer asset groups and candidate domain contexts from repository paths."""

from __future__ import annotations

import json
import os
from glob import escape
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from .globs import Glob, first_match
from .records import (
    InvalidRecord,
    normalize,
    parse_record,
)

if TYPE_CHECKING:
    from .index import Index

FAMILIES = ('skills', 'commands', 'rules', 'scripts', 'hooks')
EXCLUDED = ('.git', 'node_modules', '.venv', 'venv', '__pycache__',
            '.pytest_cache', '.ruff_cache', 'dist', 'build', 'vendor')
CONTAINERS = {'src', 'packages', 'services', 'apps', 'domains', 'contexts', 'glossary'}
TECHNICAL = {'src', 'lib', 'utils', 'util', 'shared', 'common', 'types', 'tests',
             'test', 'scripts', 'hooks', 'rules', 'skills', 'components'}
SCRIPT_SUFFIXES = {'.sh', '.bash', '.zsh', '.py', '.js', '.mjs', '.cjs', '.ts', '.ps1'}


def _family(path: Path, parts: tuple[str, ...]) -> str | None:
    """The asset family a file belongs to, from its name and the directories above it."""
    filename = parts[-1]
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
    return family


def _schema(source: str, family: str | None, metadata: dict, contexts: dict[str, str]) -> dict:
    """The candidate schema that describes one file's group, namespace, and term source."""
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
    return {'path': group, 'storage': storage,
            'term_field': term_field if storage == 'frontmatter' else 'term',
            'name_source': ('stem' if storage == 'stem' else 'frontmatter' if term_field
                            else 'relative_path' if family else 'review_required'),
            'ns': ns, 'namespace_evidence': evidence,
            'fields': sorted(str(key) for key in metadata),
            'requires_review': family not in FAMILIES or family == 'skills' and term_field is None}


def discover(index: Index) -> dict:
    """Return path groups, glossary locations, and unconfirmed context candidates.

    Directory names are evidence to review, not inferred business semantics.
    Never follow symlinks or inspect dependency/build directories. Directories are listed
    and frontmatter is read through `index`, under the root of `index.config`.
    """
    root = index.config.root
    ignore = tuple(Glob.parse(f'**/{name}/**', root) for name in EXCLUDED)
    if (root / 'ubiq.yaml').exists():
        ignore += index.config.ignore
    groups: dict[str, dict[str, list[str]]] = {}
    contexts: dict[str, str] = {}
    glossaries: list[str] = []
    schema_inputs: list[tuple[str, str | None, dict]] = []

    def walk_error(error: OSError):
        raise error

    for directory, dirs, files in index.walk(root, followlinks=False, onerror=walk_error):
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
            for position, part in enumerate(parts[:-2]):
                candidate = parts[position + 1]
                if part in CONTAINERS and candidate not in TECHNICAL and not candidate.startswith('.'):
                    context = '/'.join(parts[:position + 2])
                    contexts.setdefault(context, 'directory')
            family = _family(path, parts)
            metadata: dict = {}
            if path.suffix in {'.md', '.mdc'}:
                loaded = index.entry(path).vocabulary  # strict YAML, whatever the configuration says
                if isinstance(loaded, Exception):
                    raise InvalidRecord(f'{source}: {loaded}')
                metadata = loaded[0]
            if family or metadata:
                schema_inputs.append((source, family, metadata))
            if family:
                groups.setdefault(group, {kind: [] for kind in FAMILIES})[family].append(source)
    schemas: dict[str, dict] = {}
    for source, family, metadata in schema_inputs:
        schema = _schema(source, family, metadata, contexts)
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


def init_assets(report: dict, config: dict, index: Index) -> dict[Path, str]:
    """Prepare linker files without writing or editing source files, in the repository of `index`.

    `config` is the new `ubiq.yaml` mapping, which this fills in. Only files that already name
    themselves become records. Init writes no asset catalog and no sidecars: the other assets
    stay as proposals in discovery.json.
    """
    root = index.config.root
    writes: dict[Path, str] = {}
    schemas = {source: schema for schema in report['schemas'] for source in schema['files']}
    skills = [source for group in report['groups'].values() for source in group.get('skills', [])]
    globbed: set[str] = set()
    for glob, members in skill_rules(root, skills):
        terms = {tuple([schemas[s]['term_field']] if schemas[s]['term_field'] else ['name', 'term'])
                 for s in members}
        if len(terms) == 1:
            config['glossary'].append({'glob': glob, 'term_field': list(terms.pop()), 'ns': 'skill'})
            globbed.update(members)
    command_docs = []
    for folder, group in report['groups'].items():
        if group.get('commands'):
            glob = escape(folder) + '/*.md'
            config['glossary'].append({'glob': glob, 'term_from': 'stem', 'ns': 'command'})
            globbed.update(group['commands'])
            command_docs.append(glob)
    for group in report['groups'].values():
        for family, sources in group.items():
            for source in sources:
                schema = schemas[source]
                if source in globbed or not (family == 'skills' or schema['storage'] == 'frontmatter'):
                    continue
                fields = [schema['term_field']] if schema['term_field'] else ['name', 'term']
                if parse_record(root / source, tuple(fields), default_ns=family[:-1], index=index) is None:
                    raise InvalidRecord(f'{source}: a skill needs name or term frontmatter')
                config['glossary'].append({'glob': escape(source), 'term_field': fields, 'ns': family[:-1]})
    if skills and command_docs:
        # A skill and a command can share a name; `/x` means the skill, as in Claude Code:
        # https://code.claude.com/docs/en/skills#resolve-skills-that-share-a-name
        # A frontmatter `ns` can empty a namespace; list only those with a record (E008).
        used = {normalize(schemas[s]['ns']) for s in skills + [c for g in report['groups'].values()
                                                              for c in g.get('commands', [])]}
        ns = [n for n in ('skill', 'command') if n in used]
        config['delimiters'] = [{'pattern': '/', 'only_known': True, **({'ns': ns} if ns else {})}]
    elif skills or command_docs:
        config['delimiters'] = [{'pattern': '/', 'only_known': True}]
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


def markdown_files(index: Index) -> list[Path]:
    """Every Markdown file under the root of `index.config` that its ignore patterns do not
    exclude, listing directories through `index`."""
    root, ignore = index.config.root, index.config.ignore
    found: list[Path] = []
    for directory, dirs, files in index.walk(root, followlinks=False):
        parent = Path(directory)
        dirs[:] = sorted(d for d in dirs if not (parent / d).is_symlink()
                         and not any(g.covers_dir(parent / d) for g in ignore))
        for filename in files:
            path = parent / filename
            if (path.suffix in {'.md', '.mdc'} and path.is_file() and not path.is_symlink()
                    and not first_match(ignore, path)):
                found.append(path)
    return found
