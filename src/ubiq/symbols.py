"""Inspect the checked Python symbol registry without importing project code."""
from __future__ import annotations

import ast
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from importlib.util import resolve_name
from pathlib import Path
from typing import TYPE_CHECKING, Any

from jsonschema.exceptions import SchemaError
from referencing.exceptions import Unresolvable

from . import xref
from .base import Diagnostic, LoadError, display_path
from .globs import Glob, GlobError, first_match
from .schemas import read_frontmatter, validate_schema
from .support_check import _section_lines

if TYPE_CHECKING:
    from .index import Index

_MODULE_METADATA = frozenset({
    "__annotations__", "__builtins__", "__cached__", "__class__", "__dict__", "__doc__",
    "__file__", "__loader__", "__name__", "__package__", "__path__", "__spec__",
})


@dataclass(frozen=True)
class Symbol:
    id: str
    module: Path
    name: str
    feature: str
    scenarios: tuple[str, ...]
    record: Path
    line: int
    lines: tuple[int, int] = (0, 0)  # first and last line of the definition in `module`
    unreferenced: str | None = None  # why no other module, test, or record names it
    term: str = ""  # the term whose identifier is the name (decision 0014)


@dataclass(frozen=True)
class SymbolUse:
    """A registered symbol used inside another module's registered top-level symbol."""
    source: str  # the symbol id whose definition contains the use
    target: str  # the symbol id it uses
    file: Path
    line: int


@dataclass(frozen=True)
class SymbolRegistry:
    records: tuple[Symbol, ...] = ()
    diagnostics: tuple[Diagnostic, ...] = ()
    uses: tuple[SymbolUse, ...] = ()


@dataclass(frozen=True)
class _Parameter:
    name: str
    kind: str
    default: str | None
    annotation: str | None

    @property
    def required(self) -> bool:
        return self.default is None and self.kind not in ("var-positional", "var-keyword")


@dataclass(frozen=True)
class _Definition:
    line: int
    parameters: tuple[_Parameter, ...] = ()
    result: str | None = None
    required: bool = True
    is_class: bool = False
    end: int = 0
    literal: tuple[Any] | None = None  # the one literal a module-level name is assigned, boxed; else None


_Function = ast.FunctionDef | ast.AsyncFunctionDef
_FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
_SCOPES = (ast.ClassDef, ast.Lambda, *_FUNCTIONS, *_COMPREHENSIONS)
_Aliases = dict[str, tuple[str, str]]  # local binding -> (module, class name or empty)
_Tables = dict[str, dict[str, _Definition]]


def _name(path: Path, root: Path) -> str:
    parts = path.relative_to(root).with_suffix("").parts
    if len(parts) > 1 and parts[0] == "src":
        parts = parts[1:]
    if len(parts) > 1 and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _text(node: ast.expr | None) -> str | None:
    return ast.unparse(node) if node is not None else None


def _parameter(arg: ast.arg, kind: str, default: ast.expr | None = None) -> _Parameter:
    return _Parameter(arg.arg, kind, _text(default), _text(arg.annotation))


def _parameters(args: ast.arguments, *, receiver: bool) -> tuple[_Parameter, ...]:
    positional = [*args.posonlyargs, *args.args]
    defaults = [None] * (len(positional) - len(args.defaults)) + args.defaults
    formed = [_parameter(arg, "positional-only" if i < len(args.posonlyargs)
                         else "positional-or-keyword", default)
              for i, (arg, default) in enumerate(zip(positional, defaults))]
    if receiver:
        formed = formed[1:]
    if args.vararg is not None:
        formed.append(_parameter(args.vararg, "var-positional"))
    formed.extend(_parameter(arg, "keyword-only", default)
                  for arg, default in zip(args.kwonlyargs, args.kw_defaults))
    if args.kwarg is not None:
        formed.append(_parameter(args.kwarg, "var-keyword"))
    return tuple(formed)


def _called(node: ast.expr, name: str) -> bool:
    target = node.func if isinstance(node, ast.Call) else node
    return isinstance(target, ast.Name) and target.id == name or (
        isinstance(target, ast.Attribute) and target.attr == name)


def _option(node: ast.expr | None, name: str) -> object:
    if isinstance(node, ast.Call):
        for keyword in node.keywords:
            if keyword.arg == name and isinstance(keyword.value, ast.Constant):
                return keyword.value.value
    return None


