"""Report defunctionalization opportunities in src/ubiq: code that picks among a closed set.

Code that chooses among a closed set of outcomes (a table of functions, a chain of
string comparisons, a lambda that returns a field or None) could often be plain data
that one function interprets. For ubiq the best home for such data is a Markdown
record's frontmatter, which `ubiq check` validates. This detector lists candidates so
the no-code-spec goal keeps finding new ones. It is advisory: a hit is a lead to read,
not a defect.

Reason codes:
  FUNC_TABLE      module-level tuple, list, set or dict of module functions or lambdas
  FUNC_ROW_CALL   module-level collection of calls (e.g. `Policy(...)`) whose arguments name functions
  LAMBDA_OR_NONE  lambda whose body is a conditional that yields a field or None
  STR_CHAIN       if/elif chain, or run of sibling ifs, of 3+ branches on one subject vs. literals
  STR_DICT_FUNC   dict that maps string literals to functions or lambdas
  CALLABLE_PARAM  `Callable` parameter that every call site fills from a small set of functions

Mark a reviewed hit that is not an opportunity with `# defunc: ok` on its first line.
Run `python scripts/defunc_candidates.py [--json] [--max N] [PATH ...]` (default src/ubiq).
Exit status is 0 unless `--max N` is given and the count exceeds N.
"""

import argparse
import ast
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATH = "src/ubiq"
MIN_BRANCHES = 3        # an if/elif chain shorter than this is ordinary control flow
MIN_CALLABLES = 2       # a dict or a Callable parameter needs this many functions to count
MIN_ROWS = 3            # a tuple, list or row collection needs this many
MAX_ARG_SET = 6         # a Callable parameter fed from more distinct functions than this is open-ended
SNIPPET = 90
SUPPRESS = "defunc: ok"


@dataclass(frozen=True)
class Hit:
    path: str
    line: int
    code: str
    snippet: str


def _snippet(node: ast.AST) -> str:
    text = " ".join(ast.unparse(node).split())
    return text if len(text) <= SNIPPET else text[:SNIPPET - 3] + "..."


def _function_names(tree: ast.Module) -> set[str]:
    return {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def _is_callable_value(node: ast.AST, functions: set[str]) -> bool:
    return isinstance(node, ast.Lambda) or (isinstance(node, ast.Name) and node.id in functions)


def _leaves(node: ast.AST) -> list[ast.AST]:
    """The elements of a collection, looking through tuples that pair a key with a value."""
    if isinstance(node, ast.Dict):
        return [value for value in node.values]
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return list(node.elts)
    return [node]


def _flat(node: ast.AST) -> list[ast.AST]:
    """Every leaf of a collection, descending into nested tuples and lists."""
    out: list[ast.AST] = []
    for item in _leaves(node):
        if isinstance(item, (ast.Tuple, ast.List)):
            out += _flat(item)
        else:
            out.append(item)
    return out


def _module_assigned_value(stmt: ast.stmt) -> ast.expr | None:
    if isinstance(stmt, ast.Assign):
        return stmt.value
    if isinstance(stmt, ast.AnnAssign):
        return stmt.value
    return None


def _str_keyed(node: ast.Dict) -> bool:
    return len(node.keys) > 0 and all(isinstance(k, ast.Constant) and isinstance(k.value, str) for k in node.keys)


def _table_hits(tree: ast.Module, functions: set[str]) -> list[tuple[ast.AST, str]]:
    """FUNC_TABLE and FUNC_ROW_CALL: module-level collections of functions or of rows that name them."""
    hits: list[tuple[ast.AST, str]] = []
    for stmt in tree.body:
        value = _module_assigned_value(stmt)
        if not isinstance(value, (ast.Tuple, ast.List, ast.Set, ast.Dict)):
            continue
        if isinstance(value, ast.Dict) and _str_keyed(value):
            continue    # reported by STR_DICT_FUNC
        leaves = _flat(value)
        callables = [leaf for leaf in leaves if _is_callable_value(leaf, functions)]
        floor = MIN_CALLABLES if isinstance(value, ast.Dict) else MIN_ROWS   # a pair of functions is not a table
        if len(callables) >= floor and len(callables) * 2 >= len(leaves):
            hits.append((stmt, "FUNC_TABLE"))
            continue
    return hits


def _names_function(call: ast.Call, functions: set[str]) -> bool:
    """Whether a row passes a function by name, directly or as the argument of a combinator call."""
    for arg in [*call.args, *(k.value for k in call.keywords)]:
        if _is_callable_value(arg, functions):
            return True
        if isinstance(arg, ast.Call) and _call_name(arg) in functions and _names_function(arg, functions):
            return True
    return False


def _row_hits(tree: ast.Module, functions: set[str]) -> list[tuple[ast.AST, str]]:
    """FUNC_ROW_CALL: a module-level statement that builds 3+ rows of one constructor, most naming functions.

    Rows sit in a tuple or list, directly or as the iterable of a comprehension.
    """
    hits: list[tuple[ast.AST, str]] = []
    for stmt in tree.body:
        if not isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            continue
        for node in ast.walk(stmt):
            if not isinstance(node, (ast.Tuple, ast.List)):
                continue
            rows = [e for e in node.elts if isinstance(e, ast.Call)]
            with_functions = [row for row in rows if _names_function(row, functions)]
            if len(with_functions) >= MIN_ROWS and len(with_functions) * 2 >= len(node.elts):
                hits.append((stmt, "FUNC_ROW_CALL"))
                break
    return hits


def _none(node: ast.AST) -> bool:
    return isinstance(node, ast.Constant) and node.value is None


def _lambda_hits(tree: ast.Module) -> list[tuple[ast.AST, str]]:
    hits: list[tuple[ast.AST, str]] = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Lambda) and isinstance(node.body, ast.IfExp)):
            continue
        body = node.body
        if _none(body.orelse) != _none(body.body) and any(
                isinstance(n, ast.Attribute) for n in ast.walk(body.orelse if _none(body.body) else body.body)):
            hits.append((node, "LAMBDA_OR_NONE"))
    return hits


