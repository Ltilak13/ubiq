"""Goal criteria bound to Gherkin scenarios, and their results.

A goal criterion with `scenario: true` is accepted by the scenarios tagged with
its label (`@AC1`) in the feature file beside the goal (`<goal>.feature`). The
scenario is the acceptance criterion: a person approves its text in review, and a
run decides whether it holds. The criterion stores no assessment. `ubiq sync
github --results FILE` reads a results file (written by the ubiq pytest plugin) and
treats the criterion as met exactly when every scenario tagged with it passed.

`ubiq check` reports E016 when a bound criterion has no tagged scenario, and when a
scenario is tagged with a label that names no bound criterion of the goal.
"""
from __future__ import annotations

import importlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

from .base import Diagnostic, GherkinMissing
from .proof import CHECKS

if TYPE_CHECKING:
    from .index import Index
    from .schemas import RecordFile

GHERKIN_EXTRA = "pip install 'ubiq[gherkin]'"


def _gherkin() -> Any:
    """The `gherkin` parser package, loaded on first use.

    Every use of the parser goes through here, so a missing extra fails with one message.
    """
    try:
        modules = {name: importlib.import_module(f"gherkin.{name}") for name in ("dialect", "errors", "parser")}
    except ImportError as exc:
        raise GherkinMissing(f"reading Gherkin scenarios needs the gherkin parser: run {GHERKIN_EXTRA}") from exc
    return SimpleNamespace(**modules)


TAG_RE = re.compile(r"@(AC[1-9][0-9]*)(?![\w-])")
PLAN_TAG_RE = re.compile(r"^@([a-z0-9]+(?:-[a-z0-9]+)*)$")
SCENARIO_RE = re.compile(r"^\s*(?:Scenario|Scenario Outline|Scenario Template|Example):\s*(.+?)\s*$")
FEATURE_RE = re.compile(r"^\s*Feature:")
RESULTS_VERSION = 1


@dataclass(frozen=True)
class Scenario:
    name: str
    labels: tuple[str, ...]  # criterion labels from its tags and the feature's tags
    line: int


def feature_of(goal_path: Path) -> Path:
    """The feature file that holds a goal's scenarios: the goal path with `.feature`."""
    return goal_path.with_suffix(".feature")


def parse(text: str, *, plan_tags: bool = False) -> list[Scenario]:
    """The scenarios of a feature file, each with the labels it is tagged with.

    `plan_tags` also reads a record or plan step name (`@demo`) as a label.
    """
    try:
        return _declarations(text, plan_tags=plan_tags)[1]
    except _gherkin().errors.CompositeParserException:
        return _tolerant_declarations(text, plan_tags=plan_tags)[1]


def bound(criteria: Mapping[str, Any]) -> list[str]:
    """The labels of the criteria that a scenario accepts."""
    return [ac for ac, c in criteria.items() if isinstance(c, Mapping) and c.get("scenario") is True]


def diagnostics(goals: Iterable[RecordFile], index: Index) -> list[Diagnostic]:
    """E016 for each bound criterion without a scenario, and each tag that names no bound criterion.
    Each feature file is read through `index`."""
    found: list[Diagnostic] = []
    for file in goals:
        criteria = file.data.get("criteria")
        if isinstance(criteria, Mapping):
            found += _bound_diagnostics(file, bound(criteria), set(criteria), "criterion", index,
                                        lambda ac: ("criteria", ac, "scenario"))
    return found


def record_diagnostics(kind: str, records: Iterable[RecordFile], index: Index) -> list[Diagnostic]:
    """E016 for `scenario: true` features and plan steps, as for goal criteria.

    A feature record is bound by its own name, a plan step by its step name; the cases sit
    in the `.feature` file beside the record and carry that name as a tag (`@demo`). Each
    feature file is read through `index`.
    """
    found: list[Diagnostic] = []
    for file in records:
        data = file.data
        if kind == "feature":
            name = data.get("name")
            if isinstance(name, str):
                want = [name] if data.get("scenario") is True else []
                found += _bound_diagnostics(file, want, {name}, "feature", index, lambda _: ("scenario",),
                                            plan_tags=True)
        elif isinstance(data.get("steps"), Mapping):
            steps = data["steps"]
            found += _bound_diagnostics(file, bound(steps), set(steps), "step", index,
                                        lambda step: ("steps", step, "scenario"), plan_tags=True)
    return found


