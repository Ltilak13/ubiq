"""Check that release documentation matches the version being published.

Usage: python scripts/check_release_docs.py [--update-pin] VERSION [ROOT]

Every ubiq pin in PINNED_DOCS must equal the release tag: pip installs
(`ubiq.git@TAG`, `Ltilak13/ubiq@TAG`), the GitHub Action (`uses: Ltilak13/ubiq@TAG`),
and pre-commit revisions (`rev: TAG` under the ubiq repository). README.md must
have one; the other files are checked when present. `--update-pin` first
rewrites every pin to the tag, as the release workflow does for its version
commit. The checked guides must not call a feature unreleased, because
everything on the release commit ships with the tag. Remove or reword such
claims before releasing.
"""

import re
import sys
from pathlib import Path

VERSION = r"([^\s'\"`]+)"
PINS = (
    re.compile(r"ubiq\.git@" + VERSION),
    re.compile(r"Ltilak13/ubiq@" + VERSION),
    re.compile(r"Ltilak13/ubiq[\s'\"]*\n[#\s]*rev:\s*" + VERSION),
)
# The release workflow commits these files with the version; keep its list in step.
PINNED_DOCS = (
    "README.md",
    ".pre-commit-hooks.yaml",
    "docs/guide.md",
    "docs/no-code-checks.md",
    "examples/no-code-checks/.pre-commit-config.yaml",
    "skills/apply-ubiq/SKILL.md",
)
STALE_CLAIM = re.compile(r"\bunreleased\b|\bon ubiq main\b", re.IGNORECASE)
CHECKED_DOCS = ("README.md", "docs/query.md", "examples/inventory/README.md")


def check(version: str, root: Path) -> list[str]:
    tag = "v" + version.removeprefix("v")
    problems = []
    for name in PINNED_DOCS:
        path = root / name
        if not path.is_file() and name != "README.md":
            continue
        text = path.read_text() if path.is_file() else ""
        pins = [match.group(1) for pattern in PINS for match in pattern.finditer(text)]
        if not pins:
            problems.append(f"{name}: no install pin found")
        problems += [f"{name}: install pin {pin} must be {tag}" for pin in pins if pin != tag]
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
    for name in PINNED_DOCS:
        path = root / name
        if not path.is_file():
            continue
        text = path.read_text()
        for pattern in PINS:
            text = pattern.sub(lambda match: match.group(0)[: match.start(1) - match.start(0)] + tag, text)
        path.write_text(text)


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
