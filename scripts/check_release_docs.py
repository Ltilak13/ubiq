"""Check that release documentation matches the version being published.

Usage: python scripts/check_release_docs.py [--update-pin] VERSION [ROOT]

The README install pin must equal the release tag. `--update-pin` first
rewrites the pin to the tag, as the release workflow does for its version commit. The checked guides must not
call a feature unreleased, because everything on the release commit ships with
the tag. Remove or reword such claims before releasing.
"""

import re
import sys
from pathlib import Path

PIN = re.compile(r"ubiq\.git@([^\s'\"]+)")
STALE_CLAIM = re.compile(r"\bunreleased\b|\bon ubiq main\b", re.IGNORECASE)
CHECKED_DOCS = ("README.md", "docs/query.md", "examples/inventory/README.md")


def check(version: str, root: Path) -> list[str]:
    tag = "v" + version.removeprefix("v")
    problems = []
    pins = PIN.findall((root / "README.md").read_text())
    if not pins:
        problems.append("README.md: no install pin found")
    problems += [f"README.md: install pin {pin} must be {tag}" for pin in pins if pin != tag]
    for name in CHECKED_DOCS:
        path = root / name
        if not path.is_file():
            continue
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if STALE_CLAIM.search(line):
                problems.append(f"{name}:{number}: stale availability claim for {tag}: {line.strip()}")
    return problems


def update_pin(version: str, root: Path) -> None:
    tag = "v" + version.removeprefix("v")
    path = root / "README.md"
    path.write_text(PIN.sub(f"ubiq.git@{tag}", path.read_text()))


def main(argv: list[str]) -> int:
    args = argv[1:]
    update = args[:1] == ["--update-pin"]
    if update:
        args = args[1:]
    if len(args) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    root = Path(args[1]) if len(args) == 2 else Path(".")
    if update:
        update_pin(args[0], root)
    problems = check(args[0], root)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