def _bound_diagnostics(file: RecordFile, want: list[str], known: set[str], noun: str, index: Index,
                       keys, *, plan_tags: bool = False) -> list[Diagnostic]:
    """E016 for `file`; `keys(label)` is the key path of a bound label's `scenario` field."""
    path = file.path
    feature = feature_of(path)
    text = index.entry(feature).text if feature.is_file() else None
    if not isinstance(text, str):
        return [Diagnostic("E016", f"{noun} {ac} sets scenario: true, but {feature.name} "
                                   f"does not exist", path, file.line(*keys(ac))) for ac in want]
    scenarios = parse(text, plan_tags=plan_tags)
    tagged = {label for s in scenarios for label in s.labels}
    found = [Diagnostic("E016", f"{noun} {ac} sets scenario: true, but no scenario in "
                                f"{feature.name} is tagged @{ac}", path, file.line(*keys(ac)))
             for ac in want if ac not in tagged]
    for scenario in scenarios:
        for label in scenario.labels:
            if label not in want:
                reason = (f"names no {noun} of" if label not in known
                          else f"names a {noun} without scenario: true in")
                found.append(Diagnostic("E016", f"scenario '{scenario.name}' is tagged @{label}, "
                                                f"which {reason} {path.name}", feature, scenario.line))
    return found


def proposed_goal_diagnostics(goals: Iterable[RecordFile], plans: Iterable[RecordFile]) -> list[Diagnostic]:
    """W024 for a `proposed` goal that a step of an `active` plan advances.

    A proposed goal says no work on it is scheduled, and an active plan schedules some. Records
    alone show it: the step's `advances` names the goal."""
    advanced: dict[str, str] = {}
    for plan in plans:
        data = plan.data
        steps = data.get("steps")
        if not isinstance(steps, Mapping) or data.get("status") != "active":
            continue
        for spec in steps.values():
            entries = spec.get("advances") if isinstance(spec, Mapping) else None
            for entry in entries if isinstance(entries, list) else ():
                if isinstance(entry, Mapping) and isinstance(entry.get("goal"), str):
                    advanced.setdefault(entry["goal"], str(data.get("name", "")))
    return [Diagnostic("W024", f"goal {file.data.get('name', file.path.stem)} is proposed but its plan "
                               f"{advanced[file.data['name']]} is active; set the goal to active",
                       file.path, file.line("status"))
            for file in goals
            if file.data.get("status") == "proposed"
            and isinstance(file.data.get("name"), str) and file.data["name"] in advanced]


