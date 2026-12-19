"""Copy the schemas the starter uses from `.ubiq/schemas/` into `examples/starter/`.

Usage: sync_starter_schemas.py [--check]. A copy drops each `x-ubiq` annotation, which
names reader symbols in this repository's code, so a starter repository has no such
symbol to resolve. `--check` exits 1 when a copy differs from what the write would make.
"""

import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ("goal.yaml", "feature.yaml", "tracking.yaml", "primitives.yaml")
SOURCE = ROOT / ".ubiq" / "schemas"
TARGET = ROOT / "examples" / "starter" / ".ubiq" / "schemas"


def strip(node: Any) -> Any:
    """The schema without its `x-ubiq` annotations."""
    if isinstance(node, dict):
        return {key: strip(value) for key, value in node.items() if key != "x-ubiq"}
    if isinstance(node, list):
        return [strip(item) for item in node]
    return node


def expected(name: str) -> dict[str, Any]:
    return strip(yaml.safe_load((SOURCE / name).read_text()))


def stale() -> list[str]:
    """The starter schemas that differ from their source."""
    return [name for name in SCHEMAS
            if not (TARGET / name).is_file() or yaml.safe_load((TARGET / name).read_text()) != expected(name)]


def main(argv: list[str]) -> int:
    if "--check" in argv:
        names = stale()
        for name in names:
            print(f"examples/starter/.ubiq/schemas/{name} is stale; run scripts/sync_starter_schemas.py")
        return 1 if names else 0
    TARGET.mkdir(parents=True, exist_ok=True)
    for name in SCHEMAS:
        (TARGET / name).write_text(yaml.safe_dump(expected(name), sort_keys=False, width=100))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
