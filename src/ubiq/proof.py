"""Executable proof for tracked records: the checks a record cites in `checks:`.

A goal criterion, a plan step, or a feature record can list `checks:`. An entry is a group
`{path.py: [test, Class::test, ...]}` that stands for the pytest node id `path.py::test` of each
test (docs/decisions/0042-grouped-checks.md), or a formal citation `CHECKER:PATH#NAME`, such as
`tla:specs/claim.tla#NoDoubleClaim` (docs/decisions/0030-evidence-citations.md). `cited` expands
groups, so its readers see node ids. A node id written as a string is E020.
Like tagged scenarios (`scenario: true`), the cited checks prove the record: it is met, done,
or shipped exactly when every proof it declares passed in the results of a run on `main`. A
record that declares no executable proof falls back to a person's `review`, which says why it
cannot be tested (`review.untestable`).

The pytest plugin (`ubiq.pytest_plugin`) records the outcome of every test it runs
beside the scenario outcomes, and `scripts/run_sync_scenarios.py` runs the tests
that records cite. Ubiq runs no formal checker: the result of a formal citation arrives in
the same results, keyed by the citation as written. `ubiq check` reports E020 for a cited
test or formal check that does not exist, so a typo, a renamed test, or a deleted law fails
before it can withhold a proof. `CHECKERS` is the one table of formal checkers.

`judge` is the one answer to "is this record proved": the sync closes issues by it,
`ubiq next` and the needs-attention signal read it, and the proof-routing diagnostics
(W011, W012, W014, W017, E019) below report the records it cannot call proved.
"""
from __future__ import annotations

import ast
import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .base import Diagnostic
from .index import Index
from .schemas import RecordFile, record_files
from .tracking.landed import step_marker

CHECK_RE = re.compile(r"^(?P<path>[^\s:]+\.py)(?P<names>(?:::[A-Za-z_][A-Za-z0-9_]*){1,2})$")
# A formal citation, CHECKER:PATH#NAME. Which checkers exist is `CHECKERS`, not this pattern.
FORMAL_RE = re.compile(r"^(?P<checker>[a-z][a-z0-9_]*):(?P<path>[^\s:#]+)#(?P<name>[^\s:#]+)$")
# Results key namespace for cited checks: (CHECKS, node id or formal citation) -> outcome.
CHECKS = "::checks"
# Results key namespace for trials: (TRIALS, trial name) -> outcome. Nothing fills it yet.
TRIALS = "::trials"


@dataclass(frozen=True)
class Checker:
    """One formal checker that a record can cite. Ubiq reads its files as text and never runs it."""

    suffix: str  # the suffix of the file that a citation names
    strength: str  # what a pass establishes within its scope: a label, never a rank
    what: str  # what NAME names, as E020 words it
    definition: str  # a pattern that finds a definition, with {name} for the escaped NAME
    line_comment: str  # the marker that starts a comment that ends with its line
    block_comment: tuple[str, str] | None = None  # the markers around a comment that can nest

    def defines(self, text: str, name: str) -> bool:
        """Whether `text`, comments removed, defines `name`."""
        pattern = self.definition.replace("{name}", re.escape(name))
        return re.search(pattern, self._code(text), re.MULTILINE) is not None

    def _code(self, text: str) -> str:
        """`text` without its comments. Line breaks stay, so a line start stays one."""
        opened, closed = self.block_comment or ("", "")
        markers = [marker for marker in (self.line_comment, opened, closed) if marker]
        kept, depth, in_line, position = [], 0, False, 0
        for match in re.finditer("|".join(map(re.escape, markers)) + r"|\n", text):
            token = match.group()
            if not depth and not in_line:
                kept.append(text[position:match.start()])
            position = match.end()
            if token == "\n":
                kept.append(token)
                in_line = False
            elif in_line:
                continue
            elif token == opened:
                depth += 1
            elif token == closed:
                if not depth:
                    kept.append(token)
                depth = max(depth - 1, 0)
            elif not depth:
                in_line = True
        return "".join(kept) + ("" if depth or in_line else text[position:])


