"""Draw the import hierarchy of the modules in src/ubiq as a Mermaid flowchart.

Each `.py` file under the package, in a subpackage too, is one node, named by its
dotted path below `src/ubiq`; a subpackage's modules are drawn in one box. An arrow `a --> b` means that
`a` imports `b` when `a` loads. An import that a longer path of load-time imports
already implies is left out, so the chart shows the hierarchy and not every edge.
A dashed arrow is an import inside a function: it runs on call and can point back up
the hierarchy. Imports under `if TYPE_CHECKING:` never run and are not drawn.

It also keeps the list of packages in docs/architecture.md: one line for each
subpackage of `src/ubiq`, with the first paragraph of its `__init__.py` docstring.

Run with no arguments to rewrite both blocks, and with `--check` to fail when
either differs from the code.
"""

import argparse
import ast
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "src/ubiq"
DOC = "docs/module-map.md"
BEGIN = "<!-- ubiq:module-map -->"
END = "<!-- /ubiq:module-map -->"
BLOCK = re.compile(rf"^{re.escape(BEGIN)}\n.*?^{re.escape(END)}$", re.MULTILINE | re.DOTALL)
ARCHITECTURE = "docs/architecture.md"
PACKAGES_BEGIN = "<!-- ubiq:packages -->"
PACKAGES_END = "<!-- /ubiq:packages -->"
PACKAGES = re.compile(rf"^{re.escape(PACKAGES_BEGIN)}\n.*?^{re.escape(PACKAGES_END)}$", re.MULTILINE | re.DOTALL)
# The modules a check loads in order: configuration, vocabulary, records and schemas, then the build.
CORE = ("config", "glossary", "records", "schemas", "build")
COMMAND = "python scripts/module_map.py"


@dataclass(frozen=True)
class Imports:
    modules: tuple[str, ...]
    eager: frozenset[tuple[str, str]]   # (importer, imported) at load time
    lazy: frozenset[tuple[str, str]]    # (importer, imported) inside a function


def _targets(module: str, node: ast.ImportFrom, modules: set[str]) -> set[str]:
    """The package modules that a relative import in `module` names, as dotted paths."""
    base = module.split(".")[:-node.level]
    if not node.level or node.level > module.count(".") + 1:
        return set()
    stem = ".".join([*base, *(node.module or "").split(".")]).strip(".")
    if stem in modules:
        return {stem}
    return {name for name in (f"{stem}.{alias.name}".strip(".") for alias in node.names) if name in modules}


def _type_checking(node: ast.If) -> bool:
    test = node.test
    return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
        isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING")


def read_imports(package: Path) -> Imports:
    """Every relative import between the modules of `package` and its subpackages, by when it runs."""
    modules = sorted(path.relative_to(package).with_suffix("").as_posix().replace("/", ".")
                     for path in package.rglob("*.py") if path.stem != "__init__")
    known = set(modules)
    eager: set[tuple[str, str]] = set()
    lazy: set[tuple[str, str]] = set()

    def visit(module: str, node: ast.AST, in_function: bool) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.If) and _type_checking(child):
                for branch in child.orelse:
                    visit(module, branch, in_function)
                continue
            if isinstance(child, ast.ImportFrom):
                found = lazy if in_function else eager
                found.update((module, target) for target in _targets(module, child, known) - {module})
            visit(module, child, in_function or isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)))

    for module in modules:
        path = package / f"{module.replace('.', '/')}.py"
        visit(module, ast.parse(path.read_text(encoding="utf-8"), str(path)), False)
    return Imports(tuple(modules), frozenset(eager), frozenset(lazy - eager))


def reachable(edges: frozenset[tuple[str, str]], start: str) -> set[str]:
    """The modules that `start` loads, directly or through other modules."""
    found: set[str] = set()
    pending = [start]
    while pending:
        current = pending.pop()
        for source, target in edges:
            if source == current and target not in found:
                found.add(target)
                pending.append(target)
    return found


