"""Fail when a pull request edits or deletes a cited test without changing the record that cites it.

A test that a record cites in `checks:` is that record's proof (ubiq.proof), so weakening
it can close the record without the work. This script reads the citations at
`git merge-base <base> HEAD` and compares each cited test function, decorators included,
between that merge base and the checkout. A changed or deleted test is reported unless the checkout also changes
the record part that cites it (the plan step, goal criterion, or feature), which puts the
edit in front of that record's reviewer.

The unit is the test function: helpers and fixtures it calls are not compared. A formal
citation (`CHECKER:PATH#NAME`) names no test function, so the file it cites is not compared.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.proof import cited, record_parts, source
from ubiq.revision import checkout, resolve_baseline

ROOT = Path(__file__).resolve().parents[1]


def findings(root: Path, base: str) -> list[tuple[str, str, str]]:
    """(record path, label, node id) for each cited test the checkout changes without its record,
    compared with the merge base of `base` and HEAD."""
    here = Index(load_config(root))
    head = {(path, label): spec for path, label, spec in record_parts(here)}
    with checkout(resolve_baseline(root, base)) as tree:
        there = Index(load_config(tree))
        return [(path, label, node) for path, label, spec in record_parts(there)
                if head.get((path, label)) == spec
                for node in cited(spec)
                if (before := source(tree, node, there)) is not None and before != source(root, node, here)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("base", help="the pull request base, such as origin/main; the merge base with HEAD is compared")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    results = findings(args.root.resolve(), args.base)
    for path, label, node in results:
        print(f"{path}: {label} cites {node}, which this change edits or deletes; "
              f"change {label} too so its reviewer sees the edit")
    return 1 if results else 0


if __name__ == "__main__":
    sys.exit(main())
