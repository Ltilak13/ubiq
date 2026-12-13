"""Derive self-adoption from shipped features, criteria and scenario results."""
import argparse
import json
from pathlib import Path

from ubiq.adoption import criterion_inventory, criterion_proofs
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.plan import load_features

ROOT = Path(__file__).resolve().parents[1]
GOAL = ROOT / "docs/goals/self-adoption-goal.md"


def inventory(root: Path) -> tuple[dict, list[str]]:
    goal = root / GOAL.relative_to(ROOT)
    index = Index(load_config(root))
    shipped = {f.name for f in load_features(root / "src/ubiq/features", index=index) if f.status == "shipped"}
    return criterion_inventory(root, goal, shipped, index)


def report(root: Path, results: Path, recipe_passed: bool) -> tuple[list[dict], list[str]]:
    goal = root / GOAL.relative_to(ROOT)
    criteria, errors = inventory(root)
    proofs = criterion_proofs(root, goal, criteria, results)
    rows = []
    if not recipe_passed:
        errors.append("no-code recipe has not passed")
    for label, criterion in criteria.items():
        name = criterion.get("adopts")
        if not isinstance(name, str):
            continue
        proof, error = proofs[label]
        if error:
            errors.append(f"{name}: {error}")
        rows.append({"feature": name, "criterion": label,
                     "result": ("unproved" if proof != "passed" or not recipe_passed else
                                "not applicable" if criterion.get("exemption_reason") else "adopted"),
                     "reason": criterion.get("exemption_reason")})
    return rows, errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("results", type=Path)
    parser.add_argument("--recipe-receipt", type=Path, required=True)
    args = parser.parse_args()
    receipt = args.recipe_receipt
    recipe_passed = receipt.is_file() and receipt.read_bytes() == b"passed\n"
    rows, errors = report(ROOT, args.results, recipe_passed)
    print(json.dumps({"features": rows, "errors": errors}, indent=2))
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
