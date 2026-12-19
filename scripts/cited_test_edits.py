"""Fail when a pull request edits or deletes a cited test without its record acknowledging the edit.

A test that a record cites in `checks:` is that record's proof (ubiq.proof), so weakening
it can close the record without the work. This script reads the citations at
`git merge-base <base> HEAD` and compares each cited test function, decorators included,
between that merge base and the checkout. A changed or deleted test is reported unless the
checkout also changes the record part that cites it (the plan step, goal criterion, or feature),
which puts the edit in front of that record's reviewer. A change to `edits:` alone counts only
when it adds an entry for that test: the entry names the test and says why it changed, so a
refactor that keeps the assertions needs no rename.

A record that git sees as moved is compared with itself at its old path.

An `edits:` entry is an acknowledgement for the pull request that adds it. The script reports an
entry that names a test the record does not cite, an entry that is new and names a test this pull
request does not edit, and an entry from an earlier pull request when this one changes the record
part, so a stale entry leaves with the next change to its record. An entry is its test and its
`why` together: a pull request that edits a test again replaces the earlier entry with one that
gives its own reason.

The unit is the test function: helpers and fixtures it calls are not compared. A formal
citation (`CHECKER:PATH#NAME`) names no test function, so the file it cites is not compared.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.proof import cited, record_parts, source
from ubiq.revision import checkout, git, resolve_baseline

ROOT = Path(__file__).resolve().parents[1]


def acknowledged(spec: Mapping[str, Any] | None) -> set[tuple[str, str]]:
    """The `edits:` entries of a record part, each as (test, why)."""
    entries = spec.get("edits") if spec else None
    return {(entry["test"], str(entry.get("why"))) for entry in entries
            if isinstance(entry, Mapping) and isinstance(entry.get("test"), str)} if isinstance(entries, list) else set()


def renames(root: Path, commit: str) -> dict[str, str]:
    """Each file git sees as moved since `commit`, from its old path to its new one, relative to `root`."""
    top = Path(git(root, "rev-parse", "--show-toplevel").strip()).resolve()
    prefix = root.resolve().relative_to(top).as_posix().replace(".", "", 1) if root.resolve() != top else ""
    found: dict[str, str] = {}
    for line in git(top, "diff", "--name-status", "-M", "--diff-filter=R", commit).splitlines():
        _, old, new = line.split("\t")
        if not prefix or old.startswith(prefix + "/"):
            found[old.removeprefix(prefix + "/") if prefix else old] = new.removeprefix(prefix + "/") if prefix else new
    return found


def review(root: Path, base: str) -> tuple[list[tuple[str, str, str]], list[tuple[str, str, str]]]:
    """(unacknowledged edits, bad acknowledgements) as (record path, label, node id or message),
    compared with the merge base of `base` and HEAD."""
    here = Index(load_config(root))
    head = {(path, label): spec for path, label, spec in record_parts(here)}
    edited: list[tuple[str, str, str]] = []
    bad: list[tuple[str, str, str]] = []
    with checkout(resolve_baseline(root, base)) as tree:
        there = Index(load_config(tree))
        moved = renames(root, resolve_baseline(root, base).commit)
        # A record that moved is the same record: compare it with itself at its old path.
        before = {(moved.get(path, path), label): spec for path, label, spec in record_parts(there)}
        changed = {node for key, spec in before.items() for node in cited(spec)
                   if (was := source(node, there)) is not None and was != source(node, here)}
        for (path, label), spec in before.items():
            now = head.get((path, label))
            same = now is not None and {k: v for k, v in now.items() if k != "edits"} == {
                k: v for k, v in spec.items() if k != "edits"}
            fresh = {test for test, _ in acknowledged(now) - acknowledged(spec)}
            edited += [(path, label, node) for node in cited(spec)
                       if node in changed and same and node not in fresh]
        for (path, label), now in head.items():
            old = before.get((path, label), {})
            for entry in sorted(acknowledged(now)):
                node, kept = entry[0], entry in acknowledged(old)
                if node not in cited(now):
                    bad.append((path, label, f"edits names {node}, which {label} does not cite in `checks:`"))
                elif not kept and node not in changed:
                    bad.append((path, label, f"edits names {node}, which this change does not edit; remove the entry"))
                elif kept and now != old:
                    bad.append((path, label, f"edits names {node} from an earlier change; remove the entry"))
    return edited, bad


def findings(root: Path, base: str) -> list[tuple[str, str, str]]:
    """(record path, label, node id) for each cited test the checkout changes without its record
    acknowledging the edit, compared with the merge base of `base` and HEAD."""
    return review(root, base)[0]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("base", help="the pull request base, such as origin/main; the merge base with HEAD is compared")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    edited, bad = review(args.root.resolve(), args.base)
    for path, label, node in edited:
        print(f"{path}: {label} cites {node}, which this change edits or deletes; "
              f"change {label} too, or add an `edits:` entry that names the test and says why, "
              f"so its reviewer sees the edit")
    for path, label, message in bad:
        print(f"{path}: {label} {message}")
    return 1 if edited or bad else 0


if __name__ == "__main__":
    sys.exit(main())