# The formal checkers: the table of docs/decisions/0030-evidence-citations.md. A new checker is one entry.
CHECKERS: Mapping[str, Checker] = {
    "tla": Checker(".tla", "model", "operator", r"^{name}[ \t]*==", "\\*", ("(*", "*)")),
    "kani": Checker(".rs", "bounded", "proof harness",
                    r"#\[kani::proof(?:_for_contract\([^)]*\))?\]\s*(?:#\[[^\]]*\]\s*)*"
                    r"(?:pub(?:\([^)]*\))?\s+)?(?:(?:const|async|unsafe)\s+)*fn\s+{name}(?!\w)",
                    "//", ("/*", "*/")),
    "lean": Checker(".lean", "proof", "theorem or lemma", r"(?<![\w.])(?:theorem|lemma)\s+{name}(?![\w.'!?])",
                    "--", ("/-", "-/")),
    "bend": Checker(".bend", "proof", "definition", r"^def[ \t]+{name}(?![\w./'-])", "#"),
}


def is_test(node: str) -> bool:
    """Whether a `checks:` entry is a pytest node id, which pytest can run, and not a formal citation."""
    return CHECK_RE.match(node) is not None


def cited(spec: Any) -> tuple[str, ...]:
    """The checks a record cites, node ids and formal citations, in order, or () when it cites none.
    A group `{path.py: [name, ...]}` stands for `path.py::name` for each name, in its place
    (decision 0042)."""
    if not isinstance(spec, Mapping):
        return ()
    value = spec.get("checks")
    if not isinstance(value, list):
        return ()
    found: list[str] = []
    for item in value:
        if isinstance(item, str):
            found.append(item)
        elif isinstance(item, Mapping):
            found += [f"{path}::{name}" for path, names in item.items() if isinstance(names, list)
                      for name in names if isinstance(name, str)]
    return tuple(found)


def executable(spec: Any) -> bool:
    """Whether a record declares a proof that a run decides: tagged scenarios, cited tests, or a trial."""
    return isinstance(spec, Mapping) and (spec.get("scenario") is True or bool(cited(spec))
                                          or isinstance(spec.get("trial"), str))


def outcome(results: Mapping[tuple[str, str], str] | None, ids: Sequence[str]) -> str | None:
    """`passed` when every cited check passed, `failed` when one failed, else None.

    A node id covers its parametrized cases (`test_x[a]`, `test_x[b]`): all of them must
    pass. A formal citation has one result, keyed by the citation as written. A check that
    has no result, was not run, was skipped, or errored withholds a pass without counting
    as a failure.
    """
    if not ids or results is None:
        return None
    verdicts = []
    for node in ids:
        cases = is_test(node)
        rows = [value for (space, test), value in results.items()
                if space == CHECKS and (test == node or (cases and test.startswith(node + "[")))]
        if "failed" in rows:
            return "failed"
        verdicts.append(bool(rows) and all(value == "passed" for value in rows))
    return "passed" if all(verdicts) else None


def strength(node: str) -> str:
    """What a pass of the cited check establishes within its scope: `example` for a pytest node
    id, and the strength of its checker for a formal citation. A label, never a rank."""
    formal = None if is_test(node) else FORMAL_RE.match(node)
    checker = CHECKERS.get(formal["checker"]) if formal else None
    return checker.strength if checker else "example"


def describe(ids: Sequence[str], sha: str = "") -> str:
    """The proof text a closing comment quotes for cited checks. When a record cites another kind
    of check than a test, it names the strength of each citation beside it, and never merges the
    strengths into one. A record that cites only tests keeps the text it had before strengths."""
    at = sha or "the merged commit"
    if all(is_test(node) for node in ids):
        names = ", ".join(f"`{node}`" for node in ids)
        return f"Every cited test passed at {at}: {names}."
    names = ", ".join(f"`{node}` ({strength(node)})" for node in ids)
    return f"Every cited check passed at {at}: {names}."


