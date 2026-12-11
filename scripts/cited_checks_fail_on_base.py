"""Fail when a test that a pull request newly cites in `checks:` already passes at the merge base.

A record closes on the tests it cites (ubiq.proof), so a cited test proves the work only if
it failed before the work. For each node id that the working tree adds to a record's
`checks:` list, compared with the same record at `git merge-base <base> HEAD`, this script
runs the test in the merge-base tree. It exits 1 when the test exists there and passes.
A cited test that does not exist at the merge base is new and passes this check.

Records are matched by file and label (`step <name>`), so renaming a step or moving a
record makes its cited tests count as new.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from ubiq.config import load_config
from ubiq.proof import cited, defined, records
from ubiq.revision import checkout, resolve_baseline
from ubiq.schemas import record_files

ROOT = Path(__file__).resolve().parents[1]
Citation = tuple[str, str, str]  # (record file, record label, node id)


def citations(root: Path) -> list[Citation]:
    """Every (file, label, node id) that the records under `root` cite, in order."""
    cfg = load_config(root)
    return [(file.relative, label, node)
            for kind in ("goal", "plan", "feature")
            for file in record_files(cfg, kind, skip_unreadable=True)
            for label, spec in records(kind, file.data)
            for node in cited(spec)]


def _new(root: Path, base_root: Path) -> list[Citation]:
    before = set(citations(base_root))
    return [item for item in citations(root) if item not in before]


def newly_cited(root: Path, base: str) -> list[Citation]:
    """The citations under `root` that the same record does not make at the merge base with `base`."""
    with checkout(resolve_baseline(root, base)) as base_root:
        return _new(root, base_root)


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
        for item in _new(root, base_root):
            node = item[2]
            if defined(base_root, node):
                continue  # absent at the base: a new test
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
