"""Load the repositories in `edges.external` and validate their pinned checkouts.

`load_dependency` is the one loader behind `ubiq check` and `ubiq query`. It returns
a `LoadedDependency` with the dependency's index, glossary, and pinned inputs, or an
`UnavailableDependency` with the error that stopped it. Each command decides how to
report an unavailable dependency. Each checkout gets one `Index`, which its glossary,
its schema assessment, and its pinned inputs read through.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from contextlib import ExitStack
from dataclasses import dataclass, replace
from pathlib import Path

from . import readmes
from .config import Config, Dependency, InvalidConfig, load_config
from .files import close_docs, expand, installed
from .globs import Glob, first_match
from .glossary import read_glossary
from .index import Index
from .records import ConflictingGlossary, Glossary
from .revision import Baseline, RevisionError, checkout, git
from .schemas import Binding, assess_schemas, declared_inputs

# The errors that make a dependency unavailable instead of stopping the command.
LOAD_ERRORS = (InvalidConfig, ConflictingGlossary, OSError, UnicodeError, RuntimeError)

# A checkout's index, glossary, and schema assessment (None until one is made), or the
# error that stopped them loading, keyed by checkout root and namespace.
Loads = dict[tuple[Path, str | None], "tuple[Index, Glossary, list[Binding] | None] | Exception"]


@dataclass(frozen=True)
class LoadedDependency:
    """A dependency whose configuration and glossary loaded and whose pin, if any, holds."""

    index: Index  # the checkout's one index, which the glossary and assessment read through
    glossary: Glossary  # may be invalid only for an unnamed dependency
    inputs: list[Path]  # the pinned inputs that were validated; empty without a revision
    bindings: list[Binding] | None  # its schema assessment, when one was made

    @property
    def config(self) -> Config:
        return self.index.config


@dataclass(frozen=True)
class UnavailableDependency:
    """A dependency that did not load, and the error that stopped it."""

    error: Exception
    missing: bool = False  # no checkout directory at the path
    absent: bool = False   # nothing at all at the path

    @property
    def reason(self) -> str:
        return str(self.error)


def pinned_inputs(index: Index, glossary: Glossary, bindings: list[Binding] | None = None) -> list[Path]:
    """The files that `ubiq check` and `ubiq query` read from a dependency checkout.

    `validate_checkout` adds the files that the dependency's globs match. This lists the
    rest: the files that its docs, historical docs, overlays, and README membership files
    link to, its installed files, record and overlay files, and the sources and evidence
    that its schema targets declare. Pass `bindings` to reuse an assessment of its schemas.
    """
    cfg = index.config
    readme_files = [membership.readme for membership in readmes.declarations(cfg, glossary)[0]]
    seeds = [*expand((*cfg.docs, *cfg.historical, *cfg.overlays), cfg.ignore, index=index), *readme_files]
    docs = close_docs(cfg.root, seeds, cfg.ignore, agent_imports=cfg.agent_imports, index=index)
    if bindings is None:
        bindings = assess_schemas(index, glossary, retain_scan_errors=True)
    return [*docs, *readme_files, *installed(cfg, index), *(t.file for t in glossary.terms),
            *glossary.overlay_sources, *glossary.overlay_sources.values(),
            *declared_inputs(cfg.root, bindings)]


def load_dependency(dependency: Dependency, namespace: str | None = None, *,
                    configs: Mapping[Path, Config] | None = None,
                    glossary: Callable[[Config, str], Glossary] | None = None,
                    assess: bool = False,
                    loads: Loads | None = None) -> LoadedDependency | UnavailableDependency:
    """Load `dependency` and validate its pinned inputs against its revision.

    The configuration comes from `configs` when it holds the checkout, else from its
    `ubiq.yaml`. The glossary comes from `glossary(config, namespace)` when both are
    given, and the checkout's index is the one that glossary was read through. Otherwise
    the glossary is read through a new index of the checkout. A named dependency with an invalid glossary is
    unavailable; an unnamed one loads, and the command decides. With `assess`, the
    result keeps the dependency's schema assessment. Pass the same `loads` to each call
    to read a checkout that several dependencies name only once.
    """
    missing = InvalidConfig(f"dependency {dependency.name!r}: checkout directory not found")
    try:
        dependency.path.lstat()
    except FileNotFoundError:
        return UnavailableDependency(missing, missing=True, absent=True)
    except OSError as exc:
        return UnavailableDependency(exc, missing=True)
    if not dependency.path.is_dir():
        return UnavailableDependency(missing, missing=True)
    root = dependency.path.resolve()
    loads = {} if loads is None else loads
    key = (root, namespace)
    try:
        cached = loads.get(key)
        if isinstance(cached, Exception):
            raise cached
        if cached is None:
            try:
                cfg = (configs or {}).get(root) or load_config(root)
                if glossary and namespace is not None:
                    records = glossary(cfg, namespace)
                    index = records.index
                else:
                    index = Index(cfg)
                    records = read_glossary(index, namespace)[0]
            except LOAD_ERRORS as exc:
                loads[key] = exc
                raise
            cached = loads[key] = (index, records, None)
        index, records, bindings = cached
        cfg = index.config
        if dependency.name is not None and records.invalid:
            raise InvalidConfig(f"dependency {dependency.name!r}: {records.invalid}")
        if assess and bindings is None:
            bindings = assess_schemas(index, records, retain_scan_errors=True)
            loads[key] = (index, records, bindings)
        if not assess:
            bindings = None
        inputs: list[Path] = []
        if dependency.revision is not None:
            inputs = pinned_inputs(index, records, bindings)
            validate_checkout(dependency, index, inputs)
    except LOAD_ERRORS as exc:
        return UnavailableDependency(exc)
    return LoadedDependency(index, records, inputs, bindings)


def _input_paths(paths: set[Path]) -> set[Path]:
    """Retain each input, its target, and every symlink needed to reach it."""
    pending = list(paths)
    visited: set[Path] = set()
    inputs: set[Path] = set()
    while pending:
        path = pending.pop()
        if path in visited:
            continue
        visited.add(path)
        try:
            target = path.resolve(strict=True)  # Detect cycles on every supported Python version.
        except FileNotFoundError:
            target = path.resolve()  # Deleted inputs must still participate in dirty checks.
        inputs.update((path, target))
        for component in reversed((path, *path.parents)):
            if component.is_symlink():
                inputs.add(component.parent.resolve() / component.name)
                pending.append(component.parent / component.readlink() / path.relative_to(component))
                break
    return inputs


def _is_symbol_input(cfg: Config, path: Path) -> bool:
    if not cfg.symbol_coverage:
        return False
    if path.suffix == ".py":
        return first_match(cfg.ignore, path) is None
    if path.suffix != ".md":
        return False
    source = path.with_suffix(".py")
    return (first_match(cfg.symbol_coverage, source) is not None
            and first_match(cfg.ignore, source) is None
            and (source.is_file() or first_match(cfg.ignore, path) is None))


def validate_checkout(dependency: Dependency, index: Index,
                      inputs: Sequence[Path] = ()) -> None:
    """Raise `InvalidConfig` when a pinned checkout is not at its revision or has changed
    inputs. Its globs are walked through `index`, the dependency's own."""
    if dependency.revision is None:
        return
    cfg = index.config
    root = dependency.path.resolve()
    try:
        actual = dependency.revision if dependency.snapshot else git(root, "rev-parse", "HEAD").strip()
        if actual != dependency.revision:
            raise InvalidConfig(f"dependency {dependency.name!r} at {root}: revision mismatch; "
                                f"expected {dependency.revision}, found {actual}")
        changed = [] if dependency.snapshot else (
            git(root, "diff", "--no-renames", "--relative", "--name-only", "-z", "HEAD", "--").split("\0")
            + git(root, "ls-files", "--others", "-z").split("\0"))
        patterns = (*cfg.docs, *cfg.historical, *cfg.overlays, *cfg.edges.install,
                    *(rule.glob for rule in cfg.glossary),
                    *(pattern for spec in cfg.schemas for pattern in spec.files),
                    *(glob for spec in cfg.catalogs for glob in spec.glob))
        # Retain lexical names so retargeted schema/catalog symlinks remain dirty inputs.
        explicit = {root / "ubiq.yaml", *inputs, *(s.file for s in cfg.catalogs if s.file is not None),
                    *(root / s.schema.split("#", 1)[0] for s in cfg.schemas)}
        explicit.update(path for pattern in patterns for path in pattern.walk(cfg.ignore, index=index))
        if cfg.symbol_coverage:
            # Uncovered Python modules are consumers. Covered modules also read a sibling sidecar.
            python = Glob.parse("**/*.py", root)
            markdown = Glob.parse("**/*.md", root)
            for path in python.walk(cfg.ignore, index=index):
                if _is_symbol_input(cfg, path):
                    explicit.add(path)
                    if first_match(cfg.symbol_coverage, path):
                        explicit.add(path.with_suffix(".md"))
            explicit.update(path for path in markdown.walk(cfg.ignore, index=index) if _is_symbol_input(cfg, path))
        explicit = _input_paths(explicit)
        outside = [str(path) for path in explicit
                   if not path.is_relative_to(root) or not path.resolve().is_relative_to(root)]
        if outside:
            raise InvalidConfig(f"dependency {dependency.name!r}: pinned inputs leave checkout: "
                                + ", ".join(sorted(outside)))
        dirty = sorted({name for name in changed if name and (
            root / name in explicit or any(g.matches(root / name) for g in patterns)
            or _is_symbol_input(cfg, root / name))})
        if dirty:
            raise InvalidConfig(f"dependency {dependency.name!r} at {root}: pinned inputs are dirty: "
                                + ", ".join(dirty))
    except (RevisionError, OSError, RuntimeError) as exc:
        raise InvalidConfig(f"dependency {dependency.name!r} at {root}: cannot verify revision ({exc})") from exc