def _constructor(cls: ast.ClassDef, methods: dict[str, _Function]) -> tuple[_Parameter, ...]:
    if initializer := methods.get("__init__"):
        return _parameters(initializer.args, receiver=True)
    decorator = next((d for d in cls.decorator_list if _called(d, "dataclass")), None)
    if decorator is None or _option(decorator, "init") is False:
        return ()
    parameters: list[_Parameter] = []
    keyword_only = _option(decorator, "kw_only") is True
    for node in cls.body:
        if not isinstance(node, ast.AnnAssign) or not isinstance(node.target, ast.Name):
            continue
        annotation = node.annotation.value if isinstance(node.annotation, ast.Subscript) else node.annotation
        if _called(annotation, "ClassVar"):
            continue
        if _called(annotation, "KW_ONLY"):
            keyword_only = True
            continue
        field_keyword_only = keyword_only
        default = node.value
        if isinstance(default, ast.Call) and _called(default, "field"):
            if _option(default, "init") is False:
                continue
            explicit = _option(default, "kw_only")
            if explicit is not None:
                field_keyword_only = explicit is True
            default = next((kw.value for kw in default.keywords
                            if kw.arg in ("default", "default_factory")), None)
        kind = "keyword-only" if field_keyword_only else "positional-or-keyword"
        parameters.append(_Parameter(node.target.id, kind, _text(default), _text(node.annotation)))
    return tuple(sorted(parameters, key=lambda parameter: parameter.kind == "keyword-only"))


def _end(node: ast.stmt) -> int:
    return node.end_lineno or node.lineno


_SCALARS = (str, int, float, bool, type(None))


def _literal(node: ast.Assign | ast.AnnAssign) -> tuple[Any] | None:
    """The literal a declarable assignment gives its name, boxed: a scalar, or a tuple or list of scalars."""
    if node.value is None:
        return None
    try:
        value = ast.literal_eval(node.value)
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return None
    if isinstance(value, (tuple, list)):
        value = list(value)
        return (value,) if all(isinstance(item, _SCALARS) for item in value) else None
    return (value,) if isinstance(value, _SCALARS) else None


def _same(declared: Any, literal: Any) -> bool:
    """A record value equals a literal when they have the same JSON type and value: `3` is not `3.0` or `True`."""
    if isinstance(literal, list):
        return (isinstance(declared, list) and len(declared) == len(literal)
                and all(_same(a, b) for a, b in zip(declared, literal)))
    return type(declared) is type(literal) and declared == literal


def _value_diff(definition: _Definition, spec: dict[str, Any]) -> list[str]:
    if "value" not in spec:
        return []
    if definition.literal is None:
        return ["value cannot be declared: the definition is not a module-level name assigned one literal"]
    (literal,) = definition.literal
    if _same(spec["value"], literal):
        return []
    return [f"value is {literal!r} in Python and {spec['value']!r} in the record"]


def _definitions(tree: ast.Module) -> dict[str, _Definition]:
    definitions: dict[str, _Definition] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            definitions[node.name] = _Definition(node.lineno, _parameters(node.args, receiver=False),
                                                 _text(node.returns), not node.name.startswith("_"),
                                                 end=_end(node))
        elif isinstance(node, ast.ClassDef):
            methods = {item.name: item for item in node.body
                       if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))}
            public = not node.name.startswith("_")
            definitions[node.name] = _Definition(node.lineno, _constructor(node, methods), required=public,
                                                 is_class=True, end=_end(node))
            for name, method in methods.items():
                receiver = not any(_called(d, "staticmethod") for d in method.decorator_list)
                definitions[f"{node.name}.{name}"] = _Definition(
                    method.lineno, _parameters(method.args, receiver=receiver), _text(method.returns),
                    public and not name.startswith("_"), end=_end(method))
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    annotation = _text(node.annotation) if isinstance(node, ast.AnnAssign) else None
                    literal = None if target.id in definitions else _literal(node)
                    definitions[target.id] = _Definition(node.lineno, result=annotation, required=False,
                                                         end=_end(node), literal=literal)
        elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name) and node.target.id in definitions:
            definitions[node.target.id] = replace(definitions[node.target.id], literal=None)
    return definitions


