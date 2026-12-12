"""Executable proof for tracked records: the tests a record cites in `checks:`.

A goal criterion, a plan step, or a feature record can list `checks:`, pytest node ids
such as `tests/test_sync.py::test_drift` or `tests/test_x.py::TestCase::test_y`. Like
tagged scenarios (`scenario: true`), the cited tests prove the record: it is met,
done, or shipped exactly when every proof it declares passed in the results of a run
on `main`. A record that declares no executable proof falls back to a person's
`review`, which says why it cannot be tested (`review.untestable`).

The pytest plugin (`ubiq.pytest_plugin`) records the outcome of every test it runs
beside the scenario outcomes, and `scripts/run_sync_scenarios.py` runs the tests
that records cite. `ubiq check` reports E020 for a cited test that does not exist,
so a typo or a renamed test fails before it can withhold a proof.
"""
from __future__ import annotations

import ast
import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .check import Diagnostic
from .config import load_config
from .schemas import record_files

if TYPE_CHECKING:
    from .index import Index

CHECK_RE = re.compile(r"^(?P<path>[^\s:]+\.py)(?P<names>(?:::[A-Za-z_][A-Za-z0-9_]*){1,2})$")
# Results key namespace for cited tests: (CHECKS, node id) -> outcome.
CHECKS = "::checks"


def cited(spec: Any) -> tuple[str, ...]:
    """The node ids a record cites, in order, or () when it cites none."""
    if not isinstance(spec, Mapping):
        return ()
    value = spec.get("checks")
    if not isinstance(value, list):
        return ()
    return tuple(item for item in value if isinstance(item, str))


def executable(spec: Any) -> bool:
    """Whether a record declares a proof that a run decides: tagged scenarios or cited tests."""
    return isinstance(spec, Mapping) and (spec.get("scenario") is True or bool(cited(spec)))


def outcome(results: Mapping[tuple[str, str], str] | None, ids: Sequence[str]) -> str | None:
    """`passed` when every cited test passed, `failed` when one failed, else None.

    A node id covers its parametrized cases (`test_x[a]`, `test_x[b]`): all of them must
    pass. A test that was not run, was skipped, or errored withholds a pass without
    counting as a failure.
    """
    if not ids or results is None:
        return None
    verdicts = []
    for node in ids:
        rows = [value for (space, test), value in results.items()
                if space == CHECKS and (test == node or test.startswith(node + "["))]
        if "failed" in rows:
            return "failed"
        verdicts.append(bool(rows) and all(value == "passed" for value in rows))
    return "passed" if all(verdicts) else None


def describe(ids: Sequence[str], sha: str = "") -> str:
    """The proof text a closing comment quotes for cited tests."""
    names = ", ".join(f"`{node}`" for node in ids)
    return f"Every cited test passed at {sha or 'the merged commit'}: {names}."


def defined(root: Path, node: str, index: Index | None = None) -> str:
    """Why a node id names no test under `root`, or '' when it does. The test file is read
    and parsed through `index`."""
    found = _locate(root, node, index)
    return found if isinstance(found, str) else ""


def _locate(root: Path, node: str, index: Index | None = None
            ) -> tuple[str, ast.FunctionDef | ast.AsyncFunctionDef] | str:
    """(file text, test function) that a node id names under `root`, or why it names none."""
    from .index import entry  # the index imports schemas, which this module imports
    match = CHECK_RE.match(node)
    if not match:
        return "is not a pytest node id (path.py::test or path.py::Class::test)"
    path = (root / match["path"]).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        return "is outside the repository"
    if not path.is_file():
        return f"names {match['path']}, which does not exist"
    item = entry(path, index)
    text, tree = item.text, item.syntax
    if isinstance(text, Exception):
        tree = text
    if isinstance(tree, Exception):
        return f"names {match['path']}, which cannot be parsed ({type(tree.__cause__).__name__})"
    assert isinstance(text, str)
    found = _definition(tree, match["names"].split("::")[1:])
    return f"names no {found} in {match['path']}" if isinstance(found, str) else (text, found)


def _definition(tree: ast.Module, names: Sequence[str]) -> ast.FunctionDef | ast.AsyncFunctionDef | str:
    """The test function that `names` ([Class,] test) resolves to, or what is missing."""
    *classes, test = names
    scope: list[ast.stmt] = tree.body
    for name in classes:
        found = next((node for node in scope if isinstance(node, ast.ClassDef) and node.name == name), None)
        if found is None:
            return f"test class {name}"
        scope = found.body
    function = next((node for node in scope
                     if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == test), None)
    return function or f"test function {test}"


def source(root: Path, node: str) -> str | None:
    """The source of the test a node id names, decorators included, or None when it names none."""
    found = _locate(root, node)
    if isinstance(found, str):
        return None
    text, function = found
    start = min([function.lineno, *(item.lineno for item in function.decorator_list)])
    return "".join(text.splitlines(keepends=True)[start - 1:function.end_lineno])


def records(kind: str, data: Mapping[str, Any]) -> Iterator[tuple[str, Mapping[str, Any]]]:
    """(label, spec) for each part of a record file that can cite tests."""
    if kind == "goal":
        criteria = data.get("criteria")
        if isinstance(criteria, Mapping):
            yield from ((f"criterion {ac}", spec) for ac, spec in criteria.items() if isinstance(spec, Mapping))
    elif kind == "plan":
        steps = data.get("steps")
        if isinstance(steps, Mapping):
            yield from ((f"step {name}", spec) for name, spec in steps.items() if isinstance(spec, Mapping))
    elif kind == "feature":
        yield f"feature {data.get('name', '')}", data


def record_parts(root: Path) -> Iterator[tuple[str, str, Mapping[str, Any]]]:
    """(record file, label, spec) for each goal criterion, plan step, and feature record under `root`
    that can cite tests: what the cited-test scripts compare between two revisions."""
    from .index import Index
    index = Index(load_config(root))
    for kind in ("goal", "plan", "feature"):
        for file in record_files(index, kind, skip_unreadable=True):
            for label, spec in records(kind, file.data):
                yield file.relative, label, spec


def diagnostics(root: Path, kind: str, files: Iterable[tuple[Path, Mapping[str, Any]]],
                index: Index) -> list[Diagnostic]:
    """E020 for each cited test that names no test function in this repository; records are read through `index`."""
    found: list[Diagnostic] = []
    for path, data in files:
        if not isinstance(data, Mapping):
            continue
        text = index.entry(path).text
        lines = text.splitlines() if isinstance(text, str) else []
        for label, spec in records(kind, data):
            for node in cited(spec):
                reason = defined(root, node, index)
                if reason:
                    line = next((number for number, text in enumerate(lines, 1) if node in text), 1)
                    found.append(Diagnostic("E020", f"{label} cites {node}, which {reason}", path, line))
    return found


def all_cited(files: Iterable[tuple[str, Mapping[str, Any]]]) -> list[str]:
    """Every node id cited by (kind, record) pairs, once each, in order: what a run must include."""
    seen: dict[str, None] = {}
    for kind, data in files:
        for _, spec in records(kind, data):
            seen.update(dict.fromkeys(cited(spec)))
    return list(seen)