def _tolerant_declarations(text: str, plan_tags: bool = False) -> tuple[list[Any], list[Scenario]]:
    """Keep diagnostics useful while a feature is being edited and is invalid."""
    found: list[Scenario] = []
    pending: list[str] = []
    feature_labels: list[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("@"):
            tag_text = stripped.split("#", 1)[0]
            pending += TAG_RE.findall(tag_text)
            if plan_tags:
                pending += [t[1:] for t in tag_text.split() if PLAN_TAG_RE.match(t)]
        elif FEATURE_RE.match(line):
            feature_labels, pending = pending, []
        elif match := SCENARIO_RE.match(line):
            found.append(Scenario(match.group(1), tuple(dict.fromkeys([*feature_labels, *pending])), number))
            pending = []
        elif stripped and not stripped.startswith("#"):
            pending = []
    return [], found


def _declarations(text: str, *, plan_tags: bool = False) -> tuple[list[tuple[int, tuple[tuple[str, str], ...], tuple[str, ...]]],
                                      list[Scenario]]:
    """Use the Gherkin grammar for case identity and inherited tags."""
    gherkin = _gherkin()
    document = gherkin.parser.Parser().parse(text)
    feature = document.get("feature") or {}
    dialect = gherkin.dialect.Dialect.for_name(feature.get("language", "en"))
    outline_keywords = dialect.scenario_outline_keywords if dialect else []
    cases: list[tuple[int, tuple[tuple[str, str], ...], tuple[str, ...]]] = []
    scenarios: list[Scenario] = []

    def tags(node: Mapping[str, Any]) -> list[str]:
        patterns = (TAG_RE, PLAN_TAG_RE) if plan_tags else (TAG_RE,)
        return [label for tag in node.get("tags", []) for pattern in patterns for label in pattern.findall(tag["name"])]

    def visit(children: list[Any], inherited: list[str]) -> None:
        for child in children:
            if "rule" in child:
                rule = child["rule"]
                visit(rule.get("children", []), [*inherited, *tags(rule)])
                continue
            if "scenario" not in child:
                continue
            scenario = child["scenario"]
            line = scenario["location"]["line"]
            base = list(dict.fromkeys([*inherited, *tags(scenario)]))
            all_labels = list(base)
            examples = scenario.get("examples", [])
            if not examples:
                if scenario["keyword"] in outline_keywords:
                    cases.append((line, (("", ""),), tuple(base)))
                else:
                    cases.append((line, (), tuple(base)))
            for example in examples:
                labels = tuple(dict.fromkeys([*base, *tags(example)]))
                all_labels.extend(label for label in labels if label not in all_labels)
                header = [cell["value"] for cell in example.get("tableHeader", {}).get("cells", [])]
                rows = example.get("tableBody", [])
                if not header or not rows or len(set(header)) != len(header):
                    cases.append((line, (("", "invalid"),), labels))
                for row in rows:
                    values = [cell["value"] for cell in row["cells"]]
                    if len(values) != len(header):
                        cases.append((line, (("", "invalid"),), labels))
                    else:
                        cases.append((line, tuple(sorted(zip(header, values))), labels))
            scenarios.append(Scenario(scenario["name"], tuple(all_labels), line))
    visit(feature.get("children", []), tags(feature))
    return cases, scenarios


class ResultsError(ValueError):
    """A results file that is not valid JSON of the expected shape."""


def load_results(path: Path, root: Path, declaration_root: Path | None = None, *,
                 plan_tags: bool = False) -> dict[tuple[str, str], str]:
    """Return evidence only when reported cases match declarations exactly.

    Incomplete, duplicate, unknown, or non-passing results never establish a pass.
    Features with no recorded results remain unassessed.

    Cited tests (`checks` in the file) are keyed `(proof.CHECKS, node id)`. A run with an
    execution error keeps their failures and drops their passes, as for scenarios.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, Mapping) or data.get("version") != RESULTS_VERSION:
        raise ResultsError(f"{path}: not a ubiq scenario results file (version {RESULTS_VERSION})")
    if not isinstance(data.get("results"), list):
        raise ResultsError(f"{path}: results must be a list")
    root = Path(root).resolve()
    grouped: dict[str, list[Mapping[str, Any]]] = {}
    for result in data["results"]:
        if not isinstance(result, Mapping) or not isinstance(result.get("feature"), str):
            raise ResultsError(f"{path}: each result needs a string `feature`")
        feature = Path(result["feature"])
        try:
            rel = (feature if feature.is_absolute() else root / feature).resolve().relative_to(root).as_posix()
        except ValueError:
            continue
        grouped.setdefault(rel, []).append(result)
    outcomes: dict[tuple[str, str], str] = {}
    for rel, rows in grouped.items():
        feature = (declaration_root or root) / rel
        if not feature.is_file():
            continue
        try:
            cases, _ = _declarations(feature.read_text(encoding="utf-8"), plan_tags=plan_tags)
        except _gherkin().errors.CompositeParserException:
            continue
        labels = {label for _, _, tags in cases for label in tags}
        declarations = [(line, example) for line, example, _ in cases]
        counts = Counter(declarations)
        positions: dict[int, int] = defaultdict(int)
        expected = []
        for line, example in declarations:
            position = positions[line]
            positions[line] += 1
            expected.append((line, example, position if counts[(line, example)] > 1 else None))
        actual: list[tuple[Any, tuple[tuple[str, str], ...], Any] | None] = []
        for row in rows:
            example = row.get("example", {})
            if type(row.get("line")) is not int or not isinstance(example, Mapping) or not all(
                    isinstance(k, str) and isinstance(v, str)
                                                           for k, v in example.items()):
                actual.append(None)
            else:
                declaration = (int(row["line"]), tuple(sorted(example.items())))
                index = row.get("example_index") if counts[declaration] > 1 else None
                if index is not None and (type(index) is not int or index < 0):
                    actual.append(None)
                else:
                    actual.append((*declaration, index))
        invalid = (data.get("execution_error", False) is not False or len(set(expected)) != len(expected)
                   or len(set(actual)) != len(actual) or any(identity not in expected for identity in actual))
        for label in labels:
            wanted = [identity for identity, (_, _, tags) in zip(expected, cases) if label in tags]
            present = [row for row, identity in zip(rows, actual) if identity in wanted]
            # A real failure stays a failure even when the rest of the report is
            # unusable; invalid evidence may only withhold a pass.
            if any(row.get("outcome") == "failed" for row in present):
                outcomes[(rel, label)] = "failed"
            elif not invalid and len(present) == len(wanted) and all(row.get("outcome") == "passed" for row in present):
                outcomes[(rel, label)] = "passed"
    checks = data.get("checks", [])
    if not isinstance(checks, list):
        raise ResultsError(f"{path}: checks must be a list")
    broken = data.get("execution_error", False) is not False
    for row in checks:
        if not isinstance(row, Mapping) or not isinstance(row.get("test"), str):
            continue
        result = row.get("outcome")
        if result == "failed" or (result in ("passed", "skipped", "error") and not broken):
            outcomes[(CHECKS, row["test"])] = result
        elif result == "passed":
            outcomes[(CHECKS, row["test"])] = "error"
    return outcomes
