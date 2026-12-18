"""Fail when a test that a pull request newly cites in `checks:` already passes at the merge base.

A record closes on the tests it cites (ubiq.proof), so a cited test proves the work only if
it failed before the work. For each node id that the working tree adds to a record's
`checks:` list, compared with the same record at `git merge-base <base> HEAD`, this script
runs the test in the merge-base tree. It exits 1 when the test exists there and passes.
A cited test that does not exist at the merge base is new and passes this check. A goal
criterion's test that the same criterion cited in `support` at the merge base was already its
evidence, so moving it into `checks:` is not a new claim and passes too (decision 0039).
A formal citation (`CHECKER:PATH#NAME`) is not a test: ubiq runs no checker, so it is skipped.

Records are matched by file and label (`step <name>`), so renaming a step or moving a
record makes its cited tests count as new.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.proof import cited, defined, is_test, record_parts
from ubiq.revision import checkout, resolve_baseline

ROOT = Path(__file__).resolve().parents[1]
Citation = tuple[str, str, str]  # (record file, record label, node id)


def _supported(spec: Mapping[str, Any]) -> Iterator[str]:
    """The node id of each test that a goal criterion's `support` cites by a `def NAME` anchor."""
    support = spec.get("support")
    for entry in support if isinstance(support, list) else []:
        check = entry.get("check") if isinstance(entry, Mapping) else None
        if isinstance(check, Mapping) and isinstance(check.get("anchor"), str):
            name = check["anchor"].removeprefix("def ").split("(")[0].strip()
            if name.isidentifier():
                yield f"{check.get('path')}::{name}"


def _new(root: Path, base: Index) -> list[Citation]:
    """The citations under `root` that the same record does not make in `base`, in order. A
    test the record cited in `support` at `base` counts as made there."""
    before = {(path, label, node) for path, label, spec in record_parts(base)
              for node in [*cited(spec), *_supported(spec)]}
    return [(path, label, node) for path, label, spec in record_parts(Index(load_config(root)))
            for node in cited(spec)
            if (path, label, node) not in before]


def run_pytest(base_root: Path, node: str) -> bool:
    """Whether `node` passes when pytest runs it in the base tree, against the base's own source."""
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, [str(base_root / "src"), os.environ.get("PYTHONPATH")]))}
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", node],
                          cwd=base_root, env=env, capture_output=True, text=True, check=False)
    return proc.returncode == 0


def passing_at_base(root: Path, base: str, run: Callable[[Path, str], bool] = run_pytest) -> list[Citation]:
    """The new citations whose test exists at the merge base and passes there."""
    with checkout(resolve_baseline(root, base)) as base_root:
        found, verdicts = [], {}
        base_index = Index(load_config(base_root))
        for item in _new(root, base_index):
            node = item[2]
            if not is_test(node) or defined(base_root, node, base_index):
                continue  # a formal citation, which pytest cannot run, or absent at the base: a new test
            if node not in verdicts:
                verdicts[node] = run(base_root, node)
            if verdicts[node]:
                found.append(item)
        return found


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("base", help="the pull request base, such as origin/main")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    found = passing_at_base(args.root, args.base)
    for path, label, node in found:
        print(f"{path} {label} cites {node}, which already passes at the merge base: it proves nothing")
    if not found:
        print("no newly cited test passes at the merge base")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
