#!/usr/bin/env python3
"""Check the measure of each loop in a Markdown module record by syntax, with no prover.

A throwaway prototype of decision 0048 (docs/decisions/0048-measure-check.md), which amends
decision 0010. It is not part of the ubiq package, and its grammar covers only the loop forms
and the few step patterns that the fixtures in tests/fixtures/measure-check/ use. compile.py has
no loops, so this checker parses its own small records.

A record declares `types` (each with a JSON Schema `schema`) and `fields` (field name to type
name) in its frontmatter. Under `## Procedures`, each `### name` holds an ordered list of steps,
nested by three spaces. A loop is one of:

    For each <thing>:
    Repeat at most <N> times:
    Repeat while <condition>. The <field> decreases each time.

Usage:
    python measure_check.py MODULE.md [MODULE.md ...]
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

MAY_NOT_END = "This procedure may not end."
LOOP_FORMS = '"For each …", "Repeat while …", or "Repeat at most N times …"'
# Bounds on a value that a condition can show, as (field, comparison, operand).
CONDITION = re.compile(r"^the (?P<field>[a-z ]+?) is (?P<op>more than|at least|less than|at most) (?P<operand>.+)$")
FOR_EACH = re.compile(r"^For each .+:$")
REPEAT_AT_MOST = re.compile(r"^Repeat at most (?P<n>\d+) times:$")
REPEAT_WHILE = re.compile(r"^Repeat while (?P<cond>.+?)\.(?: The (?P<measure>[a-z ]+) decreases each time\.)?(?::)?$")
LOOPISH = re.compile(r"^(Repeat|While|Loop|Until|Do)\b")
IF_BLOCK = re.compile(r"^If (?P<cond>.+):$")
OTHERWISE = "Otherwise:"
IF_EXIT = re.compile(r"^If (?P<cond>.+), (?:stop|fail with [a-z ]+)\.$")
EXIT = re.compile(r"^(?:Stop|Fail with [a-z ]+)\.$")
DECREASE = re.compile(r"^Decrease the (?P<field>[a-z ]+?) by (?P<amount>.+)\.$")
RAISE = re.compile(r"^(?:Increase the (?P<inc>[a-z ]+?) by .+|Set the (?P<set>[a-z ]+?) to .+)\.$")


@dataclass
class Diagnostic:
    line: int
    code: str
    message: str


@dataclass
class Step:
    text: str
    line: int
    children: list[Step] = field(default_factory=list)


@dataclass
class Facts:
    """What the conditions on one path show about the measure, before the next step."""

    least: int | None = None  # the measure is at least this number
    at_least: frozenset[str] = frozenset()  # the measure is at least each of these fields
    lowered: bool = False
    choices: tuple[str, ...] = ()  # the branch conditions that select this path


@dataclass
class Module:
    path: Path
    types: dict[str, dict]
    fields: dict[str, str]
    procedures: dict[str, tuple[int, bool, list[Step]]]  # name: (line, may not end, steps)
    diagnostics: list[Diagnostic] = field(default_factory=list)

    def minimum(self, name: str) -> int | None:
        schema = self.types.get(self.fields.get(name, ""), {}).get("schema", {})
        return schema.get("minimum") if schema.get("type") == "integer" else None


def parse(path: Path) -> Module:
    lines = path.read_text(encoding="utf-8").splitlines()
    end = lines.index("---", 1)
    front = yaml.safe_load("\n".join(lines[1:end])) or {}
    procedures: dict[str, tuple[int, bool, list[Step]]] = {}
    in_procedures, name = False, ""
    stack: list[tuple[int, list[Step]]] = []
    for number, raw in enumerate(lines[end + 1:], start=end + 2):
        if raw.startswith("## "):
            in_procedures = raw == "## Procedures"
            continue
        if not in_procedures:
            continue
        if raw.startswith("### "):
            name = raw[4:].strip()
            procedures[name] = (number, False, [])
            stack = [(-1, procedures[name][2])]
            continue
        item = re.match(r"^( *)\d+\. (.+)$", raw)
        if name and item:
            depth = len(item.group(1)) // 3
            while stack[-1][0] >= depth:
                stack.pop()
            step = Step(item.group(2).strip(), number)
            stack[-1][1].append(step)
            stack.append((depth, step.children))
        elif name and raw.strip() == MAY_NOT_END:
            line, _, steps = procedures[name]
            procedures[name] = (line, True, steps)
    return Module(path, front.get("types") or {}, front.get("fields") or {}, procedures)


def check(path: Path) -> list[Diagnostic]:
    module = parse(path)
    for _, may_not_end, steps in module.procedures.values():
        _walk_loops(module, steps, may_not_end)
    return module.diagnostics


def _walk_loops(module: Module, steps: list[Step], may_not_end: bool) -> None:
    for step in steps:
        if FOR_EACH.match(step.text) or REPEAT_AT_MOST.match(step.text):
            pass  # a finite form needs no measure
        elif m := REPEAT_WHILE.match(step.text):
            if not may_not_end:
                _check_measure(module, step, m["cond"], m["measure"])
        elif LOOPISH.match(step.text):
            module.diagnostics.append(Diagnostic(step.line, "M009", f'"{step.text}" is not a loop form. Use {LOOP_FORMS}.'))
        _walk_loops(module, step.children, may_not_end)


def _check_measure(module: Module, loop: Step, condition: str, measure: str | None) -> None:
    report = module.diagnostics.append
    if measure is None:
        report(Diagnostic(loop.line, "M001", '"Repeat while" has no measure. Follow it with "The <field> decreases each time."'))
        return
    if measure not in module.fields:
        report(Diagnostic(loop.line, "M002", f'the measure "{measure}" is not a declared field'))
        return
    if module.minimum(measure) is None:
        report(Diagnostic(loop.line, "M003", f'the measure "{measure}" has the type "{module.fields[measure]}", which is not a whole number with a minimum'))
        return
    start = _assume(Facts(), measure, condition, holds=True)
    start.choices = ()  # every path of the body starts where the loop condition holds
    for facts in _paths(module, loop.children, measure, start):
        if not facts.lowered:
            where = " and ".join(facts.choices) or "goes through no branch"
            report(Diagnostic(loop.line, "M004", f'the body does not lower "{measure}" on the path where {where}'))


def _paths(module: Module, steps: list[Step], measure: str, facts: Facts) -> list[Facts]:
    """The facts at the end of each path through `steps` that reaches the end. A path that stops or fails leaves the loop."""
    paths = [facts]
    for index, step in enumerate(steps):
        following: list[Facts] = []
        for current in paths:
            following.extend(_step(module, steps, index, step, measure, current))
        paths = following
    return paths


def _step(module: Module, steps: list[Step], index: int, step: Step, measure: str, facts: Facts) -> list[Facts]:
    text = step.text
    if EXIT.match(text):
        return []
    if m := IF_EXIT.match(text):
        return [_assume(facts, measure, m["cond"], holds=False)]
    if m := IF_BLOCK.match(text):
        otherwise = steps[index + 1].children if index + 1 < len(steps) and steps[index + 1].text == OTHERWISE else []
        yes = _paths(module, step.children, measure, _assume(facts, measure, m["cond"], holds=True))
        no = _paths(module, otherwise, measure, _assume(facts, measure, m["cond"], holds=False))
        return yes + no
    if text == OTHERWISE:
        return [facts]  # walked with its "If"
    if FOR_EACH.match(text) or REPEAT_AT_MOST.match(text) or REPEAT_WHILE.match(text):
        return [facts]  # an inner loop may run no times, so it lowers nothing on this path
    if (m := DECREASE.match(text)) and m["field"] == measure:
        return [_decrease(module, step, measure, m["amount"], facts)]
    if (m := RAISE.match(text)) and measure in (m["inc"], m["set"]):
        module.diagnostics.append(Diagnostic(step.line, "M007", f'"{text}" raises or sets the measure "{measure}". The check cannot decide a measure that rises.'))
        return [Facts(facts.least, facts.at_least, True, facts.choices)]  # reported once, here
    if re.search(rf"\bthe {re.escape(measure)}\b", text):
        module.diagnostics.append(Diagnostic(step.line, "M008", f'"{text}" names the measure "{measure}", but the check cannot read the step'))
        return [Facts(facts.least, facts.at_least, True, facts.choices)]
    return [facts]


def _decrease(module: Module, step: Step, measure: str, amount: str, facts: Facts) -> Facts:
    minimum = module.minimum(measure)
    assert minimum is not None
    lowered = Facts(None, frozenset(), True, facts.choices)
    if amount.isdigit():
        size = int(amount)
        if size < 1:
            module.diagnostics.append(Diagnostic(step.line, "M005", f'"{step.text}" lowers "{measure}" by {size}. Lower it by 1 or more.'))
            return lowered
        if facts.least is None or facts.least - size < minimum:
            module.diagnostics.append(Diagnostic(step.line, "M006", f'"{step.text}" can take "{measure}" below its minimum of {minimum}. '
                                                 f'Guard it first, such as with "If the {measure} is less than {size + minimum}, stop."'))
        return Facts(None if facts.least is None else facts.least - size, frozenset(), True, facts.choices)
    by = amount.removeprefix("the ")
    least = module.minimum(by) if by in module.fields else None
    if least is None or least < 1:
        module.diagnostics.append(Diagnostic(step.line, "M005", f'"{step.text}": "{amount}" can be 0. Lower "{measure}" by 1 or more, '
                                             "or by a value whose type has a minimum of 1 or more."))
        return lowered
    if by not in facts.at_least or minimum > 0:
        module.diagnostics.append(Diagnostic(step.line, "M006", f'"{step.text}" can take "{measure}" below its minimum of {minimum}. '
                                             f'Guard it first, such as with "If the {measure} is less than {amount}, stop."'))
    return lowered


def _assume(facts: Facts, measure: str, condition: str, holds: bool) -> Facts:
    """The facts after `condition` holds or fails. Only a bound on the measure adds a fact."""
    choice = condition if holds else f"not {condition}"
    least, at_least = facts.least, facts.at_least
    m = CONDITION.match(condition)
    if m and m["field"] == measure:
        op = m["op"] if holds else {"more than": "at most", "at least": "less than", "less than": "at least", "at most": "more than"}[m["op"]]
        operand = m["operand"]
        if operand.isdigit() and op in ("more than", "at least"):
            bound = int(operand) + (op == "more than")
            least = bound if least is None else max(least, bound)
        elif operand.startswith("the ") and op in ("more than", "at least"):
            at_least = at_least | {operand.removeprefix("the ")}
    return Facts(least, at_least, facts.lowered, facts.choices + (f'"{choice}"',))


def main(argv: list[str]) -> int:
    failed = False
    for name in argv:
        for d in check(Path(name)):
            print(f"{name}:{d.line}: {d.code} {d.message}")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
