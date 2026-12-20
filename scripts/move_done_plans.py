#!/usr/bin/env python3
"""Move each `done` plan from docs/plans to docs/plans/done, and keep every link to it working.

The `record-prs` job sets a plan's `status: done` on main when its last step is proved, and this
script runs right after it, so the same commit moves the file. A plan's `.feature` file moves with
it. Every relative Markdown link to a moved file, and every relative link inside one, is rewritten
for the new place; links in code are left alone. A tracked file that is not Markdown and still
names the old path is printed on stderr, because nothing here can rewrite it.

Usage: move_done_plans.py [ROOT]    (ROOT defaults to the checkout this script is in)
Prints the moves as JSON. Moves nothing and prints an empty list when no plan needs it.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import yaml

from ubiq.markdown import MD_LINK_RE, blank_code, local_path

PLANS = Path("docs/plans")
DONE = PLANS / "done"


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True).stdout


def status(path: Path) -> str:
    """The `status` in the frontmatter of the record at `path`, or '' when it has none."""
    parts = path.read_text(encoding="utf-8").split("---\n", 2)
    if len(parts) < 3 or parts[0]:
        return ""
    front = yaml.safe_load(parts[1])
    return str(front.get("status", "")) if isinstance(front, dict) else ""


def moves(root: Path) -> dict[Path, Path]:
    """Each file to move, from its absolute path to its new one: the `done` plans directly in
    docs/plans, and the `.feature` file beside each."""
    found: dict[Path, Path] = {}
    for plan in sorted((root / PLANS).glob("[a-z]*.md")):
        if status(plan) != "done":
            continue
        for path in (plan, plan.with_suffix(".feature")):
            if path.exists():
                found[path] = root / DONE / path.name
    return found


def retarget(text: str, old: Path, new: Path, moved: dict[Path, Path]) -> str:
    """`text` of the Markdown file that was at `old` and is at `new`, with each relative link
    rewritten so it reaches the same file as before, at that file's new place if it moved."""
    out, last = [], 0
    for match in MD_LINK_RE.finditer(blank_code(text)):
        destination = match.group("destination")
        if not destination or destination.startswith("<"):
            continue
        path, mark, rest = destination.partition("#")
        target = local_path(old, path) if path else None
        if target is None or (old == new and target not in moved):
            continue
        link = Path(os.path.relpath(moved.get(target, target), new.parent)).as_posix()
        if path.endswith("/"):
            link += "/"
        start, end = match.span("destination")
        out.append(text[last:start] + link + mark + rest)
        last = end
    return "".join(out) + text[last:]


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    root = (Path(args[0]) if args else Path(__file__).resolve().parents[1]).resolve()
    moved = moves(root)
    if not moved:
        print("[]")
        return 0
    tracked = [root / name for name in git(root, "ls-files").splitlines()]
    texts = {path: retarget(path.read_text(encoding="utf-8"), path, moved.get(path, path), moved)
             for path in tracked if path.suffix == ".md" and path.exists()}
    (root / DONE).mkdir(parents=True, exist_ok=True)
    for old, new in moved.items():
        git(root, "mv", old.relative_to(root).as_posix(), new.relative_to(root).as_posix())
    for path, text in texts.items():
        place = moved.get(path, path)
        if text != place.read_text(encoding="utf-8"):
            place.write_text(text, encoding="utf-8")
    names = {old.relative_to(root).as_posix() for old in moved}
    for path in tracked:
        if path.suffix != ".md" and path not in moved and path.is_file():
            try:
                body = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for name in sorted(n for n in names if n in body):
                print(f"{path.relative_to(root).as_posix()} still names {name}; fix it by hand", file=sys.stderr)
    print(json.dumps([{"from": old.relative_to(root).as_posix(), "to": new.relative_to(root).as_posix()}
                      for old, new in moved.items()], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