def _literal(node: ast.AST) -> bool:
    """A string, or an UPPER_CASE or Enum.MEMBER name that stands for a closed-set value."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str)
    if isinstance(node, ast.Attribute):
        return isinstance(node.value, ast.Name) and node.attr.isupper()
    return isinstance(node, ast.Name) and node.id.isupper() and len(node.id) > 1


def _subject(test: ast.expr) -> str | None:
    """The dumped name or attribute compared to literals by `test`, or None."""
    if not (isinstance(test, ast.Compare) and len(test.ops) == 1):
        return None
    left, op, right = test.left, test.ops[0], test.comparators[0]
    if isinstance(op, (ast.Eq, ast.Is)):
        pairs = [(left, right), (right, left)]
    elif isinstance(op, ast.In) and isinstance(right, (ast.Tuple, ast.Set, ast.List)):
        pairs = [(left, right)]
    else:
        return None
    for subject, other in pairs:
        if not isinstance(subject, (ast.Name, ast.Attribute)) or _literal(subject):
            continue
        members = other.elts if isinstance(other, (ast.Tuple, ast.Set, ast.List)) else [other]
        if members and all(_literal(m) for m in members):
            return ast.dump(subject)
    return None


def _branch_subjects(chain: list[ast.If]) -> list[str | None]:
    return [_subject(branch.test) for branch in chain]


def _chain_hits(tree: ast.Module) -> list[tuple[ast.AST, str]]:
    hits: list[tuple[ast.AST, str]] = []
    seen_in_chain: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and id(node) not in seen_in_chain:
            chain = [node]
            while len(chain[-1].orelse) == 1 and isinstance(chain[-1].orelse[0], ast.If):
                chain.append(chain[-1].orelse[0])
            seen_in_chain.update(id(branch) for branch in chain)
            subjects = _branch_subjects(chain)
            if len(chain) >= MIN_BRANCHES and subjects[0] is not None and len(set(subjects)) == 1:
                hits.append((node, "STR_CHAIN"))
        # Sibling `if x == "a": return ...` statements read the same as an elif chain.
        for field in ("body", "orelse", "finalbody"):
            stmts = getattr(node, field, None)
            if not isinstance(stmts, list):
                continue
            run: list[ast.If] = []
            for stmt in [*stmts, None]:
                if isinstance(stmt, ast.If) and not stmt.orelse and _subject(stmt.test) is not None and (
                        not run or _subject(run[0].test) == _subject(stmt.test)):
                    run.append(stmt)
                    continue
                if len(run) >= MIN_BRANCHES:
                    hits.append((run[0], "STR_CHAIN"))
                seen_in_chain.update(id(branch) for branch in run)
                run = [stmt] if (isinstance(stmt, ast.If) and not stmt.orelse and _subject(stmt.test) is not None) else []
        if isinstance(node, ast.Match) and len(node.cases) >= MIN_BRANCHES and sum(
                isinstance(case.pattern, (ast.MatchValue, ast.MatchOr))
                for case in node.cases) >= MIN_BRANCHES:
            hits.append((node, "STR_CHAIN"))
    return hits


def _dict_hits(tree: ast.Module, functions: set[str]) -> list[tuple[ast.AST, str]]:
    hits: list[tuple[ast.AST, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict) and _str_keyed(node):
            count = sum(_is_callable_value(v, functions) for v in node.values)
            if count >= MIN_CALLABLES and count * 2 >= len(node.values):
                hits.append((node, "STR_DICT_FUNC"))
    return hits


def _is_callable_annotation(node: ast.AST | None) -> bool:
    if node is None:
        return False
    return any(
        (isinstance(n, ast.Name) and n.id == "Callable") or (isinstance(n, ast.Attribute) and n.attr == "Callable")
        or (isinstance(n, ast.Constant) and isinstance(n.value, str) and "Callable" in n.value)
        for n in ast.walk(node))


def _callable_params(trees: dict[str, ast.Module]) -> dict[str, list[tuple[str, int, str, int]]]:
    """Function name -> (path, line, parameter, position) for each Callable-annotated parameter."""
    out: dict[str, list[tuple[str, int, str, int]]] = {}
    for path, tree in trees.items():
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            args = [*node.args.posonlyargs, *node.args.args]
            for position, arg in enumerate(args):
                if _is_callable_annotation(arg.annotation):
                    out.setdefault(node.name, []).append((path, node.lineno, arg.arg, position))
            for arg in node.args.kwonlyargs:
                if _is_callable_annotation(arg.annotation):
                    out.setdefault(node.name, []).append((path, node.lineno, arg.arg, -1))
    return out


def _call_name(call: ast.Call) -> str | None:
    if isinstance(call.func, ast.Name):
        return call.func.id
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return None


def _param_hits(trees: dict[str, ast.Module]) -> list[Hit]:
    """CALLABLE_PARAM: every call fills the parameter with one of 2..MAX_ARG_SET named functions."""
    functions = {name for tree in trees.values() for name in _function_names(tree)}
    params = _callable_params(trees)
    fed: dict[tuple[str, str], list[ast.AST]] = {}
    for tree in trees.values():
        for call in (n for n in ast.walk(tree) if isinstance(n, ast.Call)):
            name = _call_name(call)
            if name not in params:
                continue
            for _path, _line, param, position in params[name]:
                value = next((k.value for k in call.keywords if k.arg == param), None)
                if value is None and 0 <= position < len(call.args):
                    value = call.args[position]
                if value is not None:
                    fed.setdefault((name, param), []).append(value)
    hits: list[Hit] = []
    for name, entries in params.items():
        for path, line, param, _position in entries:
            values = fed.get((name, param), [])
            if not values or not all(isinstance(v, ast.Name) and v.id in functions for v in values):
                continue
            distinct = {v.id for v in values if isinstance(v, ast.Name)}
            if MIN_CALLABLES <= len(distinct) <= MAX_ARG_SET:
                shown = ", ".join(sorted(distinct))
                hits.append(Hit(path, line, "CALLABLE_PARAM",
                                f"def {name}(..., {param}: Callable) <- {len(values)} calls, {len(distinct)} functions: {shown}"))
    return hits


def scan(sources: dict[str, str]) -> list[Hit]:
    """Every candidate in `sources` (relative path -> text), ordered by path and line."""
    trees = {path: ast.parse(text, path) for path, text in sources.items()}
    known = {name for tree in trees.values() for name in _function_names(tree)}
    hits: list[Hit] = []
    for path, tree in trees.items():
        lines = sources[path].splitlines()
        functions = known
        found = [*_table_hits(tree, functions), *_row_hits(tree, functions), *_lambda_hits(tree),
                 *_chain_hits(tree), *_dict_hits(tree, functions)]
        for node, code in found:
            line = getattr(node, "lineno", 1)
            if SUPPRESS in lines[line - 1]:
                continue
            hits.append(Hit(path, line, code, _snippet(node)))
    for hit in _param_hits(trees):
        if SUPPRESS not in sources[hit.path].splitlines()[hit.line - 1]:
            hits.append(hit)
    return sorted(set(hits), key=lambda h: (h.path, h.line, h.code))


def _files(paths: list[str], root: Path) -> dict[str, str]:
    sources: dict[str, str] = {}
    for given in paths:
        base = Path(given) if Path(given).is_absolute() else root / given
        for file in sorted(base.rglob("*.py")) if base.is_dir() else [base]:
            try:
                rel = file.resolve().relative_to(root).as_posix()
            except ValueError:
                rel = file.as_posix()
            sources[rel] = file.read_text(encoding="utf-8")
    return sources


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="*", default=[DEFAULT_PATH], help=f"files or directories (default {DEFAULT_PATH})")
    parser.add_argument("--json", action="store_true", help="print the hits as a JSON list")
    parser.add_argument("--max", type=int, default=None, metavar="N", help="exit 1 when more than N hits are found")
    args = parser.parse_args(argv)
    try:
        hits = scan(_files(args.paths, root))
    except (OSError, SyntaxError) as error:
        print(error, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps([asdict(hit) for hit in hits], indent=2))
    else:
        for hit in hits:
            print(f"{hit.path}:{hit.line}: {hit.code}: {hit.snippet}")
        print(f"{len(hits)} defunctionalization candidate(s)")
    return 1 if args.max is not None and len(hits) > args.max else 0


if __name__ == "__main__":
    raise SystemExit(main())
