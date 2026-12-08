#!/usr/bin/env python3
"""Regenerate every generated block, for an edit made where nobody can run ubiq.

An edit in GitHub's web editor leaves record maps and graph blocks stale. This script
runs the commands that rewrite them (`ubiq maps --write`, `ubiq graph --write`), and
the regenerate-blocks workflow commits the result to the pull request.

A file that an evidence record pins by `sha256` changes when its block does. The script
refreshes that hash only when it matched the file before the rewrite, so the only change
it vouches for is the regeneration. A file a person edited keeps its stale hash, and
`ubiq check` still reports E010 for someone to review.

Usage: regenerate_blocks.py [root]
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import yaml

EVIDENCE = ".ubiq/knowledge/*.yaml"
COMMANDS = (("maps", "--write"), ("graph", "--write"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pins(data: object) -> Iterator[tuple[str, str]]:
    """Each `path` and `sha256` that an evidence entry holds, at any depth."""
    if isinstance(data, dict):
        if isinstance(data.get("path"), str) and isinstance(data.get("sha256"), str):
            yield data["path"], data["sha256"]
        for value in data.values():
            yield from pins(value)
    elif isinstance(data, list):
        for value in data:
            yield from pins(value)


def regenerate(root: Path, rewrite: Callable[[Path], None]) -> list[str]:
    """Run `rewrite`, then refresh the hashes of files that were current before it. Returns their paths."""
    records = sorted(root.glob(EVIDENCE))
    current: dict[str, str] = {}
    for record in records:
        for path, sha in pins(yaml.safe_load(record.read_text(encoding="utf-8"))):
            if (root / path).is_file() and digest(root / path) == sha:
                current[path] = sha
    rewrite(root)
    refreshed = {path: (old, digest(root / path)) for path, old in current.items()
                 if digest(root / path) != old}
    for record in records:
        text = original = record.read_text(encoding="utf-8")
        for old, new in refreshed.values():
            text = text.replace(old, new)
        if text != original:
            record.write_text(text, encoding="utf-8")
    return sorted(refreshed)


def run_ubiq(root: Path) -> None:
    for command in COMMANDS:
        done = subprocess.run([sys.executable, "-m", "ubiq.cli", *command, "--root", str(root)],
                              capture_output=True, text=True, check=False)
        # `maps --write` also lists every view it could draw; only the rewrites matter here.
        print("".join(line for line in done.stdout.splitlines(keepends=True) if line.startswith("updated: ")),
              end="")
        # `maps --write` exits 1 for a view it cannot generate; `ubiq check` reports that one.
        if done.returncode not in (0, 1):
            sys.stderr.write(done.stderr)
            raise SystemExit(done.returncode)


def main(argv: list[str]) -> int:
    root = Path(argv[1] if len(argv) > 1 else ".").resolve()
    for path in regenerate(root, run_ubiq):
        print(f"refreshed evidence hash: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
