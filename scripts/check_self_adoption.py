"""Derive self-adoption from shipped features, criteria and scenario results."""
import argparse
import json
from collections import Counter
from pathlib import Path

from ubiq.plan import load_features
from ubiq.scenarios import load_results, parse
from ubiq.schemas import load_data

ROOT = Path(__file__).resolve().parents[1]
GOAL = ROOT / "docs/goals/self-adoption-goal.md"


def inventory(root: Path) -> tuple[dict, list[str]]:
    goal = root / GOAL.relative_to(ROOT)
    criteria = load_data(goal, frontmatter=True)["criteria"]
    shipped = {f.name for f in load_features(root / "src/ubiq/features") if f.status == "shipped"}
    names = [criterion["adopts"] for criterion in criteria.values() if isinstance(criterion.get("adopts"), str)]
    errors = [f"duplicate criterion: {name}" for name, n in Counter(names).items() if n != 1]
    errors += [f"missing criterion: {name}" for name in sorted(shipped - set(names))]
    errors += [f"unknown or unshipped criterion: {name}" for name in sorted(set(names) - shipped)]
    errors += [f"{label}: missing feature relation" for label, criterion in criteria.items()
               if not isinstance(criterion.get("adopts"), str)]
    return criteria, errors


def report(root: Path, results: Path, recipe_passed: bool) -> tuple[list[dict], list[str]]:
    goal = root / GOAL.relative_to(ROOT)
    feature = goal.with_suffix(".feature")
    criteria, errors = inventory(root)
    cases = parse(feature.read_text())
    raw = json.loads(results.read_text())
    outcomes = load_results(results, root)
    rows = []
    if not recipe_passed:
        errors.append("no-code recipe has not passed")
    for label, criterion in criteria.items():
        name = criterion.get("adopts")
        if not isinstance(name, str):
            continue
        matched = [case for case in cases if label in case.labels]
        recorded = [r for r in raw.get("results", [])
                    if Path(r["feature"]).resolve() == feature.resolve() and label in r["labels"]]
        before = len(errors)
        if criterion.get("scenario") is not True or len(matched) != 1:
            errors.append(f"{name}: expected exactly one scenario")
        elif len(recorded) != 1 or recorded[0]["scenario"] != matched[0].name:
            errors.append(f"{name}: scenario result missing or duplicated")
        elif outcomes.get((feature.relative_to(root).as_posix(), label)) != "passed":
            errors.append(f"{name}: scenario did not pass")
        rows.append({"feature": name, "criterion": label,
                     "result": ("unproved" if len(errors) != before or not recipe_passed else
                                "not applicable" if criterion.get("exemption_reason") else "adopted"),
                     "reason": criterion.get("exemption_reason")})
    return rows, errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("results", type=Path)
    parser.add_argument("--recipe-receipt", type=Path, required=True)
    args = parser.parse_args()
    rows, errors = report(ROOT, args.results, args.recipe_receipt.is_file())
    print(json.dumps({"features": rows, "errors": errors}, indent=2))
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
