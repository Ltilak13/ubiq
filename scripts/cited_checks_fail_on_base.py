"""Fail when a test that a pull request newly cites in `checks:` already passes at the merge base.

A record closes on the tests it cites (ubiq.proof), so a cited test proves the work only if
it failed before the work. For each node id that the working tree adds to a record's
`checks:` list, compared with the same record at `git merge-base <base> HEAD`, this script
runs the test in the merge-base tree. It exits 1 when the test exists there and passes.
A cited test that does not exist at the merge base is new and passes this check. A goal
criterion is exempt: it records the state of the repository, not new work, so a test that
already passes may be its proof (decision 0039). A plan step and a feature are not.
A formal citation (`CHECKER:PATH#NAME`) is not a test: ubiq runs no checker, so it is skipped.

Records are matched by file and label (`step <name>`), so renaming a step makes its cited tests
count as new. A record that git sees as moved is matched at its old path.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.proof import cited, defined, is_test, record_parts
from ubiq.revision import Baseline, checkout, renames, resolve_baseline

ROOT = Path(__file__).resolve().parents[1]
GOAL_LABEL = "criterion "  # the label that `ubiq.proof.records` gives a goal criterion
Citation = tuple[str, str, str]  # (record file, record label, node id)


def _new(root: Path, base: Index, moved: dict[str, str]) -> list[Citation]:
    """The citations of a plan step or feature under `root` that the same record does not make in
    `base`, in order. A goal criterion records the state of the repository, so it is left out."""
    before = {(moved.get(path, path), label, node) for path, label, spec in record_parts(base) for node in cited(spec)}
    return [(path, label, node) for path, label, spec in record_parts(Index(load_config(root)))
            if not label.startswith(GOAL_LABEL)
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
    baseline: Baseline = resolve_baseline(root, base)
    with checkout(baseline) as base_root:
        found, verdicts = [], {}
        base_index = Index(load_config(base_root))
        for item in _new(root, base_index, renames(baseline)):
            node = item[2]
            if not is_test(node) or defined(node, base_index):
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
