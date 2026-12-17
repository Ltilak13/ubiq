"""Check that release documentation matches the version being published.

Usage: python scripts/check_release_docs.py [--update-pin] VERSION [ROOT]
       python scripts/check_release_docs.py --pinned [ROOT]

Every ubiq pin in PINNED_DOCS must equal the release tag: pip installs
(`ubiq.git@TAG`, `Ltilak13/ubiq@TAG`), the GitHub Action (`uses: Ltilak13/ubiq@TAG`),
and pre-commit revisions (`rev: TAG` under the ubiq repository). README.md must
have one, and an install line that names the `ubiq[gherkin]` extra; the other files are checked
when present. `--update-pin` first rewrites every pin to the tag, as the release workflow does for its version
commit. The checked guides must not call a feature unreleased, because
everything on the release commit ships with the tag. Remove or reword such
claims before releasing.

`--pinned` reads the tag that each pinned doc names from git and fails when
the doc names a subcommand (`ubiq next`) or a hook id (`id: ubiq-maps`) that
this checkout defines and the tag lacks. A tag that git cannot resolve is
skipped, so fetch tags first.
"""

import re
import subprocess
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


def check_install_docs(root: Path) -> list[str]:
    """README.md must show the install line with the `gherkin` extra, for scenario checks."""
    path = root / "README.md"
    if path.is_file() and re.search(r"ubiq\[gherkin\]\s*@\s*git\+\S*ubiq\.git@", path.read_text()):
        return []
    return ["README.md: no install line names the extra: pip install 'ubiq[gherkin] @ git+...ubiq.git@TAG'"]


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


SUBCOMMAND = re.compile(r"""add_parser\(\s*["']([\w-]+)["']""")
HOOK_ID = re.compile(r"^\s*-\s*id:\s*(\S+)", re.MULTILINE)
SUBCOMMAND_USE = re.compile(r"(?:^[ \t]*(?:\$ )?|`)ubiq ([a-z][a-z-]*)", re.MULTILINE)
HOOK_USE = re.compile(r"\bid:\s*(ubiq-[\w-]+)")
CLI = "src/ubiq/cli.py"
HOOKS = ".pre-commit-hooks.yaml"


def _tag_file(root: Path, tag: str, name: str) -> str | None:
    """The text of `name` at `tag`, or None when git cannot resolve either."""
    done = subprocess.run(["git", "-C", str(root), "show", f"{tag}:{name}"], capture_output=True, text=True,
                          check=False)
    return done.stdout if done.returncode == 0 else None


def _names(text: str | None, pattern: re.Pattern[str]) -> set[str]:
    return set(pattern.findall(text)) if text else set()


def check_pinned(root: Path) -> list[str]:
    """Docs that name a subcommand or hook id which the tag they pin lacks."""
    current_cli = (root / CLI).read_text() if (root / CLI).is_file() else ""
    current_hooks = (root / HOOKS).read_text() if (root / HOOKS).is_file() else ""
    commands = _names(current_cli, SUBCOMMAND)
    hooks = _names(current_hooks, HOOK_ID)
    problems = []
    for name in PINNED_DOCS:
        path = root / name
        if not path.is_file():
            continue
        text = path.read_text()
        for tag in sorted({match.group(1) for pattern in PINS for match in pattern.finditer(text)}):
            cli = _tag_file(root, tag, CLI)
            if cli is None:
                continue
            known = _names(cli, SUBCOMMAND)
            known_hooks = _names(_tag_file(root, tag, HOOKS), HOOK_ID)
            for word in sorted(set(SUBCOMMAND_USE.findall(text)) & commands - known):
                problems.append(f"{name}: names `ubiq {word}`, which {tag} lacks")
            for hook in sorted(set(HOOK_USE.findall(text)) & hooks - known_hooks):
                problems.append(f"{name}: names hook id {hook}, which {tag} lacks")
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
    if args[:1] == ["--pinned"]:
        root = Path(args[1]) if len(args) == 2 else Path(".")
        problems = check_pinned(root)
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1 if problems else 0
    update = args[:1] == ["--update-pin"]
    if update:
        args = args[1:]
    if len(args) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    root = Path(args[1]) if len(args) == 2 else Path(".")
    if update:
        update_pin(args[0], root)
    problems = check(args[0], root) + check_install_docs(root)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