def _imported(tree: ast.Module, own: str, pkg: bool, tables: _Tables) -> _Aliases:
    """Module-level import bindings of covered modules (name empty) and their members."""
    aliases: _Aliases = {}
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            target = _absolute_from(node, own, pkg)
            for item in node.names:
                full = f"{target}.{item.name}" if target else item.name
                if full in tables:
                    aliases[item.asname or item.name] = full, ""
                elif item.name in tables.get(target, {}):
                    aliases[item.asname or item.name] = target, item.name
        elif isinstance(node, ast.Import):
            for item in node.names:
                if item.name in tables and (item.asname or "." not in item.name):
                    aliases[item.asname or item.name] = item.name, ""
    return aliases


def _member_uses(tree: ast.Module, aliases: _Aliases) -> Iterator[tuple[str, str, str, int]]:
    """(enclosing top-level name, module, member, line) for each imported member a definition reads.

    Only module-level imports count, and a local name that shadows one is not told
    apart: this feeds derived feature interactions, not a diagnostic.
    """
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names = [node.name]
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = [t.id for t in targets if isinstance(t, ast.Name)]
        else:
            continue
        for inner in ast.walk(node):
            if isinstance(inner, ast.Name) and (bound := aliases.get(inner.id)) and bound[1]:
                yield from ((name, *bound, inner.lineno) for name in names)
            elif (isinstance(inner, ast.Attribute) and isinstance(inner.value, ast.Name)
                  and (bound := aliases.get(inner.value.id)) and not bound[1]):
                yield from ((name, bound[0], inner.attr, inner.lineno) for name in names)


def _display(path: Path, root: Path, line: int = 0) -> str:
    relative = display_path(path, root)
    return f"{relative}:{line}" if line else relative


def _signature_diff(definition: _Definition, params: Any, result: Any) -> list[str]:
    if not isinstance(params, dict) or params.get("type") != "object":
        return ["params must be an object schema"]
    properties = params.get("properties")
    if not isinstance(properties, dict):
        return ["params must declare properties"]
    expected = [parameter.name for parameter in definition.parameters]
    if list(properties) != expected:
        return [f"parameters are {expected!r} in Python and {list(properties)!r} in the contract"]
    required = {parameter.name for parameter in definition.parameters if parameter.required}
    if set(params.get("required", [])) != required:
        return [f"required parameters must be {sorted(required)!r}"]
    differences = []
    for parameter in definition.parameters:
        contract = properties[parameter.name]
        if not isinstance(contract, dict):
            differences.append(f"{parameter.name} must have a parameter schema")
            continue
        for key, actual in (("kind", parameter.kind), ("default", parameter.default),
                            ("type", parameter.annotation)):
            declared = contract.get(f"x-python-{key}")
            if actual != declared:
                differences.append(f"{parameter.name} {key} is {actual!r} in Python and {declared!r} in the contract")
    declared_result = result.get("x-python-type") if isinstance(result, dict) else None
    if definition.result != declared_result:
        differences.append(f"result type is {definition.result!r} in Python and {declared_result!r} in the contract")
    return differences


def _record(root: Path, path: Path, module: str, name: str, spec: Any, line: int,
            definition: _Definition, diagnostics: list[Diagnostic]) -> Symbol | None:
    expected_id = f"symbol:{module}.{name}"
    source = _display(path, root, definition.line)
    sidecar = path.with_suffix(".md")
    if not isinstance(spec, dict):
        diagnostics.append(Diagnostic("E009", f"{expected_id}: expected a symbol record mapping", sidecar, line))
        return None
    if spec.get("id") != expected_id:
        diagnostics.append(Diagnostic("E010", f"Symbol {name} must use ID {expected_id}", sidecar, line))
        return None
    for key in ("params", "result", "errors"):
        contract = spec.get(key)
        if not isinstance(contract, (dict, bool)):
            diagnostics.append(Diagnostic("E009", f"{expected_id} {key}: expected a JSON Schema", sidecar, line))
            return None
        try:
            validate_schema(contract)
        except (SchemaError, ValueError, TypeError, Unresolvable, RecursionError) as exc:
            reason = exc.message if isinstance(exc, SchemaError) else str(exc)
            diagnostics.append(Diagnostic("E009", f"{expected_id} {key}: {reason}", sidecar, line))
            return None
    differences = _signature_diff(definition, spec["params"], spec["result"]) + _value_diff(definition, spec)
    if differences:
        contract = _display(sidecar, root, line)
        diagnostics.append(Diagnostic("E010", f"{source} differs from {contract}: " + "; ".join(differences),
                                      path, definition.line))
        return None
    feature, scenarios = spec.get("feature"), spec.get("scenarios")
    if not isinstance(feature, str) or not isinstance(scenarios, list) or not all(
        isinstance(scenario, str) for scenario in scenarios
    ):
        diagnostics.append(Diagnostic("E009", f"{expected_id}: expected a feature name and scenario list",
                                      sidecar, line))
        return None
    unreferenced, term = spec.get("unreferenced"), spec.get("term")
    return Symbol(expected_id, path, name, feature, tuple(scenarios), sidecar, line,
                  (definition.line, definition.end),
                  unreferenced.strip() or None if isinstance(unreferenced, str) else None,
                  term if isinstance(term, str) else "")


