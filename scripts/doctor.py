"""Fail when the running ubiq is not imported from this checkout's src/.

A virtual environment shared by several worktrees imports whichever worktree ran
`pip install -e` last, so its tests check another tree. scripts/dev-env.sh runs this
after it installs ubiq into the worktree's own .venv:

    .venv/bin/python scripts/doctor.py --root .

It exits 0 when ubiq imports from the checkout that holds --root, or when no checkout
holds it, and 1 when another install shadows the checkout.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import ubiq


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="a directory inside the checkout to check (default: .)")
    args = parser.parse_args(argv)
    running = Path(ubiq.__file__).resolve().parent
    start = Path(args.root).resolve()
    checkout = next((d for d in (start, *start.parents) if (d / "src" / "ubiq" / "__init__.py").is_file()), None)
    if checkout is None:
        print(f"doctor: no ubiq checkout at or above {start}; ubiq imports from {running}")
        return 0
    expected = (checkout / "src" / "ubiq").resolve()
    if running != expected:
        print(f"doctor: ubiq imports from {running}, expected {expected}. "
              "Another install shadows this checkout; run scripts/dev-env.sh.", file=sys.stderr)
        return 1
    print(f"doctor: ok, ubiq imports from {running}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
