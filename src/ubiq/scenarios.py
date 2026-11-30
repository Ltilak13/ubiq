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

import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from gherkin.dialect import Dialect
from gherkin.errors import CompositeParserException
from gherkin.parser import Parser

from .check import Diagnostic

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


def parse(text: str) -> list[Scenario]:
    """The scenarios of a feature file, each with the criterion labels it is tagged with."""
    try:
        return _declarations(text)[1]
    except CompositeParserException:
        return _tolerant_declarations(text)[1]


def bound(criteria: Mapping[str, Any]) -> list[str]:
    """The labels of the criteria that a scenario accepts."""
    return [ac for ac, c in criteria.items() if isinstance(c, Mapping) and c.get("scenario") is True]


def diagnostics(goals: Iterable[tuple[Path, Mapping[str, Any]]]) -> list[Diagnostic]:
    """E016 for each bound criterion without a scenario, and each tag that names no bound criterion."""
    found: list[Diagnostic] = []
    for path, data in goals:
        criteria = data.get("criteria") if isinstance(data, Mapping) else None
        if not isinstance(criteria, Mapping):
            continue
        want = bound(criteria)
        feature = feature_of(path)
        if not feature.is_file():
            found += [Diagnostic("E016", f"criterion {ac} sets scenario: true, but {feature.name} "
                                         f"does not exist", path, 1) for ac in want]
            continue
        scenarios = parse(feature.read_text(encoding="utf-8"))
        tagged = {label for s in scenarios for label in s.labels}
        found += [Diagnostic("E016", f"criterion {ac} sets scenario: true, but no scenario in "
                                     f"{feature.name} is tagged @{ac}", path, 1)
                  for ac in want if ac not in tagged]
        for scenario in scenarios:
            for label in scenario.labels:
                if label not in want:
                    reason = ("names no criterion of" if label not in criteria
                              else "names a criterion without scenario: true in")
                    found.append(Diagnostic("E016", f"scenario '{scenario.name}' is tagged @{label}, "
                                                    f"which {reason} {path.name}", feature, scenario.line))
    return found


def _tolerant_declarations(text: str) -> tuple[list[Any], list[Scenario]]:
    """Keep diagnostics useful while a feature is being edited and is invalid."""
    found: list[Scenario] = []
    pending: list[str] = []
    feature_labels: list[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("@"):
            pending += TAG_RE.findall(stripped.split("#", 1)[0])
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
    document = Parser().parse(text)
    feature = document.get("feature") or {}
    dialect = Dialect.for_name(feature.get("language", "en"))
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


def load_results(path: Path, root: Path, declaration_root: Path | None = None, *,
                 plan_tags: bool = False) -> dict[tuple[str, str], str]:
    """Return evidence only when reported cases match declarations exactly.

    Incomplete, duplicate, unknown, or non-passing results never establish a pass.
    Features with no recorded results remain unassessed.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, Mapping) or data.get("version") != RESULTS_VERSION:
        raise ValueError(f"{path}: not a ubiq scenario results file (version {RESULTS_VERSION})")
    if not isinstance(data.get("results"), list):
        raise TypeError(f"{path}: results must be a list")
    root = Path(root).resolve()
    grouped: dict[str, list[Mapping[str, Any]]] = {}
    for result in data["results"]:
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
        except CompositeParserException:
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
    return outcomes
