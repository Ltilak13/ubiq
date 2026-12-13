"""Validate the plan records and targeted cases against plan.yaml and a LinkML-generated schema.

Usage: python docs/research/prototypes/linkml-trial/compare.py GENERATED.json
Prints a Markdown table of each case's verdict under both schemas.
"""
import copy
import json
import sys
from pathlib import Path

from jsonschema import Draft201909Validator, Draft202012Validator

from ubiq.schemas import load_data, load_schema

ROOT = Path(__file__).resolve().parents[4]
GENERATED = Path(sys.argv[1])
current = Draft202012Validator(load_schema(ROOT, ROOT / ".ubiq/schemas/plan.yaml"))
generated = Draft201909Validator(json.loads(GENERATED.read_text()))

def verdicts(value):
    return current.is_valid(value), generated.is_valid(value)

rows = []
for path in sorted((ROOT / "docs/plans").glob("*.md")):
    rows.append((f"record {path.name}", *verdicts(load_data(path, frontmatter=True))))

base = {"name": "p", "status": "active", "issue": 1, "trunk": "main",
        "steps": {"a": {"requires": []}}}
def case(label, mutate):
    v = copy.deepcopy(base); mutate(v); rows.append((label, *verdicts(v)))
step = lambda v: v["steps"]["a"]
case("valid minimal plan", lambda v: None)
case("pr as one integer", lambda v: step(v).update(pr=501))
case("pr as a list", lambda v: step(v).update(pr=[501, 502]))
case("scenario: true", lambda v: step(v).update(scenario=True))
case("INVALID step key not a slug", lambda v: v["steps"].update({"Bad Key": {"requires": []}}))
case("INVALID step as a bare list", lambda v: v["steps"].update(b=[]))
case("INVALID requires repeated", lambda v: step(v).update(requires=["x", "x"]))
case("INVALID checks repeated", lambda v: step(v).update(checks=["tests/t.py::a", "tests/t.py::a"]))
case("INVALID branch: null", lambda v: step(v).update(branch=None))
case("INVALID moved_from without issue", lambda v: step(v).update(moved_from={"plan": "q", "step": "a", "reason": "split", "description": "d"}))
case("INVALID scenario: false", lambda v: step(v).update(scenario=False))
case("INVALID status: open", lambda v: step(v).update(status="open"))
case("INVALID unknown step field", lambda v: step(v).update(typo=1))
case("INVALID empty steps", lambda v: v.update(steps={}))

agree = sum(c == g for _, c, g in rows)
print("| Case | plan.yaml | generated |\n| --- | --- | --- |")
for label, c, g in rows:
    mark = "" if c == g else " **differs**"
    print(f"| {label} | {'accepts' if c else 'rejects'} | {'accepts' if g else 'rejects'}{mark} |")
print(f"\n{agree} of {len(rows)} agree")
