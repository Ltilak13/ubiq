"""Shared schema primitives retain each consuming field's validation and edges."""
from pathlib import Path

import pytest

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.schemas import _annotations, _validator

ROOT = Path(__file__).resolve().parents[1]
INDEX = Index(load_config(ROOT))


@pytest.mark.parametrize("location,valid,invalid", [
    ("skill.json#/properties/description", ["text", " x "], ["", "  ", 1]),
    ("feature.json#/properties/name", ["a", "abc-12"], ["", "Upper", "a--b", 1]),
    ("overlay.json#/properties/uses", [[], ["a", "b"]], [["a", "a"], [" "], "a"]),
    ("decision.json#/properties/options", [["a"]], [[], ["a", "a"], [""]]),
    ("decision.json#/properties/outcome", [["a", "a"]], [[], [" "]]),
    ("symbol.json#/$defs/symbol/properties/feature", ["feature-one"], ["none", "Upper"]),
    ("glossary-record.json#/properties/aliases", [["a"]], [[], ["a", "a"], [""]]),
])
def test_consumers_keep_their_constraints(location, valid, invalid):
    _, validator = _validator(INDEX, ".ubiq/schemas/" + location)
    assert all(validator.is_valid(value) for value in valid)
    assert all(not validator.is_valid(value) for value in invalid)


def test_ref_siblings_keep_graph_annotations():
    decision = _annotations(INDEX, ".ubiq/schemas/decision.json")
    symbol = _annotations(INDEX, ".ubiq/schemas/symbol.json")
    assert any(a.steps == (("key", "supersedes"),) and a.ref.edge == "supersedes"
               and a.ref.single for a in decision)
    assert any(a.steps[-1] == ("key", "feature") and a.ref.edge == "owned-by"
               and a.ref.single for a in symbol)
