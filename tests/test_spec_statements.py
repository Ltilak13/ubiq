"""Statements in docs/spec.md that the repository itself would contradict."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = (ROOT / "docs" / "spec.md").read_text()


def test_spec_lists_w012_the_criterion_form_of_w017():
    assert re.search(r"^- `W012` ", SPEC, re.MULTILINE)


def test_spec_does_not_claim_the_schemas_copy_the_tracking_fields():
    assert "exact copy" not in SPEC
    for name in ("goal", "feature"):
        text = (ROOT / ".ubiq" / "schemas" / f"{name}.yaml").read_text()
        assert "tracking.yaml#/" in text


def test_spec_cites_the_decision_that_is_in_force():
    assert "decisions/0006-" not in SPEC
    assert "decisions/0020-" in SPEC


def test_spec_names_every_symbol_record():
    records = {p.name for p in (ROOT / "src" / "ubiq").glob("*.md")}
    for name in records:
        assert f"src/ubiq/{name}" in SPEC


def test_spec_does_not_name_plans_as_the_only_records():
    assert "are the records here" not in SPEC
