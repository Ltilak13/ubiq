"""Shared schema primitives retain each consuming field's validation and edges."""
from pathlib import Path

import pytest

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.schemas import _annotations, _validator

ROOT = Path(__file__).resolve().parents[1]
INDEX = Index(load_config(ROOT))


@pytest.mark.parametrize("location,valid,invalid", [
    ("skill.yaml#/properties/description", ["text", " x "], ["", "  ", 1]),
    ("feature.yaml#/properties/name", ["a", "abc-12"], ["", "Upper", "a--b", 1]),
    ("overlay.yaml#/properties/uses", [[], ["a", "b"]], [["a", "a"], [" "], "a"]),
    ("decision.yaml#/properties/options", [["a"]], [[], ["a", "a"], [""]]),
    ("decision.yaml#/properties/outcome", [["a", "a"]], [[], [" "]]),
    ("symbol.yaml#/$defs/symbol/properties/feature", ["feature-one"], ["none", "Upper"]),
    ("glossary-record.yaml#/properties/aliases", [["a"]], [[], ["a", "a"], [""]]),
])
def test_consumers_keep_their_constraints(location, valid, invalid):
    _, validator = _validator(INDEX, ".ubiq/schemas/" + location)
    assert all(validator.is_valid(value) for value in valid)
    assert all(not validator.is_valid(value) for value in invalid)


def test_ref_siblings_keep_graph_annotations():
    decision = _annotations(INDEX, ".ubiq/schemas/decision.yaml")
    symbol = _annotations(INDEX, ".ubiq/schemas/symbol.yaml")
    assert any(a.steps == (("key", "supersedes"),) and a.ref.edge == "supersedes"
               and a.ref.single for a in decision)
    assert any(a.steps[-1] == ("key", "feature") and a.ref.edge == "owned-by"
               and a.ref.single for a in symbol)


def _subschemas(node, path):
    if isinstance(node, dict):
        yield path, node
        for key, value in node.items():
            if key in ("properties", "$defs", "patternProperties"):
                for name, sub in (value or {}).items():
                    yield from _subschemas(sub, f"{path}/{key}/{name}")
            elif key in ("oneOf", "anyOf", "allOf", "prefixItems"):
                for i, sub in enumerate(value):
                    yield from _subschemas(sub, f"{path}/{key}/{i}")
            elif key in ("items", "additionalProperties", "not", "if", "then", "else",
                         "contains", "propertyNames"):
                yield from _subschemas(value, f"{path}/{key}")
    elif isinstance(node, list):
        for i, sub in enumerate(node):
            yield from _subschemas(sub, f"{path}/{i}")


def test_no_schema_restates_a_primitive():
    import yaml
    schemas = ROOT / ".ubiq" / "schemas"
    primitives = yaml.safe_load((schemas / "primitives.yaml").read_text())["$defs"]
    scalars = {name: (d["type"], d["pattern"]) for name, d in primitives.items()
               if isinstance(d.get("type"), str) and d["type"] != "array" and "pattern" in d}
    assert {"slug", "nonBlankText"} <= set(scalars)
    found = []
    for file in sorted(schemas.glob("*.yaml")):
        if file.name == "primitives.yaml":
            continue
        for path, sub in _subschemas(yaml.safe_load(file.read_text()), ""):
            for name, (kind, pattern) in scalars.items():
                if (sub.get("type"), sub.get("pattern")) == (kind, pattern) and "$ref" not in sub:
                    found.append(f"{file.name}#{path} restates primitives.yaml#/$defs/{name}")
    assert not found, "\n".join(found)