class Snapshots:
    """Keep exact, locally available dependency revisions alive for one review."""

    def __init__(self, stack: ExitStack):
        self.stack = stack
        self.configs: dict[Path, Config] = {}
        self.roots: dict[tuple[Path, str], Path] = {}
        self.originals: dict[Path, Path] = {}
        self.unread: list[tuple[Path, str]] = []

    def prepare(self, cfg: Config, original: Path) -> Config:
        if cfg.root in self.configs:
            return self.configs[cfg.root]
        self.configs[cfg.root] = cfg
        declarations = []
        for dep in cfg.edges.external:
            real = ((original / dep.path.relative_to(cfg.root))
                    if dep.path.is_relative_to(cfg.root) else dep.path)
            if dep.name is None:
                declarations.append(replace(dep, path=real))
                continue
            real = real.resolve()
            if dep.revision is None:
                self.unread.append((real, f"dependency {dep.name!r} has no historical revision pin"))
                continue
            try:
                key = (real, dep.revision)
                if key not in self.roots:
                    top = Path(git(real, "rev-parse", "--show-toplevel").strip()).resolve()
                    commit = git(real, "rev-parse", "--verify", f"{dep.revision}^{{commit}}").strip()
                    prefix = real.relative_to(top).as_posix()
                    snapshot = self.stack.enter_context(checkout(Baseline(
                        dep.revision, commit, top, "" if prefix == "." else prefix)))
                    self.roots[key] = snapshot
                    self.originals[snapshot] = real
                    self.prepare(load_config(snapshot), real)
                declarations.append(replace(dep, path=self.roots[key], snapshot=True))
            except (RevisionError, InvalidConfig, OSError, ValueError) as exc:
                self.unread.append((real, f"dependency {dep.name!r} revision {dep.revision} unavailable: {exc}"))
        prepared = replace(cfg, edges=replace(cfg.edges, external=tuple(declarations)))
        self.configs[cfg.root] = prepared
        return prepared