def review_text(spec: Mapping[str, Any]) -> str:
    """The proof text of a complete review (by, note, a 40-digit `at`, a YYYY-MM-DD `date`), or ''."""
    review = spec.get("review")
    if not isinstance(review, Mapping):
        return ""
    if not all(isinstance(value := review.get(key), str) and value.strip()
               for key in ("by", "note", "at", "date")):
        return ""
    if not (re.fullmatch(r"[0-9a-f]{40}", review["at"])
            and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", review["date"])):
        return ""
    return f"Review by {review['by']} at {review['at']}: {review['note']}"


def feature_file(path: str) -> str:
    """The feature file beside a record at repository path `path`, which holds its tagged scenarios."""
    return Path(path).with_suffix(".feature").as_posix()


@dataclass(frozen=True)
class Judgment:
    """Whether a record is proved, and what proved it."""

    outcome: str | None  # 'passed', 'failed', or None while nothing decides it
    text: str = ""  # what proved it, as a closing comment quotes it; '' while unproved

    @property
    def proved(self) -> bool:
        return self.outcome == "passed"


def judge(spec: Mapping[str, Any], tag: str, feature: str,
          results: Mapping[tuple[str, str], str] | None, sha: str = "", *, claimed: bool = False) -> Judgment:
    """Whether the record part `spec` (a goal criterion, plan step, or feature) is proved.

    A record that declares executable proof is judged by it alone, and a review cannot stand
    in for it: each declared proof must pass in `results`, the scenarios tagged `@tag` in
    `feature` (`scenario: true`) and the cited tests (`checks:`). One failure fails the
    record; anything not yet run withholds a pass. Any other record is proved by a person:
    when it `claimed` to hold (`status: done`, `status: shipped`, `assessment: met`), a
    complete review proves it.
    """
    if executable(spec):
        outcomes, parts = [], []
        if spec.get("scenario") is True:
            outcomes.append((results or {}).get((feature, tag)))
            parts.append(f"Every scenario tagged `@{tag}` in `{feature}` passed at {sha or 'the merged commit'}.")
        if cited(spec):
            outcomes.append(outcome(results, cited(spec)))
            parts.append(describe(cited(spec), sha))
        if isinstance(spec.get("trial"), str):
            outcomes.append((results or {}).get((TRIALS, spec["trial"])))
            parts.append(f"The recorded result of trial `{spec['trial']}` is fresh and passes at {sha or 'the merged commit'}.")
        if "failed" in outcomes:
            return Judgment("failed")
        return Judgment("passed", " ".join(parts)) if all(o == "passed" for o in outcomes) else Judgment(None)
    text = review_text(spec) if claimed else ""
    return Judgment("passed" if text else None, text)


def step_proof(plan: Mapping[str, Any], name: str, results: Mapping[tuple[str, str], str] | None,
               sha: str = "") -> str:
    """How step `name` of a loaded plan is proved, or '' while it is not: its executable proof
    passed, or it is `status: done` with a complete review."""
    spec = plan["steps"][name]
    return judge(spec, name, feature_file(plan["path"]), results, sha, claimed=spec.get("status") == "done").text


def proved_steps(plans: Iterable[Mapping[str, Any]], results: Mapping[tuple[str, str], str] | None,
                 sha: str = "") -> dict[tuple[str, str], bool]:
    """`(plan, step)` -> whether `step_proof` proves the step, for each step of each loaded plan."""
    return {(p["name"], step): bool(step_proof(p, step, results, sha)) for p in plans for step in p["steps"]}


def criterion_met(goal: Mapping[str, Any], ac: str, results: Mapping[tuple[str, str], str] | None) -> bool | None:
    """Whether criterion `ac` of a loaded goal holds: True, False, or None when nothing can say yet.

    A criterion with executable proof holds when `judge` calls it proved; without results its
    state is unknown. Any other criterion holds when its assessment is `met`.
    """
    criterion = goal["criteria"][ac]
    if executable(criterion):
        return None if results is None else judge(criterion, ac, feature_file(goal["path"]), results).proved
    return criterion.get("assessment") == "met"


def defined(node: str, index: Index) -> str:
    """Why a `checks:` entry names no test and no formal check under the root of `index`, or ''
    when it names one. The cited file is read through `index`, and a test file is parsed through it."""
    formal = None if is_test(node) else FORMAL_RE.match(node)
    found = _formal(formal, index) if formal else _locate(node, index)
    return found if isinstance(found, str) else ""


def _file(root: Path, cited: str) -> Path | str:
    """The file that a citation names as `cited` under `root`, or why it names none."""
    path = (root / cited).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        return "is outside the repository"
    return path if path.is_file() else f"names {cited}, which does not exist"


def _formal(citation: re.Match[str], index: Index) -> str:
    """Why a formal citation names no definition under the root of `index`, or '' when it names one."""
    checker = CHECKERS.get(citation["checker"])
    if checker is None:
        return f"names checker {citation['checker']}, which is not one of {', '.join(CHECKERS)}"
    if not citation["path"].endswith(checker.suffix):
        return f"names {citation['path']}, which is not a {checker.suffix} file"
    path = _file(index.config.root, citation["path"])
    if isinstance(path, str):
        return path
    text = index.entry(path).text
    if isinstance(text, Exception):
        return f"names {citation['path']}, which cannot be read"
    if checker.defines(text, citation["name"]):
        return ""
    return f"names no {checker.what} {citation['name']} in {citation['path']}"


def _locate(node: str, index: Index) -> tuple[str, ast.FunctionDef | ast.AsyncFunctionDef] | str:
    """(file text, test function) that a node id names under the root of `index`, or why it names none."""
    match = CHECK_RE.match(node)
    if not match:
        return ("is not a pytest node id (path.py::test or path.py::Class::test) "
                "or a formal citation (CHECKER:PATH#NAME)")
    path = _file(index.config.root, match["path"])
    if isinstance(path, str):
        return path
    item = index.entry(path)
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


def source(node: str, index: Index) -> str | None:
    """The source of the test a node id names, decorators included, or None when it names none,
    as a formal citation does. The test file is read through `index`."""
    found = _locate(node, index)
    if isinstance(found, str):
        return None
    text, function = found
    start = min([function.lineno, *(item.lineno for item in function.decorator_list)])
    return "".join(text.splitlines(keepends=True)[start - 1:function.end_lineno])


def records(kind: str, data: Mapping[str, Any]) -> Iterator[tuple[str, Mapping[str, Any]]]:
    """(label, spec) for each part of a record file that can cite tests."""
    yield from ((label, spec) for label, _, spec in _parts(kind, data))


def _parts(kind: str, data: Mapping[str, Any]) -> Iterator[tuple[str, tuple[str, ...], Mapping[str, Any]]]:
    """(label, keys of its `checks:` field, spec) for each part of a record file that can cite tests."""
    if kind == "goal":
        criteria = data.get("criteria")
        if isinstance(criteria, Mapping):
            yield from ((f"criterion {ac}", ("criteria", str(ac), "checks"), spec)
                        for ac, spec in criteria.items() if isinstance(spec, Mapping))
    elif kind == "plan":
        steps = data.get("steps")
        if isinstance(steps, Mapping):
            yield from ((f"step {name}", ("steps", str(name), "checks"), spec)
                        for name, spec in steps.items() if isinstance(spec, Mapping))
    elif kind == "feature":
        yield f"feature {data.get('name', '')}", ("checks",), data


def record_parts(index: Index) -> Iterator[tuple[str, str, Mapping[str, Any]]]:
    """(record file, label, spec) for each goal criterion, plan step, and feature record of
    `index` that can cite tests: what the cited-test scripts compare between two revisions."""
    for kind in ("goal", "plan", "feature"):
        for file in record_files(index, kind, skip_unreadable=True):
            for label, spec in records(kind, file.data):
                yield file.relative, label, spec


def diagnostics(kind: str, files: Iterable[RecordFile], index: Index) -> list[Diagnostic]:
    """E020 for each cited test that names no test function in this repository, each formal
    citation that names no definition in it, each node id cited twice, and each test file
    named by more than one entry of one `checks:` list; the cited files are read through `index`."""
    found: list[Diagnostic] = []
    for file in files:
        path, lines = file.path, file.text.splitlines()
        for label, keys, spec in _parts(kind, file.data):
            found += _stray_edits(file, label, keys, spec)
            raw = spec.get("checks")
            if not isinstance(raw, list):
                continue
            where = f"update `checks:` in {file.relative}"
            entries = _entries(raw, _items(lines, file.line(*keys)))
            files_seen: set[str] = set()
            for item, test_file, first, _ in entries:
                if isinstance(item, str) and is_test(item):
                    file_name, name = item.split("::", 1)
                    line = first or _line(lines, item)
                    found.append(Diagnostic("E020", f"{label} cites {item} as a string; cite a test in the group of its file, `{file_name}:` with `- {name}` under it; {where}:{line}", path, line))
                    continue
                if isinstance(item, Mapping) and not _group(item):
                    line = first or _line(lines, f"{next(iter(item), '')}:")
                    found.append(Diagnostic("E020", f"{label} has a group that is not one test file with a list of test names; {where}:{line}", path, line))
                if test_file is None:
                    continue
                if test_file in files_seen:
                    line = first or _line(lines, test_file)
                    found.append(Diagnostic("E020", f"{label} cites {test_file} in more than one entry; put its tests in one group; {where}:{line}", path, line))
                files_seen.add(test_file)
            seen: dict[str, int] = {}
            for node, at in _cites(entries):
                if node in seen:
                    seen[node] += 1
                    line = at or _line(lines, node, seen[node])
                    found.append(Diagnostic("E020", f"{label} cites {node} twice; {where}:{line}", path, line))
                    continue
                seen[node] = 0
                reason = defined(node, index)
                if reason:
                    line = at or _line(lines, node)
                    found.append(Diagnostic("E020", f"{label} cites {node}, which {reason}; {where}:{line}", path, line))
    return found


def _stray_edits(file: RecordFile, label: str, keys: tuple[str, ...], spec: Mapping[str, Any]) -> list[Diagnostic]:
    """E020 for each `edits:` entry whose test the same record part does not cite in `checks:`,
    at the line of the entry."""
    edits = spec.get("edits")
    if not isinstance(edits, list):
        return []
    lines, edit_keys = file.text.splitlines(), (*keys[:-1], "edits")
    items = _items(lines, file.line(*edit_keys))
    allowed, found = set(cited(spec)), []
    for number, entry in enumerate(edits):
        test = entry.get("test") if isinstance(entry, Mapping) else None
        if not isinstance(test, str) or test in allowed:
            continue
        line = items[number][0] if len(items) == len(edits) else _line(lines, test)
        found.append(Diagnostic("E020", f"{label} has an edits entry for {test}, which it does not cite in `checks:`; "
                                f"cite it in `checks:` or remove the entry; update `edits:` in {file.relative}:{line}",
                                file.path, line))
    return found


def _items(lines: Sequence[str], start: int) -> list[list[int]]:
    """The lines of each item of the block list under the `checks:` key on line `start`: the
    item's own line, then its deeper lines. [] for a flow list such as `checks: [a, b]`."""
    def depth(text: str) -> int:
        return len(text) - len(text.lstrip())
    base, items, inner = depth(lines[start - 1]) if 0 < start <= len(lines) else 0, [], -1
    for number in range(start + 1, len(lines) + 1):
        text = lines[number - 1]
        if not text.strip():
            continue
        dashed = text.lstrip().startswith("- ")
        if text.strip() == "---" or depth(text) < max(base, inner) or (depth(text) == base and not dashed):
            break
        if dashed and (inner < 0 or depth(text) == inner):
            inner = depth(text)
            items.append([number])
        elif items:
            items[-1].append(number)
    return items


def _entries(raw: Sequence[Any], items: list[list[int]]) -> list[tuple[Any, str | None, int, list[int]]]:
    """(entry, its test file or None, its line or 0, the lines of its names) for each entry of
    `checks:`. Lines are 0 where the list's layout does not match its items."""
    fits = len(items) == len(raw)
    found: list[tuple[Any, str | None, int, list[int]]] = []
    for at, item in enumerate(raw):
        lines = items[at] if fits else []
        test_file = None
        if isinstance(item, str) and is_test(item):
            test_file = item.split("::", 1)[0]
        elif isinstance(item, Mapping) and _group(item):
            test_file = next(iter(item))
        found.append((item, test_file, lines[0] if lines else 0, lines))
    return found


def _cites(entries: list[tuple[Any, str | None, int, list[int]]]) -> Iterator[tuple[str, int]]:
    """(node id, line or 0) for each check the entries cite, in the order `cited` reads them."""
    for item, _, first, lines in entries:
        nodes = cited({"checks": [item]})
        yield from zip(nodes, lines[1:] if len(lines) - 1 == len(nodes) else [first] * len(nodes), strict=True)


def _group(item: Mapping[Any, Any]) -> bool:
    """Whether a mapping in `checks:` is one group: one key without `::`, a non-empty list of names."""
    [(key, names)] = item.items() if len(item) == 1 else [(None, None)]
    return (isinstance(key, str) and "::" not in key and isinstance(names, list) and bool(names)
            and all(isinstance(name, str) for name in names))


def _line(lines: Sequence[str], node: str, nth: int = 0) -> int:
    """The line of the `nth` citation of `node` (from 0): a line that names it in full, or the
    line of its name after its group key. 1 when no line names it. The key search is not limited
    to the record, so a key that another record also cites can place the line in that record."""
    whole = re.compile(rf"(?<![\w/.:-]){re.escape(node)}(?![\w:])")
    found = {number for number, text in enumerate(lines, 1) if whole.search(text)}
    if "::" in node:
        key, name = node.split("::", 1)
        opens = re.compile(rf"(?<![\w/.:-]){re.escape(key)}:(?!:)")
        named = re.compile(rf"(?<![\w:]){re.escape(name)}(?![\w:])")
        for start, text in enumerate(lines, 1):
            if opens.search(text):
                found.update(next(([number] for number, line in enumerate(lines[start - 1:], start)
                                   if named.search(line)), []))
    ordered = sorted(found)
    return ordered[min(nth, len(ordered) - 1)] if ordered else 1


def all_cited(files: Iterable[tuple[str, Mapping[str, Any]]]) -> list[str]:
    """Every check cited by (kind, record) pairs, once each, in order. The node ids among them
    (`is_test`) are what a pytest run must include."""
    seen: dict[str, None] = {}
    for kind, data in files:
        for _, spec in records(kind, data):
            seen.update(dict.fromkeys(cited(spec)))
    return list(seen)


def unproved_diagnostics(kind: str, records: Iterable[RecordFile]) -> list[Diagnostic]:
    """W011 for a feature set to `shipped`, or a plan step set to `done`, with no proof declared.

    Executable proof is tagged scenarios (`scenario: true`) or cited tests (`checks:`).
    E019 for a `done` plan with a step that sync cannot call proved: no executable proof,
    and not `status: done` with a `review`. It replaces W011 for that step.
    W014 for a record proved by a review alone whose review does not say why no test can
    prove it (`review.untestable`).
    """
    found: list[Diagnostic] = []
    for file in records:
        path, data = file.path, file.data
        if kind == "plan" and data.get("status") == "done" and isinstance(data.get("steps"), Mapping):
            # Executable proof is decided by a run, so only a step proved by hand is judged here.
            unproved = [name for name, spec in data["steps"].items()
                        if isinstance(spec, Mapping) and not executable(spec)
                        and not judge(spec, name, "", None, claimed=spec.get("status") == "done").proved]
            found += [Diagnostic("E019", f"plan {data.get('name', path.stem)} is done but step {name} has no proof; "
                                         f"cite tests (checks:), tag scenarios (scenario: true), or set "
                                         f"status: done with a review (by, note, at, date)",
                                 path, file.line("steps", name)) for name in unproved]
            data = {**data, "steps": {n: sp for n, sp in data["steps"].items() if n not in unproved}}
        # (label, the key path of the claim, its spec)
        claims: list[tuple[str, tuple[str, ...], Mapping[str, Any]]]
        if kind == "feature":
            claims = [(f"feature {data.get('name', path.stem)}", (), data)] if data.get("status") == "shipped" else []
        else:
            steps = data.get("steps")
            claims = [(f"step {name}", ("steps", name), spec) for name, spec in steps.items()
                      if isinstance(spec, Mapping) and spec.get("status") == "done"] if isinstance(steps, Mapping) else []
        state = "shipped" if kind == "feature" else "done"
        found += [Diagnostic("W011", f"{label} is {state} with no proof; cite tests (checks:), tag "
                                     f"scenarios (scenario: true), or add a review (by, note, at, date)",
                             path, file.line(*keys, "status"))
                  for label, keys, spec in claims if not executable(spec) and not spec.get("review")]
        found += _judged(file, [claim for claim in claims if not executable(claim[2])])
    return found


def judged_diagnostics(goals: Iterable[RecordFile]) -> list[Diagnostic]:
    """W014 for a goal criterion met by a review alone that does not say why no test can prove it."""
    found: list[Diagnostic] = []
    for file in goals:
        criteria = file.data.get("criteria")
        if isinstance(criteria, Mapping):
            # A goal criterion gives its reason on the criterion, not its review (decision 0039).
            found += _judged(file, [(f"criterion {ac}", ("criteria", ac), {**c, "review": {"untestable": c.get("untestable")}})
                                    for ac, c in criteria.items()
                                    if isinstance(c, Mapping) and not executable(c) and c.get("assessment") == "met"
                                    and isinstance(c.get("review"), Mapping)])
    return found


def _judged(file: RecordFile, claims: list[tuple[str, tuple[str, ...], Mapping[str, Any]]]) -> list[Diagnostic]:
    """W014 for each (label, key path, spec) claim, at the line of its `review`."""
    return [Diagnostic("W014", f"{label} is proved by a review alone; cite the tests that prove it (checks:) "
                               f"or say why no test can (review.untestable)", file.path, file.line(*keys, "review"))
            for label, keys, spec in claims
            if isinstance(spec.get("review"), Mapping) and not spec["review"].get("untestable")]


def unrouted_diagnostics(goals: Iterable[RecordFile], create: str = "always") -> list[Diagnostic]:
    """W012 for a criterion with an issue and no route to proof.

    The issue is the criterion's own `issue`, or one the sync would open: a `priority` on the
    criterion or its goal, or `create: always`. Routes are `scenario: true`, `met`, `deferred`,
    `assessed_in`, or `partial` with a `gap`; `unassessed` records no review, so it is not one.
    """
    found: list[Diagnostic] = []
    for file in goals:
        path, data = file.path, file.data
        criteria = data.get("criteria")
        if not isinstance(criteria, Mapping):
            continue
        for ac, c in criteria.items():
            routed = (isinstance(c, Mapping)
                      and (executable(c) or "assessed_in" in c or c.get("assessment") in ("met", "deferred")
                           or (c.get("assessment") == "partial" and c.get("gap"))))
            if routed or not isinstance(c, Mapping):
                continue
            if create == "always" or c.get("issue") or c.get("issues") or c.get("priority") or data.get("priority"):
                found.append(Diagnostic(
                    "W012", f"goal {data.get('name', path.stem)} criterion {ac} has an issue but no route to proof; "
                            f"cite tests (checks:), set scenario: true, assess it (met, deferred, or partial with a gap), "
                            f"or point assessed_in at the criterion that does", path, file.line("criteria", ac)))
    return found


def unrouted_step_diagnostics(plans: Iterable[RecordFile]) -> list[Diagnostic]:
    """W017 for a plan step with an issue and no route to proof, the step form of W012.

    The issue is the step's own `issue`, or one the sync opens: an active plan opens an issue
    for a step with no `issue` and no `pr`, and tracks it by the step's marker. Only a proved step
    closes its issue, so without a route the issue stays open after the work lands. A step that
    has not started (no `branch` and no `pr`) is exempt: its plan says it gets `checks:` in the
    pull request that starts it, and a test it cites must exist. Routes are
    `checks:`, `scenario: true`, and `status: done` (W011 and W014 judge its review). A step
    tracked by its `pr` alone is not reported, nor is a step of a proposed plan with no `issue`,
    which gets none, nor a partial step, whose `remaining` keeps its issue open on purpose
    (decision 0044). An abandoned plan mirrors nothing, and a done plan is left to E019.
    """
    found: list[Diagnostic] = []
    for file in plans:
        path, data = file.path, file.data
        steps = data.get("steps")
        status = data.get("status")
        if not isinstance(steps, Mapping) or status in ("abandoned", "done"):
            continue
        plan = data.get("name", path.stem)
        for name, spec in steps.items():
            if not isinstance(spec, Mapping) or executable(spec) or spec.get("status") == "done":
                continue
            if not (spec.get("branch") or spec.get("pr")) or "remaining" in spec:
                continue
            if spec.get("issue"):
                tracked = f"tracks issue #{spec['issue']}"
            elif status != "proposed" and not spec.get("pr"):
                tracked = f"gets the issue the sync opens for it (<!-- {step_marker(plan, name)} -->)"
            else:
                continue
            found.append(Diagnostic("W017", f"plan {plan} step {name} {tracked} but has no route to proof, so the "
                                            f"issue stays open when the work lands; cite tests (checks:), set "
                                            f"scenario: true, or, where no test can decide it, set status: done "
                                            f"with a review", path, file.line("steps", name)))
    return found
