"""Keep the shipped feature inventory and its stewardship table in sync."""

import re
from pathlib import Path

from ubiq.plan import load_features

ROOT = Path(__file__).resolve().parents[1]


def adoption_errors(text: str, shipped: set[str]) -> list[str]:
    lines = iter(text.splitlines())
    for line in lines:
        if line == "| Feature | Status | Evidence or rationale |":
            break
    else:
        return ["missing adoption table"]
    next(lines, None)  # column separator
    rows = []
    for line in lines:
        if not line.startswith("|"):
            break
        match = re.fullmatch(r"\|[ \t]*\[\[feature:([^\]]+)\]\][ \t]*\|([^|]*)\|([^|]*)\|", line)
        if match:
            rows.append(match.groups())
        else:
            rows.append((f"invalid row: {line}", "", ""))
    errors = []
    seen = set()
    for name, status, evidence in rows:
        if name in seen:
            errors.append(f"duplicate: {name}")
        seen.add(name)
        if name not in shipped:
            errors.append(f"not shipped or unknown: {name}")
        if status.strip() not in {"adopted", "not applicable"}:
            errors.append(f"unfinished status: {name}")
        if not evidence.strip():
            errors.append(f"missing evidence: {name}")
    errors.extend(f"missing: {name}" for name in sorted(shipped - seen))
    return errors


def test_shipped_features_have_adoption_evidence():
    features = load_features(ROOT / "src/ubiq/features")
    shipped = {feature.name for feature in features if feature.status == "shipped"}
    errors = adoption_errors((ROOT / ".ubiq/knowledge/feature-adoption.md").read_text(), shipped)
    assert not errors, "\n".join(errors)


def test_adoption_gate_rejects_missing_duplicate_and_unfinished_rows():
    header = "| Feature | Status | Evidence or rationale |\n| --- | --- | --- |\n"
    row = "| [[feature:one]] | deferred | |\n"
    errors = adoption_errors(header + row + row, {"one", "two"})
    assert set(errors) == {"duplicate: one", "unfinished status: one", "missing evidence: one", "missing: two"}
    assert adoption_errors(header + "| [[feature:planned]] | adopted | evidence |\n", set()) == [
        "not shipped or unknown: planned"
    ]


def test_examples_and_split_rows_do_not_satisfy_inventory():
    header = "| Feature | Status | Evidence or rationale |\n| --- | --- | --- |\n"
    example = "\n```\n| [[feature:one]] | adopted | evidence |\n```\n"
    assert "missing: one" in adoption_errors(header + example, {"one"})
    split = "| [[feature:one]] | adopted |\nevidence |\n"
    assert "missing: one" in adoption_errors(header + split, {"one"})