def _read_module(index: Index, path: Path, definitions: dict[str, _Definition],
                 diagnostics: list[Diagnostic]) -> tuple[set[str], list[Symbol]]:
    sidecar = path.with_suffix(".md")
    try:
        if not sidecar.resolve().is_relative_to(index.config.root):
            raise ValueError("symbol sidecar resolves outside the repository")
        data, frontmatter = read_frontmatter(sidecar, index)
        symbols = data["symbols"]
        if not isinstance(symbols, dict):
            raise TypeError("symbols must be a mapping")
    except (LoadError, OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        diagnostics.append(Diagnostic("E009", f"Cannot read symbol records for {_display(path, index.config.root)}: {exc}",
                                      sidecar))
        return set(), []
    for name, definition in definitions.items():
        if definition.required and name not in symbols:
            diagnostics.append(Diagnostic("E010", f"Public symbol {name} has no record in "
                                          f"{_display(sidecar, index.config.root)}", path, definition.line))
    records: list[Symbol] = []
    registered: set[str] = set()
    module = _name(path, index.config.root)
    for name, spec in sorted(symbols.items()):
        line = xref.line_of(frontmatter, ("symbols", name))
        if name not in definitions:
            diagnostics.append(Diagnostic("E010", f"Symbol record {name} has no definition in "
                                          f"{_display(path, index.config.root)}", sidecar, line))
            continue
        if isinstance(spec, dict) and spec.get("id") == f"symbol:{module}.{name}":
            registered.add(name)
        if record := _record(index.config.root, path, module, name, spec, line,
                             definitions[name], diagnostics):
            records.append(record)
    return registered, records


def _absolute_from(node: ast.ImportFrom, own: str, pkg: bool) -> str:
    if not node.level:
        return node.module or ""
    parent = own if pkg else own.rpartition(".")[0]
    try:
        return resolve_name("." * node.level + (node.module or ""), parent)
    except ImportError:
        return ""


def _access(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and (base := _access(node.value)):
        return f"{base}.{node.attr}"
    return ""


def _scope_nodes(nodes: Iterable[ast.AST]) -> Iterator[ast.AST]:
    for node in nodes:
        children: Iterator[ast.AST]
        if isinstance(node, _FUNCTIONS):
            yield from _scope_nodes([*node.decorator_list, node.args])
            if node.returns is not None:
                yield from _scope_nodes([node.returns])
        elif isinstance(node, ast.ClassDef):
            yield from _scope_nodes([*node.decorator_list, *node.bases, *node.keywords])
        elif isinstance(node, ast.Lambda):
            yield from _scope_nodes([node.args])
        elif isinstance(node, _COMPREHENSIONS):
            yield from _scope_nodes([node.generators[0].iter])
        yield node
        if isinstance(node, _SCOPES):
            continue
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
            if node.value is not None:
                yield from _scope_nodes([node.value])
            children = (child for child in ast.iter_child_nodes(node) if child is not node.value)
        elif isinstance(node, (ast.For, ast.AsyncFor)):
            children = iter([node.iter, node.target, *node.body, *node.orelse])
        else:
            children = ast.iter_child_nodes(node)
        yield from _scope_nodes(children)


def _scope_body(scope: ast.AST) -> Iterable[ast.AST]:
    if isinstance(scope, (ast.Module, ast.ClassDef, *_FUNCTIONS)):
        return scope.body
    if isinstance(scope, ast.Lambda):
        return [scope.body]
    if isinstance(scope, _COMPREHENSIONS):
        nodes: list[ast.AST] = []
        for index, generator in enumerate(scope.generators):
            if index:
                nodes.append(generator.iter)
            nodes.extend([generator.target, *generator.ifs])
        nodes.extend([scope.key, scope.value] if isinstance(scope, ast.DictComp) else [scope.elt])
        return nodes
    raise TypeError(f"Unexpected Python scope: {type(scope).__name__}")


def _binding(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
        return node.id
    if isinstance(node, (ast.ClassDef, *_FUNCTIONS, ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
        return node.name
    if isinstance(node, ast.MatchMapping):
        return node.rest
    return None


def _clear(aliases: _Aliases, name: str) -> None:
    for alias in list(aliases):
        if alias.partition(".")[0] == name:
            del aliases[alias]


def _locals(scope: ast.AST, nodes: list[ast.AST]) -> set[str]:
    local: set[str] = set()
    outer: set[str] = set()
    if isinstance(scope, (ast.Lambda, *_FUNCTIONS)):
        local.update(arg.arg for arg in ast.iter_child_nodes(scope.args) if isinstance(arg, ast.arg))
    for node in nodes:
        if name := _binding(node):
            local.add(name)
        elif isinstance(node, ast.Import):
            local.update(item.asname or item.name.partition(".")[0] for item in node.names)
        elif isinstance(node, ast.ImportFrom):
            local.update(item.asname or item.name for item in node.names)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            outer.update(node.names)
    return local - outer


def _qualified_use(node: ast.Attribute, aliases: _Aliases,
                   tables: _Tables) -> tuple[str, str] | None:
    access = _access(node.value)
    if f"{access}.{node.attr}" in aliases:
        return None  # This attribute is itself an imported module.
    if bound := aliases.get(access):
        module, name = bound
        if module not in tables:
            return None
        if not name:
            return module, node.attr
        member = f"{name}.{node.attr}"
        return (module, member) if member in tables[module] else None
    prefix, _, name = access.rpartition(".")
    if bound := aliases.get(prefix):
        module, parent = bound
        member = f"{name}.{node.attr}"
        definition = tables.get(module, {}).get(name)
        if not parent and definition is not None and definition.is_class and member in tables[module]:
            return module, member
    return None


def _uses(path: Path, own: str, scope: ast.AST, tables: _Tables,
          inherited: _Aliases | None = None) -> Iterator[tuple[str, str, int]]:
    nodes = list(_scope_nodes(_scope_body(scope)))
    aliases = dict(inherited or {})
    if isinstance(scope, (ast.Lambda, *_FUNCTIONS, *_COMPREHENSIONS)):
        for name in _locals(scope, nodes):
            _clear(aliases, name)
    deferred = []
    for node in nodes:
        if isinstance(node, ast.Import):
            for item in node.names:
                root = item.asname or item.name.partition(".")[0]
                if item.asname or (root in aliases and aliases[root] != (root, "")):
                    _clear(aliases, root)
                if item.asname:
                    aliases[item.asname] = item.name, ""
                    continue
                module = item.name
                while module:
                    aliases[module] = module, ""
                    module = module.rpartition(".")[0]
        elif isinstance(node, ast.ImportFrom):
            target = _absolute_from(node, own, path.name == "__init__.py")
            for item in node.names:
                if item.name == "*":
                    continue
                full = f"{target}.{item.name}" if target else item.name
                alias = item.asname or item.name
                _clear(aliases, alias)
                definition = tables.get(target, {}).get(item.name)
                if target != own and definition is not None and definition.is_class:
                    yield target, item.name, node.lineno
                    aliases[alias] = target, item.name
                elif full in tables and full != own:
                    aliases[alias] = full, ""
                elif target in tables and target != own:
                    yield target, item.name, node.lineno
        elif isinstance(node, ast.Attribute) and (use := _qualified_use(node, aliases, tables)):
            module, name = use
            yield module, name, node.lineno
        elif isinstance(node, _FUNCTIONS):
            deferred.append(node)
        elif isinstance(node, (ast.ClassDef, ast.Lambda, *_COMPREHENSIONS)):
            yield from _uses(path, own, node, tables, aliases)
        if bound_name := _binding(node):
            _clear(aliases, bound_name)
    for node in deferred:
        # Function bodies resolve enclosing names at call time. A class body is
        # not a lexical scope for its methods.
        yield from _uses(path, own, node, tables, inherited if isinstance(scope, ast.ClassDef) else aliases)


def _walk(globs: tuple[Glob, ...], diagnostics: list[Diagnostic],
          index: Index) -> list[Path]:
    paths: set[Path] = set()
    for pattern in globs:
        try:
            for path in pattern.walk(index.config.ignore, index=index):
                if first_match(index.config.ignore, path) is not None or not path.is_file():
                    continue
                if path.resolve().is_relative_to(index.config.root):
                    paths.add(path)
                elif path.suffix == ".py" and first_match(index.config.symbol_coverage, path) is not None:
                    diagnostics.append(Diagnostic("E010", "Covered Python module resolves outside the repository",
                                                  path))
        except GlobError as exc:
            diagnostics.append(Diagnostic("E010", f"Cannot scan symbol coverage: {exc}", index.config.root / "ubiq.yaml"))
    return sorted(paths)


def _check_orphan_records(index: Index, diagnostics: list[Diagnostic]) -> None:
    for sidecar in _walk((Glob.parse("**/*.md", index.config.root),), diagnostics, index):
        source = sidecar.with_suffix(".py")
        if first_match(index.config.symbol_coverage, source) is None or source.is_file():
            continue
        try:
            data, _ = read_frontmatter(sidecar, index)
        except LoadError:
            continue  # only a recognizable symbol sidecar is in scope here
        if "symbols" in data:
            diagnostics.append(Diagnostic("E010", f"Symbol sidecar has no module at "
                                          f"{_display(source, index.config.root)}", sidecar))


_SYMBOL_ID = re.compile(r"symbol:[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+")
_SCRIPT = re.compile(r"""^\s*(?:"[^"]+"|'[^']+'|[\w.-]+)\s*=\s*["']([\w.]+):([\w.]+)""")


def _scripts(index: Index) -> set[tuple[str, str]]:
    """The (module, name) of each entry point in pyproject.toml's `[project.scripts]`."""
    path = index.config.root / "pyproject.toml"
    text = index.entry(path).text if path.is_file() else ""
    if isinstance(text, LoadError):
        return set()
    return {(match[1], match[2]) for line in _section_lines(text, "project.scripts")
            if (match := _SCRIPT.match(line))}


def _commands(tree: ast.Module) -> set[str]:
    """Names a module puts in its CLI command table: `parser.set_defaults(fn=name)`."""
    return {keyword.value.id for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr == "set_defaults"
            for keyword in node.keywords if isinstance(keyword.value, ast.Name)}


def _unresolved_uses(path: Path, own: str, tree: ast.Module, tables: _Tables) -> Iterator[tuple[str, str]]:
    """Uses that `_uses` cannot resolve, as (module, name): a bare name under
    `from covered import *`, and each attribute name, with an empty module, for a method
    called through an instance. Matching a method by its name alone over-counts when two
    classes share a method name; telling them apart would need type inference."""
    starred = [target for node in tree.body if isinstance(node, ast.ImportFrom)  # only legal at module level
               and any(item.name == "*" for item in node.names)
               and (target := _absolute_from(node, own, path.name == "__init__.py")) in tables
               and target != own]
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            yield "", node.attr
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            yield from ((target, node.id) for target in starred if node.id in tables[target])


def _unreferenced(index: Index, tables: _Tables,
                  trees: dict[Path, ast.Module], records: list[Symbol], referenced: set[tuple[str, str]],
                  attributes: dict[str, set[str]], documents: Iterable[Path]) -> list[Diagnostic]:
    """W020 for each public symbol with a record that no other module, test, or record names.

    A record names a symbol by its ID; the symbol's own sidecar does not count, as the
    defining module's own code does not. Entry points need no reason: `[project.scripts]`,
    the CLI command table, and plugin hooks (`pytest_*`). Any other symbol is exempt when its
    record's `unreferenced` field says why."""
    mentioned: dict[str, set[Path]] = {}  # symbol ID -> the documents that name it
    for document in documents:
        text = index.entry(document).text
        if not isinstance(text, LoadError):
            for ident in _SYMBOL_ID.findall(text):
                mentioned.setdefault(ident, set()).add(document.resolve())
    scripts = _scripts(index)
    commands = {path: _commands(tree) for path, tree in trees.items()}
    diagnostics: list[Diagnostic] = []
    for record in records:
        module = _name(record.module, index.config.root)
        definition = tables[module][record.name]
        method = record.name.rpartition(".")[2]
        if (not definition.required or record.unreferenced
                or mentioned.get(record.id, set()) - {record.record.resolve()}
                or (module, record.name) in referenced or ("." in record.name and attributes.get(method, set()) - {module})
                or (module, record.name) in scripts or record.name.startswith("pytest_")
                or record.name in commands.get(record.module, ())):
            continue
        diagnostics.append(Diagnostic(
            "W020", f"Public symbol {module}.{record.name} has no reference in another module, a test, "
            f"or a record; make it private, or say why in its record's unreferenced field "
            f"({_display(record.record, index.config.root, record.line)})", record.module, definition.line))
    return diagnostics


def load_symbols(index: Index,
                 documents: Iterable[Path] | None = None, *, records_only: bool = False) -> SymbolRegistry:
    """Return the checked records for covered modules and diagnostics from static inspection.

    Sources and sidecars are read and parsed through `index`.
    With `documents`, the records to search for symbol IDs, it also reports W020.
    With `records_only`, it stops once the records are read: the registry has no uses, and
    its diagnostics are only those of reading the sources and sidecars. That skips the
    analysis of how each module uses the others, the most of the time."""
    if not index.config.symbol_coverage:
        return SymbolRegistry()
    diagnostics: list[Diagnostic] = []
    records: list[Symbol] = []
    names: dict[str, set[str]] = {}
    tables: _Tables = {}
    trees: dict[Path, ast.Module] = {}
    _check_orphan_records(index, diagnostics)
    for path in _walk((Glob.parse("**/*.py", index.config.root),), diagnostics, index):
        covered = first_match(index.config.symbol_coverage, path) is not None
        tree = index.entry(path).syntax
        if isinstance(tree, LoadError):
            if covered:
                cause = tree.__cause__
                line = cause.lineno or 0 if isinstance(cause, SyntaxError) else 0
                diagnostics.append(Diagnostic("E010", f"Cannot inspect Python symbols: {tree}", path, line))
            continue
        trees[path] = tree
        if covered:
            name = _name(path, index.config.root)
            if name in names:
                diagnostics.append(Diagnostic("E010", f"Multiple covered modules use the name {name}", path))
                continue
            try:
                definitions = _definitions(tree)
            except RecursionError:
                diagnostics.append(Diagnostic("E010", "Python source is too deeply nested to inspect signatures",
                                              path))
                continue
            tables[name] = definitions
            names[name], found = _read_module(index, path, definitions, diagnostics)
            records.extend(found)

    if records_only:
        return SymbolRegistry(tuple(sorted(records, key=lambda record: record.id)), tuple(diagnostics))
    ids = {record.id for record in records}
    used: set[SymbolUse] = set()
    referenced: set[tuple[str, str]] = set()
    attributes: dict[str, set[str]] = {}  # attribute name -> the modules that access it
    for path, tree in trees.items():
        own = _name(path, index.config.root)
        try:
            uses = set(_uses(path, own, tree, tables))
            for target, name in _unresolved_uses(path, own, tree, tables) if documents is not None else ():
                if target:
                    referenced.add((target, name))
                else:
                    attributes.setdefault(name, set()).add(own)
        except RecursionError:
            if first_match(index.config.symbol_coverage, path) is not None:
                diagnostics.append(Diagnostic("E010", "Python source is too deeply nested to inspect symbol uses",
                                              path))
            continue
        for target, name, line in sorted(uses, key=lambda item: (item[2], item)):
            if target == own or (name in _MODULE_METADATA and name not in tables[target]):
                continue
            referenced.add((target, name))
            if name not in names[target]:
                diagnostics.append(Diagnostic("E010", f"Unregistered symbol {target}.{name} used from {own}",
                                              path, line))
        if own in names:
            aliases = _imported(tree, own, path.name == "__init__.py", tables)
            for enclosing, target, name, line in _member_uses(tree, aliases):
                source, used_id = f"symbol:{own}.{enclosing}", f"symbol:{target}.{name}"
                if target != own and source in ids and used_id in ids:
                    used.add(SymbolUse(source, used_id, path, line))
    if documents is not None:
        diagnostics.extend(_unreferenced(index, tables, trees, records, referenced, attributes,
                                         documents))
    return SymbolRegistry(tuple(sorted(records, key=lambda record: record.id)), tuple(diagnostics),
                          tuple(sorted(used, key=lambda use: (use.source, use.target, str(use.file), use.line))))
