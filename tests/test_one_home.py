"""Facts that have one home: the feature list and the review object."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def test_features_page_keeps_no_hand_list_of_records() -> None:
    text = (ROOT / "docs/features.md").read_text(encoding="utf-8")
    outside = re.sub(
        r"<!-- ubiq:(readme:start|reference[^>]*) -->.*?<!-- (ubiq:readme:end|/ubiq:reference) -->",
        "",
        text,
        flags=re.DOTALL,
    )
    assert "](../src/ubiq/features/" not in outside.replace(
        "](../src/ubiq/features/)", ""
    )


def _untestable(node: object) -> list[object]:
    """Every `untestable` property definition under a schema node."""
    if isinstance(node, dict):
        return [v for k, v in node.items() if k == "untestable"] + [
            found for v in node.values() for found in _untestable(v)]
    return [found for v in node for found in _untestable(v)] if isinstance(node, list) else []


def test_plan_and_goal_schemas_reference_the_one_review_definition() -> None:
    schemas = ROOT / ".ubiq/schemas"
    home = yaml.safe_load((schemas / "tracking.yaml").read_text(encoding="utf-8"))
    assert "by" in home["properties"]["review"]["properties"]
    for name in ("plan.yaml", "goal.yaml"):
        text = (schemas / name).read_text(encoding="utf-8")
        assert "tracking.yaml#/properties/review" in text, name
        for found in _untestable(yaml.safe_load(text)):
            assert found == {"$ref": "tracking.yaml#/properties/untestable"}, name