def hierarchy(imports: Imports) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """The load-time imports no longer path implies, and the call-time imports load time does not cover."""
    reach = {module: reachable(imports.eager, module) for module in imports.modules}
    if cycle := sorted(module for module in imports.modules if module in reach[module]):
        raise ValueError(f"load-time import cycle through {', '.join(cycle)}")
    direct = sorted((source, target) for source, target in imports.eager
                    if not any(target in reach[other] for s, other in imports.eager
                               if s == source and other != target))
    deferred = sorted((source, target) for source, target in imports.lazy if target not in reach[source])
    return direct, deferred


def _id(module: str) -> str:
    return f"m_{module.replace('.', '_')}"


def diagram(imports: Imports) -> list[str]:
    direct, deferred = hierarchy(imports)
    core = [module for module in CORE if module in imports.modules]
    importers = {source for source, _ in imports.eager | imports.lazy}
    leaves = [module for module in imports.modules if module not in importers]
    lines = [
        "flowchart TD",
        "  accTitle: Which ubiq modules import which?",
        "  accDescr {",
        f"    {len(imports.modules)} modules in src/ubiq. A solid arrow from a to b means a imports b when it loads.",
        "    An import that a longer path of solid arrows implies is left out.",
        "    A dashed arrow is an import inside a function, which runs when the function is called.",
        f"    The core load path is {', '.join(core)}." if core else "    No core module is present.",
        f"    These modules import no other ubiq module: {', '.join(leaves)}.",
        "  }",
    ]
    for package in sorted({module.rpartition(".")[0] for module in imports.modules}):
        nodes = [f'  {_id(module)}["{module}"]' for module in imports.modules if module.rpartition(".")[0] == package]
        lines += [f"  subgraph {package}", *(f"  {node}" for node in nodes), "  end"] if package else nodes
    lines += [f"  {_id(source)} --> {_id(target)}" for source, target in direct]
    lines += [f"  {_id(source)} -.-> {_id(target)}" for source, target in deferred]
    if core:
        lines += ["  classDef core stroke-width:3px", f"  class {','.join(_id(m) for m in core)} core"]
    return lines


def package_lines(package: Path) -> list[str]:
    """One list item for each subpackage of `package`: its link, and its `__init__.py` docstring."""
    lines = []
    for init in sorted(package.glob("*/__init__.py")):
        doc = ast.get_docstring(ast.parse(init.read_text(encoding="utf-8"), str(init)))
        if not doc:
            raise ValueError(f"{init.relative_to(package.parent.parent)}: the package has no docstring")
        lines.append(f"- [`{init.parent.name}`](../{PACKAGE}/{init.parent.name}): {' '.join(doc.split())}")
    return lines


def _regenerate(root: Path, name: str, pattern: re.Pattern[str], begin: str, end: str,
                body: list[str]) -> tuple[Path, str]:
    doc = root / name
    block = "\n".join([begin, *body, end])
    result, count = pattern.subn(lambda _: block, doc.read_text(encoding="utf-8"))
    if count != 1:
        raise ValueError(f"{name}: expected exactly one {begin} block")
    return doc, result


def render(root: Path) -> tuple[Path, str]:
    """The document that holds the module map, and its text with the map regenerated."""
    body = ["```mermaid", *diagram(read_imports(root / PACKAGE)), "```"]
    return _regenerate(root, DOC, BLOCK, BEGIN, END, body)


def render_all(root: Path) -> list[tuple[Path, str]]:
    """Each generated document and its regenerated text; the architecture page only when it exists."""
    found = [render(root)]
    if (root / ARCHITECTURE).exists():
        found.append(_regenerate(root, ARCHITECTURE, PACKAGES, PACKAGES_BEGIN, PACKAGES_END,
                                 package_lines(root / PACKAGE)))
    return found


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="fail when a committed block differs from the code; write nothing")
    args = parser.parse_args(argv)
    try:
        documents = render_all(root.resolve())
    except (OSError, SyntaxError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    status = 0
    for doc, text in documents:
        name = doc.relative_to(root.resolve()).as_posix()
        if doc.read_text(encoding="utf-8") == text:
            print(f"{name}: current")
        elif args.check:
            print(f"{name}: stale generated block; run {COMMAND}")
            status = 1
        else:
            doc.write_text(text, encoding="utf-8")
            print(f"{name}: updated")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
