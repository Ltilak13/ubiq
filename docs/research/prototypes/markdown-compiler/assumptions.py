#!/usr/bin/env python3
"""Report what each result of a compiled module record assumes, as JSON.

A throwaway prototype for decision 0047 (docs/decisions/0047-assumption-report.md). It reads a
module record with compile.py, which it imports and does not change, and lists the context Γ of
each result `Γ ⊢ φ`:

- adapters: each function with `form: bound`. Its contract is taken as given. The report names
  the scenarios that call it and the rules that quantify over it.
- may_not_end: each procedure that says "This procedure may not end." It has no termination
  proof, so only its scenarios check it.
- bounded_check: the depth, start states, actions, and argument values of the search that
  `compile.py --run` makes, and each rule that it checks on every state it reaches. An adapter
  has no model, so the search does not run it.

The trusted base that every module shares is in trusted-base.md, not in this report.

Usage:
    python assumptions.py MODULE.md [--depth N]
"""

from __future__ import annotations

import argparse
import importlib.util
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAY_NOT_END = "This procedure may not end."
DEFAULT_DEPTH = 3  # the default of `compile.py --depth`


def _load_compiler():
    """Import compile.py by path. Its dataclasses need the module in sys.modules."""
    name = "markdown_compiler_prototype"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE / "compile.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _procedure_headings(m) -> dict[str, int]:
    """The line of each `### NAME` heading under `## Procedures`."""
    out, section = {}, None
    for i in range(m.body_start, len(m.lines)):
        line = m.lines[i]
        if line.startswith("## "):
            section = line[3:].strip().lower()
        elif line.startswith("### ") and section == "procedures":
            out[line[4:].strip()] = i + 1
    return out


def _may_not_end(m) -> dict[str, int]:
    """Each procedure whose section states the opt-in sentence, with the sentence's line."""
    out, section, sub = {}, None, None
    for i in range(m.body_start, len(m.lines)):
        line = m.lines[i]
        if line.startswith("## "):
            section, sub = line[3:].strip().lower(), None
        elif line.startswith("### "):
            sub = line[4:].strip()
        elif section == "procedures" and sub and line.strip() == MAY_NOT_END:
            out[sub] = i + 1
    return out


def _scenarios_calling(m, name: str) -> list[str]:
    return [sc.name for sc in m.scenarios if any(st.match and st.match[1] == name for st in sc.steps)]


def _rule_actions(rule: tuple, actions: list[str]) -> list[str]:
    """The actions that a rule's statement ranges over."""
    if rule[0] == "idempotent":
        return [rule[1]]
    if rule[0] == "conserve":
        return list(rule[1])
    return list(actions)  # "by-type" and "frame" hold for every action


def report(path: Path, depth: int = DEFAULT_DEPTH) -> dict:
    mc = _load_compiler()
    m = mc.Module(path)
    m.compile()
    bound = [n for n, fn in m.functions.items() if fn.get("form") == "bound"]
    # A bound function is hand-written, so it has no procedure, and C016 is expected for it.
    diagnostics = [
        {"line": d.line, "code": d.code, "message": d.message, "warning": d.warning}
        for d in m.diags
        if not (d.code == "C016" and any(f'"{n}" has no procedure' in d.message for n in bound))
    ]
    actions = [n for n, fn in m.functions.items() if fn["kind"] == "action"]
    explored = [n for n in actions if n not in bound]
    rules = [(line, sentence, r) for line, sentence, r in m.rule_ir]

    adapters = []
    for name in bound:
        fn = m.functions[name]
        adapters.append({
            "function": name,
            "line": m.fm_line(name),
            "kind": fn["kind"],
            "phrase": fn["phrase"],
            "params": dict(fn.get("params", {})),
            "result": fn.get("result", m.state if fn["kind"] == "action" else None),
            "errors": list(fn.get("errors", [])),
            "requires": list(fn.get("requires", [])),
            "ensures": list(fn.get("ensures", [])),
            "taken_as_given": True,
            "used_by_scenarios": _scenarios_calling(m, name),
            "used_by_rules": [sentence for _, sentence, r in rules if name in _rule_actions(r, actions)],
        })

    headings = _procedure_headings(m)
    may_not_end = [
        {"procedure": name, "line": line, "heading_line": headings.get(name),
         "termination_proof": False, "checked_by_scenarios": _scenarios_calling(m, name)}
        for name, line in _may_not_end(m).items()
    ]

    values = {t: list(v) for t, v in m.domains().items()}
    cases = sum(
        len(list(itertools.product(*(values.get(t, []) for t in m.functions[n].get("params", {}).values()))))
        for n in explored
    )
    checked = [(line, sentence, r) for line, sentence, r in rules if r[0] in ("idempotent", "conserve", "by-type")]
    bounded_check = {
        "depth": depth,
        "start_states": [f"the empty {m.state}"] + [f"the {i}" for i, sp in m.instances.items() if sp["type"] == m.state],
        "actions": explored,
        "values": values,
        "cases_per_state": cases,
        "rules": [{"rule": sentence, "line": line, "kind": r[0],
                   "not_explored": [n for n in _rule_actions(r, actions) if n in bound]}
                  for line, sentence, r in checked],
    }
    return {
        "module": m.name,
        "source": str(path),
        "adapters": adapters,
        "may_not_end": may_not_end,
        "bounded_check": bounded_check,
        "diagnostics": diagnostics,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("module", type=Path)
    ap.add_argument("--depth", type=int, default=DEFAULT_DEPTH)
    a = ap.parse_args()
    out = report(a.module, a.depth)
    print(json.dumps(out, indent=2))
    return 1 if any(not d["warning"] for d in out["diagnostics"]) else 0


if __name__ == "__main__":
    sys.exit(main())
