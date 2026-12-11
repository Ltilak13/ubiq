"""Fail when a pull request edits or deletes a cited test without changing the record that cites it.

A test that a record cites in `checks:` is that record's proof (ubiq.proof), so weakening
it can close the record without the work. This script reads the citations at the base
revision and compares each cited test function, decorators included, between the base
and the checkout. A changed or deleted test is reported unless the checkout also changes
the record part that cites it (the plan step, goal criterion, or feature), which puts the
edit in front of that record's reviewer.

The unit is the test function: helpers and fixtures it calls are not compared.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

from ubiq.config import load_config
from ubiq.proof import cited, records, source
from ubiq.schemas import record_files

ROOT = Path(__file__).resolve().parents[1]


def _parts(root: Path) -> Iterator[tuple[tuple[str, str], Mapping[str, Any]]]:
    """((record path, label), spec) for each record part that can cite tests under `root`."""
    cfg = load_config(root)
    if cfg.sync is None:
        return
    for kind in ("goal", "plan", "feature"):
        for file in record_files(cfg, kind, skip_unreadable=True):
            for label, spec in records(kind, file.data):
                yield (file.path.relative_to(root).as_posix(), label), spec


def findings(root: Path, base: str) -> list[tuple[str, str, str]]:
    """(record path, label, node id) for each cited test the checkout changes without its record."""
    head = dict(_parts(root))
    found = []
    with tempfile.TemporaryDirectory() as tmp:
        tree = Path(tmp) / "base"
        subprocess.run(["git", "-C", str(root), "worktree", "add", "-q", "--detach", str(tree), base],
                       check=True, capture_output=True)
        try:
            for key, spec in _parts(tree):
                if head.get(key) != spec:
                    continue
                found += [(*key, node) for node in cited(spec)
                          if (before := source(tree, node)) is not None and before != source(root, node)]
        finally:
            subprocess.run(["git", "-C", str(root), "worktree", "remove", "--force", str(tree)],
                           check=False, capture_output=True)
    return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("base", help="the base revision, such as the merge base of the pull request")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    results = findings(args.root.resolve(), args.base)
    for path, label, node in results:
        print(f"{path}: {label} cites {node}, which this change edits or deletes; "
              f"change {label} too so its reviewer sees the edit")
    return 1 if results else 0


if __name__ == "__main__":
    sys.exit(main())
